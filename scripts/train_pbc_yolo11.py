# -*- coding: utf-8 -*-
"""
Scheme A (PBC-YOLO11) 300-epoch from-scratch ablation training, dual-val + scale-bucketed evaluation,
and static opset-17 ONNX export pipeline (cross-platform Windows / Ubuntu RTX 4080 Super).

Training hyperparameters strictly match the baseline yolo11n_merged_scratch / yolo11s_merged_scratch
protocol in scripts/train_uav_detector.py.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import torch
import yaml

try:
    import onnxruntime as ort
except ImportError:
    ort = None

try:
    import onnx
except ImportError:
    onnx = None

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from pbc_yolo11_modules import (  # noqa: E402
    configure_pbc_loss,
    fuse_all_rep,
    register_pbc_modules,
)

register_pbc_modules()

from ultralytics import YOLO  # noqa: E402
from ultralytics.utils.torch_utils import get_flops  # noqa: E402

# Auto-detect standalone transfer workspace (G:\yolo or Ubuntu ~/yolo) vs main Windows repo
_PORTABLE_CFG_DIR = os.path.join(BASE_DIR, "configs", "pbc_yolo11")
_REPO_RESEARCH_DIR = os.path.join(BASE_DIR, "课题", "yolov11改进研究工作区")
if os.path.isdir(_PORTABLE_CFG_DIR):
    CONFIGS_DIR = _PORTABLE_CFG_DIR
    EXP_OUT_DIR = os.path.join(BASE_DIR, "runs", "detect_uav", "pbc_summary")
else:
    CONFIGS_DIR = os.path.join(_REPO_RESEARCH_DIR, "configs")
    EXP_OUT_DIR = os.path.join(_REPO_RESEARCH_DIR, "experiments")

RUNS_ROOT = os.path.join(BASE_DIR, "runs", "detect_uav", "pbc_ablation")
WEIGHTS_SCRATCH_DIR = os.path.join(BASE_DIR, "weights", "scratch")
MODELS_DEPLOY_DIR = os.path.join(BASE_DIR, "models")

MERGED_YAML = os.path.join(BASE_DIR, "datasets", "anti_uav_merged.yaml")
DUT_YAML = os.path.join(BASE_DIR, "datasets", "anti_uav.yaml")

BASELINE_METRICS = {
    "n": {
        "exp_id": "exp0",
        "run_name": "yolo11n_merged_scratch",
        "desc": "Baseline YOLO11n",
        "params_m": 2.582,
        "gflops": 6.37,
        "dml_ms": 2.96,
        "merged": {"precision": 0.9689, "recall": 0.8967, "mAP50": 0.9327, "mAP50_95": 0.6040},
        "dut": {"precision": 0.9495, "recall": 0.8134, "mAP50": 0.8702, "mAP50_95": 0.5391},
    },
    "s": {
        "exp_id": "exp0",
        "run_name": "yolo11s_merged_scratch",
        "desc": "Baseline YOLO11s",
        "params_m": 9.413,
        "gflops": 21.42,
        "dml_ms": 4.73,
        "merged": {"precision": 0.9715, "recall": 0.9194, "mAP50": 0.9468, "mAP50_95": 0.6227},
        "dut": {"precision": 0.9538, "recall": 0.8585, "mAP50": 0.9019, "mAP50_95": 0.5738},
    },
}

EXP_SPECS = {
    "exp1": {
        "yaml": "exp1_sgp_yolo11n.yaml",
        "name_tpl": "pbc_exp1_sgp_yolo11{s}_merged_scratch",
        "desc": "+ SGPFusion",
        "use_zsa_loss": False,
        "use_tal_calib": False,
    },
    "exp2": {
        "yaml": "exp2_dpbc_yolo11n.yaml",
        "name_tpl": "pbc_exp2_dpbc_yolo11{s}_merged_scratch",
        "desc": "+ C3k2-DPBC",
        "use_zsa_loss": False,
        "use_tal_calib": False,
    },
    "exp3": {
        "yaml": "exp4_pbc_yolo11n.yaml",
        "name_tpl": "pbc_exp3_sgp_dpbc_yolo11{s}_merged_scratch",
        "desc": "+ SGPFusion + C3k2-DPBC",
        "use_zsa_loss": False,
        "use_tal_calib": False,
    },
    "exp4": {
        "yaml": "exp4_pbc_yolo11n.yaml",
        "name_tpl": "pbc_exp4_pbc_yolo11{s}_merged_scratch",
        "desc": "+ SGPFusion + C3k2-DPBC + ZSA-Loss + TAL-Calib (PBC-YOLO11)",
        "use_zsa_loss": True,
        "use_tal_calib": True,
    },
    "exp5": {
        "yaml": "exp5_pbc_yolo11n_slim.yaml",
        "name_tpl": "pbc_exp5_pbc_yolo11{s}_slim_merged_scratch",
        "desc": "+ P5-Slim (PBC-YOLO11-Slim)",
        "use_zsa_loss": True,
        "use_tal_calib": True,
    },
}

SCRATCH_TRAIN_CFG = dict(
    optimizer="SGD",
    lr0=0.01,
    lrf=0.01,
    momentum=0.937,
    weight_decay=0.0005,
    cos_lr=True,
    warmup_epochs=5.0,
    close_mosaic=15,
    patience=0,
    mosaic=1.0,
    copy_paste=0.0,
    mixup=0.0,
    degrees=0.0,
    scale=0.5,
    translate=0.1,
    fliplr=0.5,
    flipud=0.0,
    erasing=0.0,
)


def resolve_dataset_yaml(yaml_path: str) -> str:
    """Resolve dataset root path inside YAML to the current machine's absolute directory."""
    if not os.path.exists(yaml_path):
        raise FileNotFoundError(f"Dataset YAML not found: {yaml_path}")
    with open(yaml_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    raw_path = str(cfg.get("path", "")).strip()
    if raw_path and os.path.isabs(raw_path) and os.path.isdir(raw_path):
        return yaml_path

    candidates = []
    if raw_path:
        candidates.append(os.path.join(BASE_DIR, raw_path))
    fname = os.path.basename(yaml_path).lower()
    if "merged" in fname or "anti-uav-merged" in raw_path.lower():
        candidates.append(os.path.join(BASE_DIR, "datasets", "Anti-UAV-Merged"))
    elif "anti_uav" in fname or "anti-uav" in raw_path.lower():
        candidates.append(os.path.join(BASE_DIR, "datasets", "Anti-UAV", "detection"))

    resolved_dir = next((os.path.abspath(c) for c in candidates if os.path.isdir(c)), None)
    if resolved_dir is None:
        raise FileNotFoundError(f"Cannot resolve dataset directory for {yaml_path} (raw path: {raw_path!r})")

    cfg["path"] = resolved_dir.replace("\\", "/")
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, sort_keys=False, allow_unicode=True)
    print(f"[*] Resolved dataset path: {yaml_path} -> {cfg['path']}")
    return yaml_path


