# -*- coding: utf-8 -*-
"""
PBC-YOLO11 custom network modules, zoom scale-adaptive loss (ZSA-Loss),
and task-aligned assigner calibration (TAL-Calib) for visible-light anti-UAV detection.

All inference-time operators strictly use static NCHW standard Conv2d/DWConv/Pool/Concat
primitives and preserve the [1, 4 + nc, 8400] three-head Detect output contract.
"""
from __future__ import annotations

import inspect
import math
from typing import Any

import torch
import torch.nn as nn
import torch.nn.functional as F

from ultralytics.nn.modules.block import C2f
from ultralytics.nn.modules.conv import Conv, DWConv
from ultralytics.utils.loss import BboxLoss, v8DetectionLoss
from ultralytics.utils.metrics import bbox_iou
from ultralytics.utils.tal import TaskAlignedAssigner, bbox2dist
from ultralytics.utils.torch_utils import fuse_conv_and_bn


class S2DDown(nn.Module):
    """Deterministic 2x2 grouped-convolution sub-pixel unfolding followed by 1x1 projection."""

    def __init__(self, c1: int, c2: int):
        super().__init__()
        self.c1 = c1
        w = torch.zeros(4 * c1, 1, 2, 2)
        for c in range(c1):
            w[4 * c + 0, 0, 0, 0] = 1.0
            w[4 * c + 1, 0, 0, 1] = 1.0
            w[4 * c + 2, 0, 1, 0] = 1.0
            w[4 * c + 3, 0, 1, 1] = 1.0
        self.register_buffer("s2d_weight", w)
        self.proj = Conv(4 * c1, c2, 1, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        y = F.conv2d(x, self.s2d_weight.to(dtype=x.dtype), stride=2, groups=self.c1)
        return self.proj(y)


class SGPFusion(nn.Module):
    """Sub-pixel Gated Pyramid injection: injects P2/4 (160x160) into P3/8 (80x80) under semantic gating."""

    def __init__(self, c1_list: list[int], c2: int):
        super().__init__()
        c_up4, c_p3, c_p2 = c1_list
        c_sub = max(c2 // 2, 32)
        self.s2d = S2DDown(c_p2, c_sub)
        self.gate = nn.Sequential(
            Conv(c_up4 + c_p3, c_sub, 1, 1),
            DWConv(c_sub, c_sub, 3, 1, act=False),
            nn.Conv2d(c_sub, c_sub, 1, 1, bias=True),
            nn.Sigmoid(),
        )
        self.out = Conv(c_sub + c_up4 + c_p3, c2, 1, 1)

    def forward(self, xs: list[torch.Tensor]) -> torch.Tensor:
        up4, p3, p2 = xs
        sem = torch.cat([up4, p3], dim=1)
        p2_gated = self.s2d(p2) * self.gate(sem)
        return self.out(torch.cat([p2_gated, sem], dim=1))


class PBCGate(nn.Module):
    """Global Peak-to-Background Contrast (Max - Mean) channel recalibration gate."""

    def __init__(self, c: int, r: int = 4):
        super().__init__()
        cm = max(c // r, 8)
        self.fc = nn.Sequential(
            nn.Conv2d(2 * c, cm, kernel_size=1, bias=True),
            nn.SiLU(),
            nn.Conv2d(cm, c, kernel_size=1, bias=True),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        mean_x = x.mean(dim=(2, 3), keepdim=True)
        max_x = F.adaptive_max_pool2d(x, 1)
        pbc = max_x - mean_x
        w = self.fc(torch.cat([pbc, mean_x], dim=1))
        return x * w


class RepCSDConv(nn.Module):
    """
    Training-time 5-branch multi-prior convolution (3x3, 1x1, zero-sum center-surround 3x3,
    horizontal 1x3, vertical 3x1) that mathematically folds into a single 3x3 Conv2d at deployment.
    """

    def __init__(self, c1: int, c2: int):
        super().__init__()
        self.c1 = c1
        self.c2 = c2
        self.act = nn.SiLU()
        self.rbr_3x3 = nn.Sequential(nn.Conv2d(c1, c2, 3, 1, 1, bias=False), nn.BatchNorm2d(c2))
        self.rbr_1x1 = nn.Sequential(nn.Conv2d(c1, c2, 1, 1, 0, bias=False), nn.BatchNorm2d(c2))
        self.rbr_csd_conv = nn.Conv2d(c1, c2, 3, 1, 1, bias=False)
        self.rbr_csd_bn = nn.BatchNorm2d(c2)
        self.rbr_1x3 = nn.Sequential(nn.Conv2d(c1, c2, (1, 3), 1, (0, 1), bias=False), nn.BatchNorm2d(c2))
        self.rbr_3x1 = nn.Sequential(nn.Conv2d(c1, c2, (3, 1), 1, (1, 0), bias=False), nn.BatchNorm2d(c2))

        center_mask = torch.zeros(1, 1, 3, 3)
        center_mask[0, 0, 1, 1] = 1.0
        self.register_buffer("center_mask", center_mask)

    def _zero_sum_weight(self) -> torch.Tensor:
        w = self.rbr_csd_conv.weight
        mask = self.center_mask.to(dtype=w.dtype)
        surround = w * (1.0 - mask)
        center_val = -surround.sum(dim=(2, 3), keepdim=True)
        return surround + center_val * mask

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if hasattr(self, "fused_conv"):
            return self.act(self.fused_conv(x))
        out_csd = self.rbr_csd_bn(F.conv2d(x, self._zero_sum_weight(), stride=1, padding=1))
        out = (
            self.rbr_3x3(x)
            + self.rbr_1x1(x)
            + out_csd
            + self.rbr_1x3(x)
            + self.rbr_3x1(x)
        )
        return self.act(out)

    @torch.no_grad()
    def fuse_rep(self) -> None:
        if hasattr(self, "fused_conv"):
            return
        c3 = fuse_conv_and_bn(self.rbr_3x3[0], self.rbr_3x3[1])
        c1 = fuse_conv_and_bn(self.rbr_1x1[0], self.rbr_1x1[1])
        csd_tmp = nn.Conv2d(self.c1, self.c2, 3, 1, 1, bias=False).to(
            device=c3.weight.device, dtype=c3.weight.dtype
        )
        csd_tmp.weight.data.copy_(self._zero_sum_weight().to(dtype=c3.weight.dtype))
        ccsd = fuse_conv_and_bn(csd_tmp, self.rbr_csd_bn)
        c13 = fuse_conv_and_bn(self.rbr_1x3[0], self.rbr_1x3[1])
        c31 = fuse_conv_and_bn(self.rbr_3x1[0], self.rbr_3x1[1])

        w = (
            c3.weight
            + F.pad(c1.weight, [1, 1, 1, 1])
            + ccsd.weight
            + F.pad(c13.weight, [0, 0, 1, 1])
            + F.pad(c31.weight, [1, 1, 0, 0])
        )
        b = c3.bias + c1.bias + ccsd.bias + c13.bias + c31.bias

        self.fused_conv = nn.Conv2d(self.c1, self.c2, 3, 1, 1, bias=True).to(
            device=c3.weight.device, dtype=c3.weight.dtype
        )
        self.fused_conv.weight.data.copy_(w)
        self.fused_conv.bias.data.copy_(b)

        del self.rbr_3x3, self.rbr_1x1, self.rbr_csd_conv, self.rbr_csd_bn, self.rbr_1x3, self.rbr_3x1


class DPBCBottleneck(nn.Module):
    """Bottleneck block with standard 3x3 Conv followed by RepCSDConv."""

    def __init__(self, c: int, shortcut: bool = True):
        super().__init__()
        self.cv1 = Conv(c, c, 3, 1)
        self.cv2 = RepCSDConv(c, c)
        self.add = shortcut

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        y = self.cv2(self.cv1(x))
        return x + y if self.add else y


class C3k2_DPBC(C2f):
    """CSP block combining DPBCBottleneck (RepCSDConv) and PBCGate output recalibration."""

    def __init__(self, c1: int, c2: int, n: int = 1, shortcut: bool = True, e: float = 0.5):
        super().__init__(c1, c2, n, shortcut, 1, e)
        self.m = nn.ModuleList(DPBCBottleneck(self.c, shortcut) for _ in range(n))
        self.pbc = PBCGate(c2)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        y = list(self.cv1(x).chunk(2, 1))
        y.extend(m(y[-1]) for m in self.m)
        return self.pbc(self.cv2(torch.cat(y, 1)))


def compute_ada_nwd_and_alpha(
    pred_xyxy_px: torch.Tensor,
    gt_xyxy_px: torch.Tensor,
    kappa: float = 0.8,
    tau: float = 8.0,
    s0: float = 10.0,
    eps: float = 1e-7,
) -> tuple[torch.Tensor, torch.Tensor]:
    """
    Compute scale-adaptive Normalized Wasserstein similarity (AdaNWD) and smooth scale gate alpha(s_g)
    in input image pixel coordinates (xyxy).

    Returns:
        ada_nwd: shape (..., 1) in (0, 1]
        alpha:   shape (..., 1) in (0, 1), detached GT-scale gate
    """
    px1, py1, px2, py2 = pred_xyxy_px.float().chunk(4, dim=-1)
    gx1, gy1, gx2, gy2 = gt_xyxy_px.float().chunk(4, dim=-1)

    pcx = (px1 + px2) * 0.5
    pcy = (py1 + py2) * 0.5
    pw = (px2 - px1).clamp(min=1e-4)
    ph = (py2 - py1).clamp(min=1e-4)

    gcx = (gx1 + gx2) * 0.5
    gcy = (gy1 + gy2) * 0.5
    gw = (gx2 - gx1).clamp(min=1e-4)
    gh = (gy2 - gy1).clamp(min=1e-4)

    w2_sq = (pcx - gcx).pow(2) + (pcy - gcy).pow(2) + 0.25 * ((pw - gw).pow(2) + (ph - gh).pow(2))
    c_ada = (kappa * torch.sqrt(gw.pow(2) + gh.pow(2) + tau * tau)).detach()
    ada_nwd = torch.exp(-torch.sqrt(w2_sq + eps) / c_ada)

    s_gt = torch.sqrt(gw * gh).detach()
    alpha = 1.0 / (1.0 + (s_gt / s0).pow(2))
    return ada_nwd, alpha


class ZSA_BboxLoss(BboxLoss):
    """Zoom Scale-Adaptive BboxLoss fusing CIoU and AdaNWD across continuous optical-zoom target scales."""

    def __init__(
        self,
        reg_max: int = 16,
        kappa: float = 0.8,
        tau: float = 8.0,
        s0: float = 10.0,
        lambda_s: float = 0.5,
    ):
        super().__init__(reg_max)
        self.kappa = kappa
        self.tau = tau
        self.s0 = s0
        self.lambda_s = lambda_s

    def forward(
        self,
        pred_dist: torch.Tensor,
        pred_bboxes: torch.Tensor,
        anchor_points: torch.Tensor,
        target_bboxes: torch.Tensor,
        target_scores: torch.Tensor,
        target_scores_sum: torch.Tensor,
        fg_mask: torch.Tensor,
        imgsz: torch.Tensor,
        stride: torch.Tensor,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        fg_idx = fg_mask.nonzero(as_tuple=True)
        weight = target_scores[fg_idx].sum(-1, keepdim=True)

        pred_fg = pred_bboxes[fg_idx]
        target_fg = target_bboxes[fg_idx]
        stride_fg = stride[fg_idx[1]]

        with torch.amp.autocast(device_type=pred_fg.device.type, enabled=False):
            ciou = bbox_iou(pred_fg.float(), target_fg.float(), xywh=False, CIoU=True)
            pred_px = pred_fg.float() * stride_fg.float()
            target_px = target_fg.float() * stride_fg.float()
            ada_nwd, alpha = compute_ada_nwd_and_alpha(
                pred_px, target_px, kappa=self.kappa, tau=self.tau, s0=self.s0
            )
            beta = 1.0 + self.lambda_s * alpha
            box_err = beta * ((1.0 - alpha) * (1.0 - ciou) + alpha * (1.0 - ada_nwd))
            loss_iou = (box_err * weight.float()).sum() / target_scores_sum.float()

        if self.dfl_loss:
            target_ltrb = bbox2dist(anchor_points, target_bboxes, self.dfl_loss.reg_max - 1)
            loss_dfl = self.dfl_loss(pred_dist[fg_idx].view(-1, self.dfl_loss.reg_max), target_ltrb[fg_idx]) * weight
            loss_dfl = loss_dfl.sum() / target_scores_sum
        else:
            target_ltrb = bbox2dist(anchor_points, target_bboxes) * stride
            target_ltrb[..., 0::2] /= imgsz[1]
            target_ltrb[..., 1::2] /= imgsz[0]
            pred_dist_norm = pred_dist * stride
            pred_dist_norm[..., 0::2] /= imgsz[1]
            pred_dist_norm[..., 1::2] /= imgsz[0]
            loss_dfl = (
                F.l1_loss(pred_dist_norm[fg_idx], target_ltrb[fg_idx], reduction="none").mean(-1, keepdim=True) * weight
            )
            loss_dfl = loss_dfl.sum() / target_scores_sum

        return loss_iou, loss_dfl


class TALCalibAssigner(TaskAlignedAssigner):
    """TaskAlignedAssigner with scale-adaptive CIoU/AdaNWD hybrid alignment quality."""

    def __init__(
        self,
        topk: int = 10,
        num_classes: int = 1,
        alpha: float = 0.5,
        beta: float = 6.0,
        stride: list | None = None,
        eps: float = 1e-9,
        topk2: int | None = None,
        kappa: float = 0.8,
        tau: float = 8.0,
        s0: float = 10.0,
        tal_gamma: float = 0.5,
    ):
        super().__init__(
            topk=topk,
            num_classes=num_classes,
            alpha=alpha,
            beta=beta,
            stride=stride,
            eps=eps,
            topk2=topk2,
        )
        self.kappa = kappa
        self.tau = tau
        self.s0 = s0
        self.tal_gamma = tal_gamma

    def iou_calculation(self, gt_bboxes: torch.Tensor, pd_bboxes: torch.Tensor) -> torch.Tensor:
        ciou = bbox_iou(gt_bboxes.float(), pd_bboxes.float(), xywh=False, CIoU=True).squeeze(-1).clamp_(0.0)
        ada_nwd, scale_alpha = compute_ada_nwd_and_alpha(
            pd_bboxes.float(), gt_bboxes.float(), kappa=self.kappa, tau=self.tau, s0=self.s0
        )
        ada_nwd = ada_nwd.squeeze(-1)
        w_nwd = self.tal_gamma * scale_alpha.squeeze(-1)
        return ((1.0 - w_nwd) * ciou + w_nwd * ada_nwd).clamp_(0.0, 1.0).to(dtype=pd_bboxes.dtype)


class ZSADetectionLoss(v8DetectionLoss):
    """Detection loss supporting independent toggling of ZSA-Loss and TAL-Calib."""

    def __init__(
        self,
        model: nn.Module,
        tal_topk: int = 10,
        tal_topk2: int | None = None,
        use_zsa_loss: bool = True,
        use_tal_calib: bool = True,
        kappa: float = 0.8,
        tau: float = 8.0,
        s0: float = 10.0,
        lambda_s: float = 0.5,
        tal_gamma: float = 0.5,
    ):
        super().__init__(model, tal_topk=tal_topk, tal_topk2=tal_topk2)
        m = model.model[-1]
        if use_tal_calib:
            self.assigner = TALCalibAssigner(
                topk=tal_topk,
                num_classes=self.nc,
                alpha=0.5,
                beta=6.0,
                stride=self.stride.tolist(),
                topk2=tal_topk2,
                kappa=kappa,
                tau=tau,
                s0=s0,
                tal_gamma=tal_gamma,
            )
        if use_zsa_loss:
            self.bbox_loss = ZSA_BboxLoss(
                reg_max=m.reg_max,
                kappa=kappa,
                tau=tau,
                s0=s0,
                lambda_s=lambda_s,
            ).to(self.device)


def fuse_all_rep(model: nn.Module) -> int:
    """Fold all RepCSDConv modules into single 3x3 Conv2d layers in place. Returns count fused."""
    count = 0
    for m in model.modules():
        if isinstance(m, RepCSDConv) and not hasattr(m, "fused_conv"):
            m.fuse_rep()
            count += 1
    return count


_REGISTERED = False
_LOSS_CFG: dict[str, Any] = {
    "use_zsa_loss": False,
    "use_tal_calib": False,
    "kappa": 0.8,
    "tau": 8.0,
    "s0": 10.0,
    "lambda_s": 0.5,
    "tal_gamma": 0.5,
}


def configure_pbc_loss(
    use_zsa_loss: bool = False,
    use_tal_calib: bool = False,
    kappa: float = 0.8,
    tau: float = 8.0,
    s0: float = 10.0,
    lambda_s: float = 0.5,
    tal_gamma: float = 0.5,
) -> None:
    """Configure active criterion mode before instantiating or training DetectionModel."""
    _LOSS_CFG.update(
        use_zsa_loss=use_zsa_loss,
        use_tal_calib=use_tal_calib,
        kappa=kappa,
        tau=tau,
        s0=s0,
        lambda_s=lambda_s,
        tal_gamma=tal_gamma,
    )


def register_pbc_modules() -> None:
    """Register PBC-YOLO11 custom modules, fuse hook, criterion hook, and PyTorch safe globals."""
    global _REGISTERED
    if _REGISTERED:
        return

    import ultralytics.nn.modules as ul_modules
    import ultralytics.nn.tasks as tasks

    custom_classes = [S2DDown, SGPFusion, PBCGate, RepCSDConv, DPBCBottleneck, C3k2_DPBC]
    for cls in custom_classes:
        setattr(tasks, cls.__name__, cls)
        setattr(ul_modules, cls.__name__, cls)

    # Register safe globals for PyTorch 2.6+ weights_only checkpoint loading
    if hasattr(torch.serialization, "add_safe_globals"):
        torch.serialization.add_safe_globals(custom_classes)
    if hasattr(tasks, "_SafeLoad"):
        orig_build = tasks._SafeLoad._build

        @classmethod
        def _patched_build(cls):
            reg = orig_build()
            for c in custom_classes:
                reg[f"{c.__module__}.{c.__qualname__}"] = c
            return reg

        tasks._SafeLoad._build = _patched_build
        tasks._SafeLoad._registry = None

    # Extend tasks.parse_model to recognize C3k2_DPBC, S2DDown, and SGPFusion (compatible with Ultralytics 8.3 & 8.4)
    src = inspect.getsource(tasks.parse_model)
    assert "C2PSA," in src, "Unexpected ultralytics.nn.tasks.parse_model signature (C2PSA missing)."
    src = src.replace("C2PSA,", "C2PSA, C3k2_DPBC, S2DDown,", 1)
    idx_after_base = src.find("S2DDown,") + len("S2DDown,")
    assert "C2PSA," in src[idx_after_base:], "Unexpected parse_model signature (repeat_modules C2PSA missing)."
    src = src[:idx_after_base] + src[idx_after_base:].replace("C2PSA,", "C2PSA, C3k2_DPBC,", 1)
    assert "elif m is Concat:" in src, "Unexpected parse_model signature (Concat branch missing)."
    src = src.replace(
        "elif m is Concat:\n            c2 = sum(ch[x] for x in f)",
        "elif m is Concat:\n            c2 = sum(ch[x] for x in f)\n"
        "        elif m is SGPFusion:\n"
        "            c2 = make_divisible(min(args[0], max_channels) * width, 8)\n"
        "            args = [[ch[x] for x in f], c2]",
        1,
    )
    exec(src, tasks.__dict__)

    # Automatically fold RepCSDConv during BaseModel.fuse() (covers val() and export())
    orig_fuse = tasks.BaseModel.fuse

    def _patched_fuse(self, verbose: bool = True, imgsz: int = 640):
        fuse_all_rep(self)
        return orig_fuse(self, verbose=verbose, imgsz=imgsz)

    tasks.BaseModel.fuse = _patched_fuse

    # Route DetectionModel.init_criterion to ZSADetectionLoss when enabled
    orig_init_criterion = tasks.DetectionModel.init_criterion

    def _patched_init_criterion(self):
        if _LOSS_CFG["use_zsa_loss"] or _LOSS_CFG["use_tal_calib"]:
            return ZSADetectionLoss(
                self,
                use_zsa_loss=_LOSS_CFG["use_zsa_loss"],
                use_tal_calib=_LOSS_CFG["use_tal_calib"],
                kappa=_LOSS_CFG["kappa"],
                tau=_LOSS_CFG["tau"],
                s0=_LOSS_CFG["s0"],
                lambda_s=_LOSS_CFG["lambda_s"],
                tal_gamma=_LOSS_CFG["tal_gamma"],
            )
        return orig_init_criterion(self)

    tasks.DetectionModel.init_criterion = _patched_init_criterion
    _REGISTERED = True
