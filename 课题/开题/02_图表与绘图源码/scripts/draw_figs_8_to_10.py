import os, glob, math, csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from PIL import Image

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['svg.fonttype'] = 'none'

SRC_DIR = r'd:\PyProjects\RGB_PTZ_Integrated\课题\开题\02_图表与绘图源码\src'
EXP_DIR = r'd:\PyProjects\RGB_PTZ_Integrated\课题\开题\02_图表与绘图源码\export'

C = {
    'navy': '#1B365D',
    'blue': '#2B6CB0',
    'blue_bg': '#EBF4FF',
    'teal': '#1D7A68',
    'teal_bg': '#E6F6F2',
    'amber': '#D97706',
    'amber_bg': '#FEF6E4',
    'red': '#C53030',
    'red_bg': '#FDECEC',
    'purple': '#6B46C1',
    'purple_bg': '#F2EFFA',
    'slate': '#334155',
    'muted': '#64748B',
}

def save_fig(fig, name, save_svg=True):
    if save_svg:
        fig.savefig(os.path.join(SRC_DIR, f'{name}.svg'), bbox_inches='tight', facecolor='white')
    fig.savefig(os.path.join(EXP_DIR, f'{name}.png'), dpi=450, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'Saved {name} (svg={save_svg})')


# ============================================================
# 图 8：小目标亚网格定位瓶颈诊断与典型困难场景示意图
# ============================================================
def draw_fig08():
    # Compute REAL YOLO letterbox 640x640 statistics from Anti-UAV-Merged/val/
    lbl_dir = r'd:\PyProjects\RGB_PTZ_Integrated\datasets\Anti-UAV-Merged\val\labels'
    img_dir = r'd:\PyProjects\RGB_PTZ_Integrated\datasets\Anti-UAV-Merged\val\images'
    val_lbls = sorted(glob.glob(os.path.join(lbl_dir, '*.txt')))

    bins = {'<6 px': [0, 0], '6~8 px': [0, 0], '8~12 px': [0, 0], '12~16 px': [0, 0], '≥16 px': [0, 0]}
    total_gt = 0
    lt8_total = lt8_no = 0

    for p in val_lbls:
        with open(p, encoding='utf-8') as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        if not lines:
            continue
        stem = os.path.splitext(os.path.basename(p))[0]
        img_w, img_h = 1920, 1080
        for ext in ('.jpg', '.png', '.jpeg'):
            ip = os.path.join(img_dir, stem + ext)
            if os.path.exists(ip):
                with Image.open(ip) as im:
                    img_w, img_h = im.size
                break
        # Standard YOLO letterbox (640x640) + Ultralytics strict interior anchor check
        r = 640.0 / max(img_w, img_h)
        new_w, new_h = img_w * r, img_h * r
        pad_x = (640.0 - new_w) / 2.0
        pad_y = (640.0 - new_h) / 2.0

        for line in lines:
            parts = line.split()
            if len(parts) < 5:
                continue
            cx = float(parts[1]) * new_w + pad_x
            cy = float(parts[2]) * new_h + pad_y
            w = float(parts[3]) * new_w
            h = float(parts[4]) * new_h
            s = math.sqrt(w * h)
            total_gt += 1

            x1, x2 = cx - w / 2.0, cx + w / 2.0
            y1, y2 = cy - h / 2.0, cy + h / 2.0
            has_p3 = any(x1 < 8*i + 4 < x2 for i in range(80)) and any(y1 < 8*j + 4 < y2 for j in range(80))

            if s < 6:
                k = '<6 px'
            elif s < 8:
                k = '6~8 px'
            elif s < 12:
                k = '8~12 px'
            elif s < 16:
                k = '12~16 px'
            else:
                k = '≥16 px'
            bins[k][0] += 1
            if not has_p3:
                bins[k][1] += 1
            if s < 8:
                lt8_total += 1
                if not has_p3:
                    lt8_no += 1

    print(f'Fig08 LETTERBOX val GT={total_gt}, <8px={lt8_total}, no_p3(<8px)={lt8_no} ({100*lt8_no/max(1,lt8_total):.1f}%)')
    for k, (tot, noa) in bins.items():
        print(f'  {k}: total={tot}, no_p3={noa} ({100*noa/max(1,tot):.1f}%)')

    fig = plt.figure(figsize=(12.2, 6.8))
    gs = gridspec.GridSpec(2, 4, height_ratios=[1.15, 1.0], hspace=0.38, wspace=0.22)

    # Panel (a): P3 Stride-8 No-Anchor Ratio by Scale (Letterbox 640x640)
    ax1 = fig.add_subplot(gs[0, 0:2])
    cats = list(bins.keys())
    totals = [bins[k][0] for k in cats]
    no_ratios = [100.0 * bins[k][1] / max(1, bins[k][0]) for k in cats]
    x = np.arange(len(cats))
    bars = ax1.bar(x, no_ratios, width=0.56, color=[C['red'], '#E07A5F', C['amber'], '#60A5FA', '#94A3B8'],
                   edgecolor='#1E293B', linewidth=0.7, zorder=3)
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontsize=8.5)
    ax1.set_ylabel('框内无 P3 锚点目标占比 (%)', fontsize=8.8, color=C['navy'], fontweight='bold')
    ax1.set_ylim(0, 86)
    ax1.grid(axis='y', linestyle='--', alpha=0.45, zorder=0)
    ax1.spines['top'].set_visible(False)
    ax1.spines['right'].set_visible(False)
    for rect, r_val, tot in zip(bars, no_ratios, totals):
        ax1.text(rect.get_x() + rect.get_width()/2, r_val + 2.0, f'{r_val:.1f}%\n(n={tot})',
                 ha='center', va='bottom', fontsize=7.4, color=C['slate'], fontweight='bold')
    ax1.set_title('(a) 融合验证集（640 Letterbox，5,182 框）P3 网格无锚点占比', fontsize=9.0, fontweight='bold', color=C['navy'], pad=8)
    ax1.text(0.98, 0.94,
             f'<8 px 总无锚点占比：{100*lt8_no/max(1,lt8_total):.1f}% ({lt8_no}/{lt8_total})\n'
             '常规 DFL 理论最高 mAP@50-95 上限：\n'
             '  • <6 px 受限于 56.4%\n  • <8 px 受限于 74.1%',
             transform=ax1.transAxes, ha='right', va='top', fontsize=7.3, color=C['red'],
             bbox=dict(boxstyle='round,pad=0.35', fc='#FEF2F2', ec='#FCA5A5', lw=0.9))

    # Panel (b): Real <8px Recall@50 & mAP@50-95 Comparison
    ax2 = fig.add_subplot(gs[0, 2:4])
    models = ['YOLOv10n', 'YOLO11n', 'YOLOv8n', 'YOLO11s', 'YOLO26n', 'BiSGP-\nYOLO11n']
    r50_lt8 = [65.42, 66.71, 69.03, 72.77, 74.32, 76.13]
    map5095 = [60.24, 60.40, 60.28, 62.27, 62.56, 63.06]
    xm = np.arange(len(models))
    w_bar = 0.36
    colors_r = ['#93C5FD']*5 + [C['teal']]
    colors_m = ['#CBD5E1']*5 + [C['amber']]
    b1 = ax2.bar(xm - w_bar/2, r50_lt8, width=w_bar, color=colors_r, edgecolor='#1E293B', lw=0.7, label='<8 px 召回率 R@50 (%)', zorder=3)
    b2 = ax2.bar(xm + w_bar/2, map5095, width=w_bar, color=colors_m, edgecolor='#1E293B', lw=0.7, label='全尺度 mAP@50-95 (%)', zorder=3)
    ax2.set_xticks(xm)
    ax2.set_xticklabels(models, fontsize=7.9)
    ax2.set_ylabel('检测指标 (%)', fontsize=8.8, color=C['navy'], fontweight='bold')
    ax2.set_ylim(52, 83)
    ax2.grid(axis='y', linestyle='--', alpha=0.45, zorder=0)
    ax2.spines['top'].set_visible(False)
    ax2.spines['right'].set_visible(False)
    for rect in b1:
        v = rect.get_height()
        ax2.text(rect.get_x() + rect.get_width()/2, v + 0.5, f'{v:.1f}', ha='center', va='bottom', fontsize=6.8, color=C['navy'], fontweight='bold')
    for rect in b2:
        v = rect.get_height()
        ax2.text(rect.get_x() + rect.get_width()/2, v + 0.5, f'{v:.1f}', ha='center', va='bottom', fontsize=6.8, color=C['slate'])
    ax2.legend(loc='upper left', fontsize=7.5, frameon=True, framealpha=0.92)
    ax2.set_title('(b) 轻量级检测基线与 BiSGP-YOLO11n 极小目标性能对比', fontsize=9.0, fontweight='bold', color=C['navy'], pad=8)

    # Bottom row (c): 4 real distant/difficult UAV sample frames
    samples = [
        ('distant_uav_00191.png', '(c1) 远距低对比度微弱目标\n(多云杂波背景，26×15 px)'),
        ('distant_uav_00180.png', '(c2) 强逆光建筑与云层交界\n(高反差地物边缘干扰)'),
        ('distant_uav_00332.png', '(c3) 复杂天空薄云遮挡\n(轮廓模糊、纹理缺失)'),
        ('distant_uav_00750.png', '(c4) 广域建筑楼宇杂波\n(目标像素占比极低)'),
    ]
    sample_dir = r'd:\PyProjects\RGB_PTZ_Integrated\课题\02_目标检测研究\figures\distant_samples'
    for idx, (fn, cap) in enumerate(samples):
        axi = fig.add_subplot(gs[1, idx])
        img_p = os.path.join(sample_dir, fn)
        img = Image.open(img_p).convert('RGB')
        axi.imshow(img)
        axi.set_xticks([])
        axi.set_yticks([])
        for sp in axi.spines.values():
            sp.set_edgecolor('#64748B')
            sp.set_linewidth(0.9)
        axi.set_xlabel(cap, fontsize=7.8, color=C['slate'], labelpad=4)

    save_fig(fig, 'fig08_small_target_diagnosis', save_svg=False)