def resolve_scaled_yaml(yaml_name: str, scale: str) -> str:
    src = os.path.join(CONFIGS_DIR, yaml_name)
    if scale == "n":
        return src
    scaled_name = yaml_name.replace("yolo11n", f"yolo11{scale}")
    dst = os.path.join(CONFIGS_DIR, scaled_name)
    if not os.path.exists(dst):
        shutil.copy2(src, dst)
    return dst


def extract_val_metrics(val_res) -> dict:
    box = getattr(val_res, "box", None)
    if box is None:
        return {}
    return {
        "precision": round(float(box.mp), 5),
        "recall": round(float(box.mr), 5),
        "mAP50": round(float(box.map50), 5),
        "mAP50_95": round(float(box.map), 5),
    }


def compute_iou_matrix(boxes1: np.ndarray, boxes2: np.ndarray) -> np.ndarray:
    if len(boxes1) == 0 or len(boxes2) == 0:
        return np.zeros((len(boxes1), len(boxes2)), dtype=np.float32)
    x1 = np.maximum(boxes1[:, None, 0], boxes2[None, :, 0])
    y1 = np.maximum(boxes1[:, None, 1], boxes2[None, :, 1])
    x2 = np.minimum(boxes1[:, None, 2], boxes2[None, :, 2])
    y2 = np.minimum(boxes1[:, None, 3], boxes2[None, :, 3])
    inter = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)
    a1 = (boxes1[:, 2] - boxes1[:, 0]) * (boxes1[:, 3] - boxes1[:, 1])
    a2 = (boxes2[:, 2] - boxes2[:, 0]) * (boxes2[:, 3] - boxes2[:, 1])
    return inter / (a1[:, None] + a2[None, :] - inter + 1e-7)