# ============================================================
# 图 9：主流单目标跟踪算法精度-速度-参数量分布图（Pareto 图）
# ============================================================
def draw_fig09():
    # Carefully tuned non-overlapping label positions for all 14 trackers
    data = [
        ('OSTrack-Base', 86.00, 0.6388,  99.5, 17.31, '重型 Transformer',      0,  15, 'center'),
        ('MixFormer',   104.31, 0.5493, 105.2, 28.04, '重型 Transformer',    -16,  14, 'right'),
        ('TransT',       23.02, 0.5393, 150.7, 28.22, '重型 Transformer',    -14, -22, 'right'),
        ('SiamRPN++',    54.00, 0.5693, 186.9, 25.24, '深度孪生网络',         16,  16, 'left'),
        ('SiamCAR',      51.38, 0.5529, 183.3, 24.81, '深度孪生网络',         18,  -4, 'left'),
        ('SiamGAT',      14.23, 0.4370, 227.8, 36.62, '深度孪生网络',         12,   4, 'left'),
        ('DaSiamRPN',    90.44, 0.3373, 233.4, 47.53, '深度孪生网络',         15,   0, 'left'),
        ('NanoTrack-V3',  0.55, 0.5448, 119.8, 22.66, '轻量卷积网络 (<2M)',   -4,  22, 'center'),
        ('NanoTrack-V2',  0.33, 0.5360, 182.6, 26.00, '轻量卷积网络 (<2M)',   10, -20, 'left'),
        ('LightTrackM',   1.60, 0.5169,  60.0, 15.57, '轻量卷积网络 (<2M)',    0, -22, 'center'),
        ('FEAR-XS',       1.20, 0.5128, 287.1, 25.82, '轻量卷积网络 (<2M)',   10,   8, 'left'),
        ('NanoTrack-V1',  0.29, 0.4062, 212.0, 38.68, '轻量卷积网络 (<2M)',  -10,  -4, 'right'),
        ('DSST',          0.10, 0.2448, 262.6, 64.35, '传统相关滤波',         10,   2, 'left'),
        ('KCF',           0.10, 0.0501, 721.2, 99.11, '传统相关滤波',        -10,  12, 'right'),
    ]

    group_colors = {
        '重型 Transformer': C['purple'],
        '深度孪生网络': C['blue'],
        '轻量卷积网络 (<2M)': C['teal'],
        '传统相关滤波': '#64748B',
    }
    group_markers = {
        '重型 Transformer': 'o',
        '深度孪生网络': 's',
        '轻量卷积网络 (<2M)': 'o',
        '传统相关滤波': '^',
    }

    fig, ax = plt.subplots(figsize=(11.0, 5.8))

    # Highlight target optimization region (upper-right)
    target_zone = FancyBboxPatch((300, 0.58), 520, 0.115, boxstyle='round,pad=0.01,rounding_size=0.015',
                                 facecolor='#ECFDF5', edgecolor='#10B981', lw=1.2, ls='--', alpha=0.55, zorder=1)
    ax.add_patch(target_zone)
    ax.text(530, 0.642, '★ 理想帕累托优化区\n（轻量 <2M · 高精 · 实时）', ha='center', va='center',
            fontsize=8.6, fontweight='bold', color=C['teal'], zorder=2)

    # Pareto frontier dashed line
    pts_sorted = sorted([(d[3], d[2]) for d in data], key=lambda t: t[0], reverse=True)
    pareto = []
    max_auc = -1
    for fps, auc in pts_sorted:
        if auc > max_auc:
            pareto.append((fps, auc))
            max_auc = auc
    pareto.sort(key=lambda t: t[0])
    ax.plot([p[0] for p in pareto], [p[1] for p in pareto], '--', color='#94A3B8', lw=1.3, label='帕累托前沿参考线', zorder=2)

    # Scatter by group
    for grp in group_colors:
        sub = [d for d in data if d[5] == grp]
        xs = [d[3] for d in sub]
        ys = [d[2] for d in sub]
        sz = [max(48, 35 * math.sqrt(d[1]) + 28) for d in sub]
        ax.scatter(xs, ys, s=sz, c=group_colors[grp], marker=group_markers[grp],
                   alpha=0.82, edgecolors='#1E293B', linewidths=0.9, label=grp, zorder=4)

    # Highlight LightTrackM ring
    ax.scatter([60.0], [0.5169], s=145, facecolors='none', edgecolors=C['red'], linewidths=2.0, zorder=5)

    # Labels
    for name, params, auc, fps, lost, grp, dx, dy, ha in data:
        p_str = '无参' if grp == '传统相关滤波' else f'{params:.2f}M'
        lbl = f'{name} ({p_str})'
        if name == 'LightTrackM':
            lbl = 'LightTrackM (1.60M)\n[跟丢率最低 15.57% | C++纯推理 1.76 ms]'
        ax.annotate(lbl, xy=(fps, auc), xytext=(dx, dy), textcoords='offset points',
                    ha=ha, va='center', fontsize=7.5 if name != 'LightTrackM' else 7.6,
                    fontweight='bold' if name in ('OSTrack-Base', 'LightTrackM', 'NanoTrack-V3', 'FEAR-XS') else 'normal',
                    color=C['red'] if name == 'LightTrackM' else C['slate'],
                    arrowprops=dict(arrowstyle='-', color='#94A3B8', lw=0.75) if abs(dx) > 10 or abs(dy) > 12 else None,
                    zorder=6)

    # Sleek FancyArrowPatch from LightTrackM toward target zone (using mutation_scale properly!)
    opt_arrow = FancyArrowPatch((66, 0.530), (320, 0.635),
                                connectionstyle='arc3,rad=-0.20',
                                arrowstyle='-|>', mutation_scale=16,
                                color=C['teal'], lw=1.9, ls='-.', zorder=5)
    ax.add_patch(opt_arrow)
    ax.text(205, 0.665, 'Rep-LightTrack 改进方向\n(重参数化 + 高密网格 + DAC)',
            ha='center', va='center', fontsize=7.8, fontweight='bold', color=C['teal'],
            bbox=dict(boxstyle='round,pad=0.22', fc='white', ec='#6EE7B7', lw=0.9, alpha=0.96), zorder=6)

    ax.set_xscale('log')
    ax.set_xlim(45, 900)
    ax.set_xticks([50, 80, 100, 150, 200, 300, 500, 700])
    ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_ylim(0.0, 0.72)
    ax.set_xlabel('框架推理吞吐量 / FPS（对数坐标，RTX 4080 SUPER 统一评测）', fontsize=9.2, fontweight='bold', color=C['navy'])
    ax.set_ylabel('跟踪成功率 Success (AUC)', fontsize=9.2, fontweight='bold', color=C['navy'])
    ax.grid(True, which='major', linestyle='--', alpha=0.45, zorder=0)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    ax.legend(loc='lower left', fontsize=8.0, frameon=True, framealpha=0.95, markerscale=0.72, ncol=2)
    ax.text(0.99, 0.03, '注：气泡面积正比于参数量平方根 √Params(M)；数据集为 DUT Anti-UAV 20 序列（24,804 帧）。',
            transform=ax.transAxes, ha='right', va='bottom', fontsize=7.4, color=C['muted'])

    save_fig(fig, 'fig09_sot_pareto', save_svg=True)


# ============================================================
# 图 10：AMFT 遮挡状态评估时序响应与系统物理链路图
# ============================================================
def draw_fig10():
    amft_p = r'd:\PyProjects\RGB_PTZ_Integrated\results\lighttrack\cpp_dml\amft.csv'
    frames, r_t, tau_t, ious = [], [], [], []
    with open(amft_p, encoding='utf-8') as f:
        for row in csv.DictReader(f):
            if row['seq'] == 'video04':
                fr = int(row['frame'])
                if 15 <= fr <= 145:
                    frames.append(fr)
                    r_t.append(float(row['r_t']))
                    tau_t.append(float(row['tau_t']))
                    ious.append(float(row['iou']))

    fig = plt.figure(figsize=(12.4, 5.4))
    gs = gridspec.GridSpec(1, 2, width_ratios=[1.10, 1.02], wspace=0.14)

    # Panel (a)
    ax1 = fig.add_subplot(gs[0, 0])
    frames_np, r_np, tau_np, iou_np = np.array(frames), np.array(r_t), np.array(tau_t), np.array(ious)

    ax1.plot(frames_np, r_np, color=C['blue'], lw=1.9, label=r'综合可靠度 $R(t)$', zorder=4)
    ax1.plot(frames_np, tau_np, color=C['red'], lw=1.5, ls='--', label=r'滑动窗口动态门限 $\tau(t)$', zorder=4)
    ax1.plot(frames_np, iou_np, color=C['teal'], lw=1.2, ls=':', alpha=0.85, label='真值交并比 IoU', zorder=3)
    ax1.fill_between(frames_np, r_np, tau_np, where=(r_np < tau_np), interpolate=True,
                     color='#FCA5A5', alpha=0.55, label=r'异常触发区间 ($R(t)<\tau(t)$)', zorder=2)

    min_idx = int(np.argmin(r_np))
    ax1.annotate(f'遮挡/干扰骤降\nR={r_np[min_idx]:.2f} < τ={tau_np[min_idx]:.2f}\n冻结更新并触发重检',
                 xy=(frames_np[min_idx], r_np[min_idx]), xytext=(frames_np[min_idx] + 16, r_np[min_idx] - 0.14),
                 fontsize=7.3, color=C['red'], fontweight='bold',
                 bbox=dict(boxstyle='round,pad=0.22', fc='#FEF2F2', ec='#FCA5A5', lw=0.8),
                 arrowprops=dict(arrowstyle='-|>', color=C['red'], lw=1.1), zorder=6)

    ax1.annotate('稳态巡航 (R > τ)\n检测模块休眠',
                 xy=(26, r_np[11]), xytext=(20, 0.30),
                 fontsize=7.3, color=C['teal'], fontweight='bold',
                 bbox=dict(boxstyle='round,pad=0.22', fc='#ECFDF5', ec='#6EE7B7', lw=0.8),
                 arrowprops=dict(arrowstyle='-|>', color=C['teal'], lw=1.0), zorder=6)

    ax1.set_xlim(15, 145)
    ax1.set_ylim(0.15, 1.05)
    ax1.set_xlabel('视频序列帧号（DUT Anti-UAV video04 实测）', fontsize=8.6, fontweight='bold', color=C['navy'])
    ax1.set_ylabel('归一化评估得分 / IoU', fontsize=8.6, fontweight='bold', color=C['navy'])
    ax1.set_title('(a) AMFT 三维可靠度评估与动态门限时序响应', fontsize=9.2, fontweight='bold', color=C['navy'], pad=8)
    ax1.grid(True, linestyle='--', alpha=0.45, zorder=0)
    ax1.spines['top'].set_visible(False)
    ax1.spines['right'].set_visible(False)
    ax1.legend(loc='lower right', fontsize=7.3, frameon=True, framealpha=0.94)

    # Panel (b)
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.set_xlim(0, 6.2)
    ax2.set_ylim(0, 5.2)
    ax2.axis('off')
    ax2.set_title('(b) 反无人机光电云台跟踪系统物理连接链路', fontsize=9.2, fontweight='bold', color=C['navy'], pad=8)

    def b2(x, y, w, h, t, s='', fc='#FFFFFF', ec=C['blue'], lw=1.35, ts=8.0, ss=6.7):
        p = FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.08',
                           facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3)
        ax2.add_patch(p)
        if s:
            ax2.text(x+w/2, y+h*0.66, t, ha='center', va='center', fontsize=ts, fontweight='bold', color=C['slate'], zorder=4)
            ax2.text(x+w/2, y+h*0.28, s, ha='center', va='center', fontsize=ss, color=C['muted'], zorder=4, linespacing=1.18)
        else:
            ax2.text(x+w/2, y+h/2, t, ha='center', va='center', fontsize=ts, fontweight='bold', color=C['slate'], zorder=4)

    def g2(x, y, w, h, lbl, ec, lc):
        p = FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.10',
                           facecolor='#F8FAFC', edgecolor=ec, linewidth=1.1, linestyle='--', zorder=1)
        ax2.add_patch(p)
        ax2.text(x+0.12, y+h-0.14, lbl, ha='left', va='top', fontsize=7.9, fontweight='bold', color=lc, zorder=2)

    def a2(x1, y1, x2, y2, col=C['slate'], style='<->', txt='', tx=None, ty=None):
        arr = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=f'{style},head_length=4.5,head_width=2.8',
                              color=col, linewidth=1.3, zorder=5)
        ax2.add_patch(arr)
        if txt:
            ax2.text((x1+x2)/2 if tx is None else tx, (y1+y2)/2 if ty is None else ty, txt,
                     ha='center', va='center', fontsize=6.6, color=col,
                     bbox=dict(boxstyle='round,pad=0.08', fc='white', ec='none', alpha=0.9), zorder=6)

    g2(0.10, 2.95, 1.75, 2.00, '光学变焦相机机芯', C['blue'], C['blue'])
    b2(0.22, 4.02, 1.50, 0.56, '光学变焦镜头', fc=C['blue_bg'], ec=C['blue'])
    b2(0.22, 3.15, 1.50, 0.66, 'JP1: 36P 排线座', '视频/控制/供电', fc=C['blue_bg'], ec=C['blue'])

    g2(2.28, 2.95, 1.75, 2.00, '接口板（转换板）', C['purple'], C['purple'])
    b2(2.40, 4.02, 1.50, 0.56, 'P1: RJ45 网口', fc=C['purple_bg'], ec=C['purple'])
    b2(2.40, 3.15, 1.50, 0.66, 'JP1: 36P + DC12V', '信号转接与供电', fc=C['purple_bg'], ec=C['purple'])

    g2(4.45, 0.40, 1.65, 4.55, '计算平台\n(上位机 / RK3588)', C['teal'], C['teal'])
    b2(4.57, 3.65, 1.40, 0.68, '有线网口 RJ45', '视频流/镜头指令', fc=C['teal_bg'], ec=C['teal'])
    b2(4.57, 2.25, 1.40, 1.05, 'C++/Qt 跟踪与\n视觉伺服核心', '检测+跟踪+AMFT\nKF前馈+PID', fc='#CCFBF1', ec=C['teal'], lw=1.6)
    b2(4.57, 0.72, 1.40, 0.72, 'USB / 串口接口', '伺服控制输出', fc=C['teal_bg'], ec=C['teal'])

    g2(0.10, 0.40, 1.85, 2.15, '双轴光电云台', C['navy'], C['navy'])
    b2(0.22, 0.62, 1.60, 1.42, '下部航空总线接口', 'DC24V + GND 供电\nRS485 Pelco-D 通信\n方位/俯仰角度回传', fc=C['blue_bg'], ec=C['navy'], ss=6.6)

    b2(2.34, 1.86, 1.66, 0.62, '双路直流电源', 'DC12V(相机) | DC24V(云台)', fc=C['amber_bg'], ec=C['amber'], ts=7.7, ss=6.1)
    b2(2.34, 0.68, 1.66, 0.78, 'USB 转 RS485\n电平转换器', 'Pelco-D 双向透传', fc='#F1F5F9', ec=C['slate'], ss=6.5)

    a2(1.74, 3.48, 2.38, 3.48, C['blue'], '<->', '36P\n指令/数据', ty=3.76)
    a2(3.92, 4.30, 4.55, 4.02, C['purple'], '<->', 'RJ45\n视频/SDK', tx=4.22, ty=4.42)
    a2(3.15, 2.50, 3.15, 3.13, C['amber'], '-|>', 'DC12V', tx=3.48, ty=2.76)
    ax2.plot([2.32, 2.08, 2.08], [2.17, 2.17, 1.55], color=C['amber'], lw=1.25, zorder=4)
    a2(2.08, 1.55, 1.84, 1.55, C['amber'], '-|>', 'DC24V', tx=2.10, ty=2.34)
    a2(1.84, 1.06, 2.32, 1.06, C['navy'], '<->', 'RS485', ty=0.84)
    a2(4.02, 1.06, 4.55, 1.06, C['slate'], '<->', 'USB', ty=0.84)
    a2(5.27, 3.63, 5.27, 3.32, C['teal'], '<->')
    a2(5.27, 2.23, 5.27, 1.46, C['teal'], '<->')

    save_fig(fig, 'fig10_amft_and_hardware_link', save_svg=True)


if __name__ == '__main__':
    draw_fig08()
    draw_fig09()
    draw_fig10()