def evaluate_scale_buckets(
    model: YOLO, dataset_yaml: str, imgsz: int = 640, device: str = "0", conf: float = 0.25
) -> dict:
    """Evaluate per-scale recall (<8, 8-16, 16-32, >=32 px at 640 letterbox) and empty-frame FP."""
    with open(dataset_yaml, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    root = cfg["path"]
    val_img_dir = os.path.join(root, cfg["val"])
    val_lbl_dir = val_img_dir.replace("images", "labels")

    img_paths = sorted(
        p
        for p in glob.glob(os.path.join(val_img_dir, "*.*"))
        if p.lower().endswith((".jpg", ".jpeg", ".png", ".bmp"))
    )
    buckets = {
        "tiny_lt8": {"gt": 0, "hit50": 0},
        "small_8_16": {"gt": 0, "hit50": 0},
        "med_16_32": {"gt": 0, "hit50": 0},
        "large_ge32": {"gt": 0, "hit50": 0},
    }
    empty_frames = 0
    empty_fp_25 = 0
    empty_fp_35 = 0

    batch_size = 32
    for i in range(0, len(img_paths), batch_size):
        chunk = img_paths[i : i + batch_size]
        preds = model.predict(chunk, imgsz=imgsz, conf=conf, iou=0.6, device=device, verbose=False)
        for img_p, res in zip(chunk, preds):
            orig_h, orig_w = res.orig_shape
            letter_scale = min(imgsz / orig_w, imgsz / orig_h)
            stem = Path(img_p).stem
            lbl_p = os.path.join(val_lbl_dir, f"{stem}.txt")
            gt_xyxy = []
            gt_s640 = []
            if os.path.exists(lbl_p):
                with open(lbl_p, "r", encoding="utf-8") as lf:
                    for line in lf:
                        parts = line.strip().split()
                        if len(parts) >= 5:
                            cx, cy, bw, bh = map(float, parts[1:5])
                            x1 = (cx - bw * 0.5) * orig_w
                            y1 = (cy - bh * 0.5) * orig_h
                            x2 = (cx + bw * 0.5) * orig_w
                            y2 = (cy + bh * 0.5) * orig_h
                            gt_xyxy.append([x1, y1, x2, y2])
                            gt_s640.append(
                                float(np.sqrt((bw * orig_w * letter_scale) * (bh * orig_h * letter_scale)))
                            )

            pred_boxes = (
                res.boxes.xyxy.cpu().numpy() if res.boxes is not None and len(res.boxes) else np.zeros((0, 4))
            )
            pred_confs = (
                res.boxes.conf.cpu().numpy() if res.boxes is not None and len(res.boxes) else np.zeros((0,))
            )

            if len(gt_xyxy) == 0:
                empty_frames += 1
                if len(pred_confs) > 0:
                    empty_fp_25 += 1
                    if float(pred_confs.max()) >= 0.35:
                        empty_fp_35 += 1
                continue

            gt_arr = np.array(gt_xyxy, dtype=np.float32)
            iou_mat = compute_iou_matrix(gt_arr, pred_boxes)
            max_ious = iou_mat.max(axis=1) if iou_mat.shape[1] > 0 else np.zeros(len(gt_arr))

            for s_px, max_iou in zip(gt_s640, max_ious):
                if s_px < 8.0:
                    k = "tiny_lt8"
                elif s_px < 16.0:
                    k = "small_8_16"
                elif s_px < 32.0:
                    k = "med_16_32"
                else:
                    k = "large_ge32"
                buckets[k]["gt"] += 1
                if max_iou >= 0.5:
                    buckets[k]["hit50"] += 1

    out = {}
    for k, v in buckets.items():
        r = v["hit50"] / v["gt"] if v["gt"] > 0 else 0.0
        out[k] = {"gt": v["gt"], "hit50": v["hit50"], "recall50": round(r, 5)}
    out["empty_frames"] = empty_frames
    out["empty_fp_conf25"] = empty_fp_25
    out["empty_fp_conf35"] = empty_fp_35
    return out


def verify_onnx_export(best_model: YOLO, onnx_path: str, imgsz: int = 640) -> dict:
    """Verify static ONNX output shape [1, 5, 8400], numerical parity (when ORT is available), and Params/GFLOPs."""
    torch_m = best_model.model.cpu().float().eval()
    fuse_all_rep(torch_m)
    torch_m.fuse(verbose=False)

    dummy = np.random.RandomState(42).rand(1, 3, imgsz, imgsz).astype(np.float32)
    with torch.no_grad():
        pt_out = torch_m(torch.from_numpy(dummy))[0].cpu().numpy()

    out_shape = list(pt_out.shape)
    max_abs_err = None
    dml_ms = None

    if onnx is not None:
        om = onnx.load(onnx_path)
        onnx.checker.check_model(om)
        out_dims = [d.dim_value for d in om.graph.output[0].type.tensor_type.shape.dim]
        if out_dims:
            out_shape = out_dims

    if ort is not None:
        sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        in_name = sess.get_inputs()[0].name
        ort_out = sess.run(None, {in_name: dummy})[0]
        out_shape = list(ort_out.shape)
        max_abs_err = round(float(np.max(np.abs(pt_out - ort_out))), 7)
        if "DmlExecutionProvider" in ort.get_available_providers():
            try:
                dml_sess = ort.InferenceSession(onnx_path, providers=["DmlExecutionProvider", "CPUExecutionProvider"])
                for _ in range(10):
                    dml_sess.run(None, {in_name: dummy})
                t0 = time.perf_counter()
                iters = 50
                for _ in range(iters):
                    dml_sess.run(None, {in_name: dummy})
                dml_ms = round((time.perf_counter() - t0) * 1000.0 / iters, 3)
            except Exception as e:
                print(f"[!] DirectML benchmark skipped: {e}")

    params = sum(p.numel() for p in torch_m.parameters())
    gflops = float(get_flops(torch_m, imgsz=imgsz))
    return {
        "output_shape": out_shape,
        "max_abs_err_pt_vs_ort": max_abs_err,
        "fused_params": int(params),
        "fused_params_m": round(params / 1e6, 3),
        "fused_gflops": round(gflops, 2),
        "dml_ms": dml_ms,
    }


def write_summary_markdown(summary_data: dict, scale: str) -> None:
    md_path = os.path.join(EXP_OUT_DIR, f"ablation_summary_{scale}.md")
    base = BASELINE_METRICS[scale]

    lines = [
        f"# 方案 A (`PBC-YOLO11{scale}`) 300 轮全量消融实验结果汇总",
        "",
        "> **训练协议**：`Anti-UAV-Merged` 全量 11,772 Train / 5,213 Val，300 Epochs，`SGD (lr0=0.01, cos_lr=True, batch=16, imgsz=640, close_mosaic=15)`。",
        "",
        "## 一、 双验证集与算力综合对照表",
        "",
        "| 实验编号 | 配置说明 | Params (M) | GFLOPs | Merged P / R / mAP@50 / mAP@50:95 | DUT P / R / mAP@50 / mAP@50:95 | DML (ms) |",
        "| :---: | :--- | :---: | :---: | :---: | :---: | :---: |",
        f"| **Exp 0** | {base['desc']} | {base['params_m']:.3f} | {base['gflops']:.2f} | "
        f"{base['merged']['precision']*100:.2f}% / {base['merged']['recall']*100:.2f}% / **{base['merged']['mAP50']*100:.2f}%** / **{base['merged']['mAP50_95']*100:.2f}%** | "
        f"{base['dut']['precision']*100:.2f}% / {base['dut']['recall']*100:.2f}% / **{base['dut']['mAP50']*100:.2f}%** / **{base['dut']['mAP50_95']*100:.2f}%** | {base['dml_ms']:.2f} |",
    ]

    for exp_id in ["exp1", "exp2", "exp3", "exp4", "exp5"]:
        rec = summary_data.get(exp_id)
        if not rec:
            continue
        m = rec.get("merged_val", {})
        d = rec.get("dut_val", {})
        ox = rec.get("onnx_verify", {})
        dml_str = f"{ox['dml_ms']:.2f}" if ox.get("dml_ms") is not None else "—"
        lines.append(
            f"| **{exp_id.upper()}** | {rec['desc']} | {ox.get('fused_params_m', 0):.3f} | {ox.get('fused_gflops', 0):.2f} | "
            f"{m.get('precision',0)*100:.2f}% / {m.get('recall',0)*100:.2f}% / **{m.get('mAP50',0)*100:.2f}%** / **{m.get('mAP50_95',0)*100:.2f}%** | "
            f"{d.get('precision',0)*100:.2f}% / {d.get('recall',0)*100:.2f}% / **{d.get('mAP50',0)*100:.2f}%** / **{d.get('mAP50_95',0)*100:.2f}%** | {dml_str} |"
        )

    lines.extend([
        "",
        "## 二、 DUT Val 分尺度召回率与 Merged 空帧误报诊断（conf=0.25 / 0.35）",
        "",
        "| 实验编号 | DUT `<8px` R@50 | DUT `8~16px` R@50 | DUT `16~32px` R@50 | DUT `>=32px` R@50 | Merged 空帧误报 (`conf>=0.35`) | ONNX 静态输出 / PT-ORT 最大误差 |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for exp_id in ["exp1", "exp2", "exp3", "exp4", "exp5"]:
        rec = summary_data.get(exp_id)
        if not rec:
            continue
        ds = rec.get("dut_scale_buckets", {})
        ms = rec.get("merged_scale_buckets", {})
        ox = rec.get("onnx_verify", {})
        lines.append(
            f"| **{exp_id.upper()}** | {ds.get('tiny_lt8',{}).get('recall50',0)*100:.2f}% | "
            f"{ds.get('small_8_16',{}).get('recall50',0)*100:.2f}% | "
            f"{ds.get('med_16_32',{}).get('recall50',0)*100:.2f}% | "
            f"{ds.get('large_ge32',{}).get('recall50',0)*100:.2f}% | "
            f"{ms.get('empty_fp_conf35',0)}/{ms.get('empty_frames',0)} | "
            f"`{ox.get('output_shape')}` / `{ox.get('max_abs_err_pt_vs_ort')}` |"
        )

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[+] 消融汇总 Markdown 已刷新: {md_path}")


def run_smoke_test(scale: str = "n", device: str = "0", loss_kwargs: dict | None = None) -> None:
    """Verify all 5 configs, GPU AMP forward/backward gradients, ZSA-Loss + TAL-Calib, save/reload, RepCSD fold, and ONNX export."""
    loss_kwargs = loss_kwargs or {}
    print("=" * 72)
    print(f"[SMOKE TEST] Running full Scheme A self-verification on cuda:{device} (scale={scale}, loss={loss_kwargs})")
    print("=" * 72)
    dev = torch.device(f"cuda:{device}" if torch.cuda.is_available() else "cpu")

    for exp_id, spec in EXP_SPECS.items():
        cfg_path = resolve_scaled_yaml(spec["yaml"], scale)
        configure_pbc_loss(
            use_zsa_loss=spec["use_zsa_loss"],
            use_tal_calib=spec["use_tal_calib"],
            **loss_kwargs,
        )
        y = YOLO(cfg_path)
        m = y.model.to(dev)
        from ultralytics.utils import IterableSimpleNamespace

        m.args = IterableSimpleNamespace(box=7.5, cls=0.5, dfl=1.5)
        crit = m.init_criterion()

        imgs = torch.randn(4, 3, 640, 640, device=dev)
        batch = {
            "batch_idx": torch.tensor([0, 0, 1, 2], dtype=torch.float32, device=dev),
            "cls": torch.tensor([[0.0], [0.0], [0.0], [0.0]], dtype=torch.float32, device=dev),
            "bboxes": torch.tensor(
                [
                    [0.50, 0.50, 5.0 / 640.0, 5.0 / 640.0],
                    [0.25, 0.30, 10.0 / 640.0, 8.0 / 640.0],
                    [0.60, 0.40, 26.0 / 640.0, 20.0 / 640.0],
                    [0.70, 0.70, 96.0 / 640.0, 80.0 / 640.0],
                ],
                dtype=torch.float32,
                device=dev,
            ),
        }

        m.train()
        with torch.amp.autocast(device_type=dev.type, enabled=(dev.type == "cuda")):
            preds = m(imgs)
            loss_vec, _ = crit(preds, batch)
            total_loss = loss_vec.sum()
        assert torch.isfinite(total_loss), f"{exp_id} produced non-finite loss: {loss_vec}"
        total_loss.backward()
        grad_ok = all(
            (p.grad is None or torch.isfinite(p.grad).all())
            for p in m.parameters()
            if p.requires_grad
        )
        assert grad_ok, f"{exp_id} produced non-finite gradients!"
        m.zero_grad(set_to_none=True)

        if exp_id in ("exp4", "exp5"):
            m.eval().cpu().float()
            x_test = torch.randn(1, 3, 640, 640)
            with torch.no_grad():
                y_unfused = m(x_test)[0]
            with tempfile.TemporaryDirectory() as td:
                ckpt_p = os.path.join(td, f"{exp_id}_{scale}_test.pt")
                torch.save({"model": m}, ckpt_p)
                reloaded = YOLO(ckpt_p)
                with torch.no_grad():
                    y_reloaded = reloaded.model.cpu().float().eval()(x_test)[0]
                assert (y_unfused - y_reloaded).abs().max().item() < 1e-5
                onnx_p = reloaded.export(format="onnx", imgsz=640, dynamic=False, opset=17, simplify=True)
                ver = verify_onnx_export(reloaded, onnx_p, imgsz=640)
                assert ver["output_shape"] == [1, 5, 8400], f"Bad ONNX shape: {ver['output_shape']}"
                if ver["max_abs_err_pt_vs_ort"] is not None:
                    assert ver["max_abs_err_pt_vs_ort"] < 5e-3, f"High ORT error: {ver['max_abs_err_pt_vs_ort']}"
                print(
                    f"[PASS] {exp_id} ({scale}): loss={loss_vec.detach().cpu().numpy().round(3)}, "
                    f"params={ver['fused_params_m']:.3f}M, GFLOPs={ver['fused_gflops']:.2f}, "
                    f"ONNX={ver['output_shape']}, PT-ORT err={ver['max_abs_err_pt_vs_ort']}"
                )
        else:
            print(f"[PASS] {exp_id} ({scale}): AMP fwd+bwd loss={loss_vec.detach().cpu().numpy().round(3)} (finite gradients OK)")

    print(f"[SMOKE TEST PASSED] All 5 configs (scale={scale}) verified.")


def _is_training_finished(save_dir: str, target_epochs: int) -> bool:
    csv_p = os.path.join(save_dir, "results.csv")
    if not os.path.exists(csv_p):
        return False
    try:
        with open(csv_p, "r", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        if len(rows) < 2:
            return False
        last_epoch = int(float(rows[-1][0].strip()))
        return last_epoch >= target_epochs
    except Exception:
        return False


def run_single_exp(
    exp_id: str,
    scale: str,
    epochs: int,
    batch: int,
    imgsz: int,
    device: str,
    workers: int,
    loss_kwargs: dict,
) -> dict:
    os.makedirs(EXP_OUT_DIR, exist_ok=True)
    os.makedirs(WEIGHTS_SCRATCH_DIR, exist_ok=True)
    os.makedirs(MODELS_DEPLOY_DIR, exist_ok=True)
    os.makedirs(RUNS_ROOT, exist_ok=True)

    merged_yaml = resolve_dataset_yaml(MERGED_YAML)
    dut_yaml = resolve_dataset_yaml(DUT_YAML)

    spec = EXP_SPECS[exp_id]
    run_name = spec["name_tpl"].format(s=scale)
    cfg_path = resolve_scaled_yaml(spec["yaml"], scale)
    save_dir = os.path.join(RUNS_ROOT, run_name)
    last_pt = os.path.join(save_dir, "weights", "last.pt")
    best_pt = os.path.join(save_dir, "weights", "best.pt")
    dest_pt = os.path.join(WEIGHTS_SCRATCH_DIR, f"{run_name}.pt")
    dest_onnx = os.path.join(MODELS_DEPLOY_DIR, f"{run_name}.onnx")
    exp_artifact_dir = os.path.join(EXP_OUT_DIR, run_name)
    eval_json_path = os.path.join(exp_artifact_dir, "eval_result.json")

    if os.path.exists(eval_json_path) and os.path.exists(dest_onnx):
        print(f"[SKIP] {run_name} already completed and verified: {eval_json_path}")
        with open(eval_json_path, "r", encoding="utf-8") as f:
            return json.load(f)

    configure_pbc_loss(
        use_zsa_loss=spec["use_zsa_loss"],
        use_tal_calib=spec["use_tal_calib"],
        **loss_kwargs,
    )
    print("=" * 78)
    print(f"[START] {exp_id.upper()} ({scale}) | {run_name} | {spec['desc']}")
    print(f"        YAML={cfg_path} | ZSA={spec['use_zsa_loss']} | TAL-Calib={spec['use_tal_calib']} | {loss_kwargs}")
    print(f"        epochs={epochs} | batch={batch} | imgsz={imgsz} | device={device}")
    print("=" * 78)

    if os.path.exists(last_pt) and not (os.path.exists(best_pt) and _is_training_finished(save_dir, epochs)):
        print(f"[*] Resuming from checkpoint: {last_pt}")
        model = YOLO(last_pt)
        model.train(resume=True)
    elif not os.path.exists(best_pt) or not _is_training_finished(save_dir, epochs):
        model = YOLO(cfg_path)
        model.train(
            data=merged_yaml,
            epochs=epochs,
            batch=batch,
            imgsz=imgsz,
            device=device,
            workers=workers,
            project=RUNS_ROOT,
            name=run_name,
            exist_ok=True,
            save=True,
            save_period=-1,
            plots=True,
            verbose=True,
            **SCRATCH_TRAIN_CFG,
        )

    assert os.path.exists(best_pt), f"Training finished but best.pt missing: {best_pt}"
    shutil.copy2(best_pt, dest_pt)
    os.makedirs(exp_artifact_dir, exist_ok=True)
    for fname in ["results.csv", "results.png", "BoxPR_curve.png", "confusion_matrix.png", "args.yaml"]:
        src_f = os.path.join(save_dir, fname)
        if os.path.exists(src_f):
            shutil.copy2(src_f, os.path.join(exp_artifact_dir, fname))

    best_model = YOLO(best_pt)
    val_merged = best_model.val(data=merged_yaml, imgsz=imgsz, device=device, workers=workers)
    val_dut = best_model.val(data=dut_yaml, imgsz=imgsz, device=device, workers=workers)

    merged_metrics = extract_val_metrics(val_merged)
    dut_metrics = extract_val_metrics(val_dut)
    dut_buckets = evaluate_scale_buckets(best_model, dut_yaml, imgsz=imgsz, device=device, conf=0.25)
    merged_buckets = evaluate_scale_buckets(best_model, merged_yaml, imgsz=imgsz, device=device, conf=0.25)

    export_model = YOLO(best_pt)
    onnx_tmp = export_model.export(format="onnx", imgsz=imgsz, dynamic=False, opset=17, simplify=True)
    shutil.copy2(onnx_tmp, dest_onnx)
    onnx_ver = verify_onnx_export(YOLO(best_pt), dest_onnx, imgsz=imgsz)

    result = {
        "exp_id": exp_id,
        "scale": scale,
        "run_name": run_name,
        "desc": spec["desc"],
        "epochs": epochs,
        "use_zsa_loss": spec["use_zsa_loss"],
        "use_tal_calib": spec["use_tal_calib"],
        "loss_kwargs": loss_kwargs,
        "merged_val": merged_metrics,
        "dut_val": dut_metrics,
        "dut_scale_buckets": dut_buckets,
        "merged_scale_buckets": merged_buckets,
        "onnx_verify": onnx_ver,
        "weights_pt": os.path.relpath(dest_pt, BASE_DIR).replace("\\", "/"),
        "deploy_onnx": os.path.relpath(dest_onnx, BASE_DIR).replace("\\", "/"),
    }
    with open(eval_json_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(
        f"[DONE] {run_name} | Merged mAP50={merged_metrics['mAP50']*100:.2f}% / mAP50-95={merged_metrics['mAP50_95']*100:.2f}% "
        f"| DUT R={dut_metrics['recall']*100:.2f}% / mAP50={dut_metrics['mAP50']*100:.2f}% / mAP50-95={dut_metrics['mAP50_95']*100:.2f}%"
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Scheme A (PBC-YOLO11) 300-epoch ablation pipeline")
    parser.add_argument("--exps", type=str, default="exp4,exp5,exp1,exp2,exp3", help="Comma-separated experiment IDs")
    parser.add_argument("--scale", type=str, default="n", choices=["n", "s", "both"], help="Model scale (n, s, or both)")
    parser.add_argument("--epochs", type=int, default=300, help="Training epochs (default 300)")
    parser.add_argument("--batch", type=int, default=16, help="Batch size (default 16)")
    parser.add_argument("--imgsz", type=int, default=640, help="Input size (default 640)")
    parser.add_argument("--device", type=str, default="0", help="CUDA device")
    parser.add_argument("--workers", type=int, default=8, help="DataLoader workers")
    parser.add_argument("--s0", type=float, default=10.0, help="ZSA-Loss scale crossover s0 in px (default 10.0)")
    parser.add_argument("--kappa", type=float, default=0.8, help="AdaNWD scale factor kappa (default 0.8)")
    parser.add_argument("--tau", type=float, default=8.0, help="AdaNWD jitter floor tau in px (default 8.0)")
    parser.add_argument("--lambda-s", type=float, default=0.5, help="Small-object gradient boost lambda_s (default 0.5)")
    parser.add_argument("--tal-gamma", type=float, default=0.5, help="TAL-Calib AdaNWD blend factor (default 0.5)")
    parser.add_argument("--smoke-test", action="store_true", help="Run GPU AMP + ONNX self-test without full training")
    args = parser.parse_args()

    loss_kwargs = dict(
        s0=args.s0,
        kappa=args.kappa,
        tau=args.tau,
        lambda_s=args.lambda_s,
        tal_gamma=args.tal_gamma,
    )
    scales = ["n", "s"] if args.scale == "both" else [args.scale]

    if args.smoke_test:
        for sc in scales:
            run_smoke_test(scale=sc, device=args.device, loss_kwargs=loss_kwargs)
        return

    os.makedirs(EXP_OUT_DIR, exist_ok=True)
    exp_list = [e.strip() for e in args.exps.split(",") if e.strip()]
    for sc in scales:
        summary_json = os.path.join(EXP_OUT_DIR, f"ablation_summary_{sc}.json")
        summary_data = {}
        if os.path.exists(summary_json):
            with open(summary_json, "r", encoding="utf-8") as f:
                summary_data = json.load(f)

        for exp_id in exp_list:
            if exp_id not in EXP_SPECS:
                raise ValueError(f"Unknown exp_id: {exp_id}. Valid: {list(EXP_SPECS.keys())}")
            res = run_single_exp(
                exp_id=exp_id,
                scale=sc,
                epochs=args.epochs,
                batch=args.batch,
                imgsz=args.imgsz,
                device=args.device,
                workers=args.workers,
                loss_kwargs=loss_kwargs,
            )
            summary_data[exp_id] = res
            with open(summary_json, "w", encoding="utf-8") as f:
                json.dump(summary_data, f, indent=2, ensure_ascii=False)
            write_summary_markdown(summary_data, scale=sc)


if __name__ == "__main__":
    main()
