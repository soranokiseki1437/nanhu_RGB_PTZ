import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

# Unified academic typography & palette
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['svg.fonttype'] = 'none'

SRC_DIR = r'd:\PyProjects\RGB_PTZ_Integrated\课题\开题\02_图表与绘图源码\src'
EXP_DIR = r'd:\PyProjects\RGB_PTZ_Integrated\课题\开题\02_图表与绘图源码\export'
os.makedirs(SRC_DIR, exist_ok=True)
os.makedirs(EXP_DIR, exist_ok=True)

C = {
    'navy': '#1B365D',
    'blue': '#2B6CB0',
    'blue_bg': '#EBF4FF',
    'teal': '#1D7A68',
    'teal_bg': '#E6F6F2',
    'amber': '#B76E00',
    'amber_bg': '#FEF6E4',
    'red': '#B83232',
    'red_bg': '#FDECEC',
    'purple': '#5B4B8A',
    'purple_bg': '#F2EFFA',
    'slate': '#334155',
    'gray_bg': '#F8FAFC',
    'gray_border': '#CBD5E1',
    'text': '#1E293B',
    'muted': '#475569',
}

def save_fig(fig, name):
    fig.savefig(os.path.join(SRC_DIR, f'{name}.svg'), bbox_inches='tight', facecolor='white')
    fig.savefig(os.path.join(EXP_DIR, f'{name}.png'), dpi=450, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'Saved {name}.svg & .png')

def box(ax, x, y, w, h, title, sub='', fc='#FFFFFF', ec='#2B6CB0', lw=1.4,
        title_size=9.5, sub_size=7.8, title_color='#1E293B', sub_color='#475569',
        bold=True, radius=0.08, ls='-'):
    p = FancyBboxPatch((x, y), w, h, boxstyle=f'round,pad=0.02,rounding_size={radius}',
                       facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=3)
    ax.add_patch(p)
    if sub:
        ax.text(x + w/2, y + h*0.64, title, ha='center', va='center',
                fontsize=title_size, fontweight='bold' if bold else 'normal', color=title_color, zorder=4)
        ax.text(x + w/2, y + h*0.28, sub, ha='center', va='center',
                fontsize=sub_size, color=sub_color, zorder=4, linespacing=1.22)
    else:
        ax.text(x + w/2, y + h/2, title, ha='center', va='center',
                fontsize=title_size, fontweight='bold' if bold else 'normal', color=title_color, zorder=4, linespacing=1.22)

def group_box(ax, x, y, w, h, label, fc='#F8FAFC', ec='#94A3B8', label_color='#1B365D', ls='--', lw=1.2):
    p = FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.12',
                       facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=1)
    ax.add_patch(p)
    ax.text(x + 0.14, y + h - 0.18, label, ha='left', va='top',
            fontsize=9.2, fontweight='bold', color=label_color, zorder=2)

def arrow(ax, x1, y1, x2, y2, color='#334155', lw=1.35, ls='-', rad=0.0, text='', tx=None, ty=None, tsize=7.5):
    arr = FancyArrowPatch((x1, y1), (x2, y2),
                          connectionstyle=f'arc3,rad={rad}',
                          arrowstyle='-|>,head_length=5.5,head_width=3.2',
                          color=color, linewidth=lw, linestyle=ls, zorder=5)
    ax.add_patch(arr)
    if text:
        mx = (x1 + x2)/2 if tx is None else tx
        my = (y1 + y2)/2 if ty is None else ty
        ax.text(mx, my, text, ha='center', va='center', fontsize=tsize, color=color,
                bbox=dict(boxstyle='round,pad=0.12', fc='white', ec='none', alpha=0.88), zorder=6)


# ============================================================
# 图 1：课题总体技术路线流程图
# ============================================================
def draw_fig01():
    fig, ax = plt.subplots(figsize=(12.2, 6.2))
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 6.2)
    ax.axis('off')

    # Stage 1: 基线诊断与瓶颈归因
    group_box(ax, 0.2, 0.4, 2.35, 5.45, '一、基线诊断与瓶颈归因', fc='#F8FAFC', ec='#64748B', label_color=C['navy'])
    box(ax, 0.35, 4.15, 2.05, 1.15, '11类目标检测基线评测', '300轮同协议 / 双验证集\n亚网格锚点与空帧误报诊断', fc=C['blue_bg'], ec=C['blue'])
    box(ax, 0.35, 2.55, 2.05, 1.15, '14款单目标跟踪评测', 'DUT Anti-UAV 20序列\n精度-速度-跟丢率基线归因', fc=C['teal_bg'], ec=C['teal'])
    box(ax, 0.35, 0.70, 2.05, 1.40, '三类耦合核心痛点', '• 远距极小目标漏检与偏移\n• 端侧算力与跟踪精度矛盾\n• 遮挡/变焦/云台控制滞后', fc=C['red_bg'], ec=C['red'])
    arrow(ax, 1.375, 4.13, 1.375, 3.74, C['slate'])
    arrow(ax, 1.375, 2.53, 1.375, 2.14, C['slate'])

    # Stage 2: 轻量化感知算法改进
    group_box(ax, 2.95, 0.4, 3.25, 5.45, '二、核心感知算法轻量化改进', fc='#F8FAFC', ec=C['blue'], label_color=C['blue'])
    box(ax, 3.12, 3.30, 2.90, 2.00, 'BiSGP-YOLO11 无人机目标检测',
        '• BiSGPFusion 双向亚像素门控融合\n• P5-Slim 通道精简与 P3/P4 宽瓶颈\n• Signed-Head 连续偏移回归头\n• SBL1-CIoU 尺度均衡回归损失',
        fc=C['blue_bg'], ec=C['blue'], title_size=9.4, sub_size=7.7)
    box(ax, 3.12, 0.70, 2.90, 2.15, 'Rep-LightTrack 单目标跟踪',
        '• RepVGG-A0 重参数化骨干 (Stride=8)\n• MFFN 浅层对齐与 SE 通道门控融合\n• DAC 动态注意力相关匹配模块\n• 中心度双塔头与限幅指数尺度回归',
        fc=C['teal_bg'], ec=C['teal'], title_size=9.4, sub_size=7.7)
    ax.text(4.57, 3.05, '静态 ONNX 接口契约（无非标准算子）', ha='center', va='center',
            fontsize=7.6, color=C['navy'], fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.18', fc='#EFF6FF', ec='#93C5FD', lw=0.8), zorder=5)

    # Stage 3: 协同重捕与平滑伺服控制
    group_box(ax, 6.60, 0.4, 2.75, 5.45, '三、协同重捕与视觉伺服闭环', fc='#F8FAFC', ec=C['amber'], label_color=C['amber'])
    box(ax, 6.76, 3.45, 2.43, 1.85, '检测-跟踪自适应协同重捕',
        '• AMFT 三维评估与动态门限\n• 四态状态机按需唤醒检测\n• 初始外观核验与分级重检\n• 光学变焦双触发尺度校准',
        fc=C['amber_bg'], ec=C['amber'], title_size=9.2, sub_size=7.6)
    box(ax, 6.76, 0.70, 2.43, 2.15, '云台滞后补偿与平滑伺服',
        '• 4D 常速度卡尔曼状态观测器\n• 超前位置预测与速度前馈\n• 防抖死区与双向限幅 PID\n• 丢失重捕速度/积分重置防抖',
        fc=C['purple_bg'], ec=C['purple'], title_size=9.2, sub_size=7.6)
    arrow(ax, 7.975, 3.43, 7.975, 2.89, C['amber'], text='位置与状态')

    # Stage 4: RK3588 嵌入式部署与实测
    group_box(ax, 9.75, 0.4, 2.25, 5.45, '四、嵌入式部署与实测', fc='#F8FAFC', ec=C['teal'], label_color=C['teal'])
    box(ax, 9.90, 4.10, 1.95, 1.20, 'INT8 定点量化转换', '空域真实校准集\n精度/时延联合评测', fc=C['teal_bg'], ec=C['teal'])
    box(ax, 9.90, 2.45, 1.95, 1.25, '三核 NPU 异步调度', 'Core0 跟踪常驻独占\nCore1/2 检测按需唤醒', fc=C['blue_bg'], ec=C['blue'])
    box(ax, 9.90, 0.70, 1.95, 1.35, '整机集成与外场验证', '变焦相机+双轴云台\n多距离实飞闭环评测', fc=C['amber_bg'], ec=C['amber'])
    arrow(ax, 10.875, 4.08, 10.875, 3.74, C['slate'])
    arrow(ax, 10.875, 2.43, 10.875, 2.09, C['slate'])

    # Inter-stage arrows
    arrow(ax, 2.57, 4.55, 3.10, 4.55, C['blue'], text='驱动改进', ty=4.77)
    arrow(ax, 2.57, 1.75, 3.10, 1.75, C['teal'], text='驱动改进', ty=1.97)
    arrow(ax, 6.04, 4.40, 6.74, 4.40, C['blue'], text='按需重检', ty=4.62)
    arrow(ax, 6.04, 1.85, 6.74, 3.90, C['teal'], rad=-0.12, text='高频主跟踪', tx=6.37, ty=2.95)
    arrow(ax, 9.21, 4.40, 9.88, 4.65, C['slate'])
    arrow(ax, 9.21, 1.80, 9.88, 1.50, C['slate'])

    # Bottom feedback loop arrow (clean orthogonal path)
    ax.plot([10.875, 10.875, 1.375], [0.68, 0.24, 0.24], color=C['muted'], lw=1.2, ls='--', zorder=2)
    arrow(ax, 1.375, 0.24, 1.375, 0.68, C['muted'], lw=1.2, ls='--')
    ax.text(6.1, 0.12, '实测误差反馈与参数闭环迭代优化', ha='center', va='center', fontsize=8.0, color=C['muted'])

    save_fig(fig, 'fig01_overall_roadmap')


# ============================================================
# 图 2：BiSGP-YOLO11 无人机目标检测网络整体结构图
# ============================================================
def draw_fig02():
    fig, ax = plt.subplots(figsize=(12.4, 5.8))
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 5.8)
    ax.axis('off')

    # Regions
    group_box(ax, 0.15, 0.35, 3.15, 5.20, '主干特征提取（Backbone）', fc='#F8FAFC', ec=C['blue'], label_color=C['navy'])
    group_box(ax, 3.60, 0.35, 4.95, 5.20, '多尺度特征融合颈部（BiSGP-PAN Neck）', fc='#F8FAFC', ec=C['teal'], label_color=C['teal'])
    group_box(ax, 8.85, 0.35, 3.40, 5.20, '连续偏移检测头（Signed-Head）', fc='#F8FAFC', ec=C['amber'], label_color=C['amber'])

    # Backbone column
    box(ax, 0.35, 4.45, 2.75, 0.68, '输入图像  1×3×640×640', '静态固定分辨率输入', fc='#FFFFFF', ec=C['slate'], title_size=8.8)
    box(ax, 0.35, 3.55, 2.75, 0.68, 'Stem + Stage1 → P2/4', '160×160 浅层高分辨率特征', fc=C['blue_bg'], ec=C['blue'], title_size=8.8)
    box(ax, 0.35, 2.60, 2.75, 0.72, 'Stage2 (P3-C3k 宽瓶颈) → P3/8', '80×80 小目标核心特征层', fc='#DBEAFE', ec=C['blue'], lw=1.8, title_size=8.6)
    box(ax, 0.35, 1.65, 2.75, 0.72, 'Stage3 (P4-C3k 宽瓶颈) → P4/16', '40×40 中尺度语义特征层', fc='#DBEAFE', ec=C['blue'], lw=1.8, title_size=8.6)
    box(ax, 0.35, 0.58, 2.75, 0.82, 'Stage4 (P5-Slim 精简) + SPPF/C2PSA', '20×20 压缩深层通道冗余\n算力回投至 P3/P4 浅中层', fc=C['purple_bg'], ec=C['purple'], lw=1.6, title_size=8.4)
    arrow(ax, 1.725, 4.43, 1.725, 4.25, C['slate'])
    arrow(ax, 1.725, 3.53, 1.725, 3.34, C['slate'])
    arrow(ax, 1.725, 2.58, 1.725, 2.39, C['slate'])
    arrow(ax, 1.725, 1.63, 1.725, 1.42, C['slate'])

    # Neck - Top-down + BiSGPFusion
    box(ax, 3.85, 3.85, 2.20, 0.72, 'S2DDown 无损下采样', '2×2 分组卷积四相位重排\n160×160 → 80×80 (P2\')', fc=C['teal_bg'], ec=C['teal'], lw=1.7, title_size=8.5)
    box(ax, 3.85, 2.55, 2.20, 0.92, 'BiSGPFusion 双向门控融合', '联合 Up(P4)、P3、P2\' 生成门控\n残差保底加权注入 P3 分支', fc='#CCFBF1', ec=C['teal'], lw=2.0, title_size=8.7)
    box(ax, 3.85, 1.65, 2.20, 0.68, 'Up(P5) + Concat + C3k2', '40×40 自顶向下语义融合', fc=C['teal_bg'], ec=C['teal'], title_size=8.4)
    box(ax, 3.85, 0.65, 2.20, 0.68, 'P5-Slim 深层语义特征', '20×20 上采样输入', fc=C['purple_bg'], ec=C['purple'], title_size=8.4)

    # Neck - Bottom-up PAN column
    box(ax, 6.45, 2.60, 1.92, 0.76, 'N3 (80×80) 输出特征', 'C3k2 强化小目标细节', fc='#E0F2FE', ec=C['blue'], lw=1.6, title_size=8.5)
    box(ax, 6.45, 1.65, 1.92, 0.72, 'N4 (40×40) 输出特征', 'Down(N3)+P4 → C3k2', fc='#E0F2FE', ec=C['blue'], title_size=8.5)
    box(ax, 6.45, 0.65, 1.92, 0.72, 'N5 (20×20) 输出特征', 'Down(N4)+P5 → C3k2', fc='#E0F2FE', ec=C['blue'], title_size=8.5)

    # Backbone -> Neck arrows
    arrow(ax, 3.12, 3.95, 3.83, 4.18, C['teal'])
    arrow(ax, 4.95, 3.83, 4.95, 3.49, C['teal'])
    arrow(ax, 3.12, 2.96, 3.83, 2.96, C['blue'])
    arrow(ax, 3.12, 1.99, 3.83, 1.99, C['blue'])
    arrow(ax, 3.12, 0.99, 3.83, 0.99, C['purple'])
    arrow(ax, 4.95, 1.35, 4.95, 1.63, C['teal'], text='Up', tx=5.22)
    arrow(ax, 4.95, 2.35, 4.95, 2.53, C['teal'], text='Up', tx=5.22)

    # Top-down -> Bottom-up arrows
    arrow(ax, 6.07, 2.98, 6.43, 2.98, C['teal'])
    arrow(ax, 6.07, 1.99, 6.43, 1.99, C['teal'])
    arrow(ax, 6.07, 0.99, 6.43, 0.99, C['teal'])
    arrow(ax, 7.41, 2.58, 7.41, 2.39, C['blue'], text='↓2×', tx=7.72)
    arrow(ax, 7.41, 1.63, 7.41, 1.39, C['blue'], text='↓2×', tx=7.72)

    # Head column
    box(ax, 9.05, 2.60, 1.55, 0.76, 'Signed-Head\nP3 (80×80)', '6400 网格', fc=C['amber_bg'], ec=C['amber'], lw=1.6, title_size=8.3, sub_size=7.4)
    box(ax, 9.05, 1.65, 1.55, 0.72, 'Signed-Head\nP4 (40×40)', '1600 网格', fc=C['amber_bg'], ec=C['amber'], lw=1.6, title_size=8.3, sub_size=7.4)
    box(ax, 9.05, 0.65, 1.55, 0.72, 'Signed-Head\nP5 (20×20)', '400 网格', fc=C['amber_bg'], ec=C['amber'], lw=1.6, title_size=8.3, sub_size=7.4)

    arrow(ax, 8.39, 2.98, 9.03, 2.98, C['amber'])
    arrow(ax, 8.39, 1.99, 9.03, 1.99, C['amber'])
    arrow(ax, 8.39, 0.99, 9.03, 0.99, C['amber'])

    box(ax, 10.82, 1.75, 1.28, 1.65, '静态单张量输出\n1×5×8400', '取消 DFL 分布分支\n允许负向偏移\n(x, y, w, h, cls)', fc='#FFFBEB', ec=C['amber'], lw=1.8, title_size=8.2, sub_size=7.2)
    arrow(ax, 10.62, 2.98, 10.80, 2.85, C['amber'])
    arrow(ax, 10.62, 2.00, 10.80, 2.35, C['amber'])
    arrow(ax, 10.62, 1.00, 10.80, 1.95, C['amber'])

    # Training-only loss box
    box(ax, 9.05, 3.92, 3.05, 1.15, '训练期联合监督（零推理开销）',
        '• 纯 IoU 任务对齐正负样本分配\n• SBL1-CIoU：CIoU + 尺度均衡有符号 L1\n• 推理期不增设 P2 检测头',
        fc=C['red_bg'], ec=C['red'], ls='--', lw=1.3, title_size=8.5, sub_size=7.4)
    arrow(ax, 10.55, 3.90, 10.55, 3.43, C['red'], ls='--', text='仅训练期', tx=11.18, ty=3.66)

    save_fig(fig, 'fig02_bisgp_yolo11_arch')


# ============================================================
# 图 3：BiSGPFusion 与连续偏移回归头结构示意图
# ============================================================
def draw_fig03():
    fig, ax = plt.subplots(figsize=(12.4, 5.4))
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 5.4)
    ax.axis('off')

    # Panel (a): BiSGPFusion
    group_box(ax, 0.15, 0.30, 6.25, 4.90, '(a) 双向浅层亚像素门控融合模块（BiSGPFusion）', fc='#F8FAFC', ec=C['teal'], label_color=C['teal'])

    box(ax, 0.35, 3.95, 1.45, 0.65, 'P2 (160×160)', '浅层高分辨细节', fc=C['blue_bg'], ec=C['blue'], title_size=8.4)
    box(ax, 2.15, 3.95, 1.85, 0.65, 'S2DDown (2×2分组卷积)', '四相位无损重排+1×1投影', fc=C['teal_bg'], ec=C['teal'], lw=1.6, title_size=8.1)
    box(ax, 4.35, 3.95, 1.15, 0.65, "P2' (80×80)", '对齐 P3 尺度', fc='#CCFBF1', ec=C['teal'], title_size=8.4)
    arrow(ax, 1.82, 4.275, 2.13, 4.275, C['teal'])
    arrow(ax, 4.02, 4.275, 4.33, 4.275, C['teal'])

    box(ax, 0.35, 2.60, 1.45, 0.62, 'P3 (80×80)', '中层特征', fc=C['blue_bg'], ec=C['blue'], title_size=8.4)
    box(ax, 0.35, 1.55, 1.45, 0.62, 'Up(P4) (80×80)', '高层语义', fc=C['purple_bg'], ec=C['purple'], title_size=8.4)

    # Gate branch
    box(ax, 2.25, 2.45, 1.35, 0.65, 'Concat 拼接', 'Up(P4), P3, P2\'', fc='#FFFFFF', ec=C['slate'], title_size=8.2)
    box(ax, 2.10, 1.25, 2.35, 0.85, '空间门控分支 G(·)', 'Conv1×1 → DWConv3×3\n→ Conv1×1 → Sigmoid', fc=C['amber_bg'], ec=C['amber'], lw=1.5, title_size=8.3)
    box(ax, 4.78, 1.35, 1.38, 0.68, '残差保底加权', '0.5 + G(·)', fc='#FEF3C7', ec=C['amber'], lw=1.6, title_size=8.3)

    # Multiply node
    circ = patches.Circle((5.47, 2.95), 0.24, facecolor='#CCFBF1', edgecolor=C['teal'], linewidth=1.8, zorder=4)
    ax.add_patch(circ)
    ax.text(5.47, 2.95, '⊙', ha='center', va='center', fontsize=13, fontweight='bold', color=C['teal'], zorder=5)

    # Output concat
    box(ax, 4.35, 0.48, 1.88, 0.60, '输出至 P3 分支', 'Concat(Up(P4), P3, F2)', fc='#DBEAFE', ec=C['blue'], lw=1.6, title_size=8.2)

    # Arrows inside (a)
    arrow(ax, 1.82, 2.91, 2.23, 2.82, C['blue'])
    arrow(ax, 1.82, 1.86, 2.23, 2.65, C['purple'])
    arrow(ax, 4.92, 3.93, 2.95, 3.12, C['teal'], rad=0.10)
    arrow(ax, 2.92, 2.43, 2.92, 2.12, C['amber'])
    arrow(ax, 4.47, 1.68, 4.76, 1.68, C['amber'])
    arrow(ax, 5.47, 2.05, 5.47, 2.69, C['amber'])
    arrow(ax, 5.47, 3.93, 5.47, 3.21, C['teal'], text="P2'", tx=5.72, ty=3.58)
    # Route F2 cleanly right-around to output box
    ax.plot([5.71, 6.26, 6.26], [2.95, 2.95, 0.78], color=C['teal'], lw=1.35, zorder=3)
    arrow(ax, 6.26, 0.78, 6.25, 0.78, C['teal'], lw=0) if False else None
    ax.plot([5.71, 6.28, 6.28], [2.95, 2.95, 0.78], color=C['teal'], lw=1.35, zorder=3) if False else None
    ax.text(5.98, 3.12, 'F2', ha='center', va='center', fontsize=7.6, color=C['teal'], fontweight='bold')
    arrow(ax, 6.26, 0.78, 6.23, 0.78, C['teal'], lw=1.35)
    # Bypass Up(P4) & P3 to output
    ax.plot([1.07, 1.07, 4.33], [1.53, 0.78, 0.78], color=C['muted'], lw=1.1, ls='--', zorder=2)
    arrow(ax, 4.05, 0.78, 4.33, 0.78, C['muted'], lw=1.1, ls='--')
    ax.text(2.55, 0.60, 'Up(P4) 与 P3 旁路汇入', ha='center', va='center', fontsize=7.4, color=C['muted'])

    # Panel (b): DFL vs Signed-Head Geometry
    group_box(ax, 6.65, 0.30, 5.60, 4.90, '(b) 亚网格极小目标：常规 DFL 回归 vs Signed-Head 连续偏移', fc='#F8FAFC', ec=C['amber'], label_color=C['amber'])

    def draw_grid_panel(ox, oy, title, is_signed):
        ax.text(ox + 1.22, oy + 2.65, title, ha='center', va='center', fontsize=8.6,
                fontweight='bold', color=C['teal'] if is_signed else C['red'])
        # Draw 3x3 P3 stride-8 grid cells (each cell = 0.78 units -> 8 px)
        cell = 0.78
        for i in range(4):
            ax.plot([ox + i*cell, ox + i*cell], [oy, oy + 3*cell], color='#CBD5E1', lw=0.9, zorder=2)
            ax.plot([ox, ox + 3*cell], [oy + i*cell, oy + i*cell], color='#CBD5E1', lw=0.9, zorder=2)
        # Anchor centers at cell midpoints
        for i in range(3):
            for j in range(3):
                cx = ox + (i + 0.5)*cell
                cy = oy + (j + 0.5)*cell
                is_sel = (i == 1 and j == 1)
                ax.plot(cx, cy, 'o', ms=6.0 if is_sel else 3.5,
                        color=C['navy'] if is_sel else '#94A3B8', zorder=4)
        # Ground truth tiny box (<6 px, sitting strictly BETWEEN anchor centers!)
        # Anchor (1,1) is at (ox+1.5*cell, oy+1.5*cell). Put tiny GT box to its upper-right between anchors
        gx1, gy1, gw, gh = ox + 1.66*cell, oy + 1.64*cell, 0.56*cell, 0.50*cell
        gt = patches.Rectangle((gx1, gy1), gw, gh, lw=2.0, edgecolor='#15803D', facecolor='#BBF7D0', alpha=0.65, zorder=5)
        ax.add_patch(gt)
        ax.text(gx1 + gw/2, gy1 + gh + 0.14, '极小真值框(<6px)', ha='center', va='bottom', fontsize=7.2, color='#15803D', fontweight='bold', zorder=7)

        ax_sel_x, ax_sel_y = ox + 1.5*cell, oy + 1.5*cell
        if not is_signed:
            # DFL non-negative constraint forces predicted box to contain anchor (ax_sel_x, ax_sel_y)
            px1, py1 = ax_sel_x, ax_sel_y
            pw, ph = (gx1 + gw) - px1, (gy1 + gh) - py1
            pr = patches.Rectangle((px1, py1), pw, ph, lw=1.8, ls='--', edgecolor=C['red'], facecolor='#FECACA', alpha=0.35, zorder=4)
            ax.add_patch(pr)
            ax.text(ox + 1.17, oy - 0.25, '非负约束 l,t ≥ 0 强制包络框外锚点\n产生固有定位偏差（IoU 上限受限）',
                    ha='center', va='top', fontsize=7.4, color=C['red'])
        else:
            # Signed-Head allows negative offset l < 0, t < 0 -> exact alignment!
            pr = patches.Rectangle((gx1 - 0.02, gy1 - 0.02), gw + 0.04, gh + 0.04,
                                   lw=1.8, ls='--', edgecolor=C['blue'], facecolor='none', zorder=6)
            ax.add_patch(pr)
            arrow(ax, ax_sel_x, ax_sel_y, gx1, gy1, C['blue'], lw=1.3)
            ax.text(ax_sel_x - 0.05, ax_sel_y - 0.22, '允许负偏移\nl<0, t<0', ha='center', va='top', fontsize=7.2, color=C['blue'], fontweight='bold')
            ax.text(ox + 1.17, oy - 0.25, '取消 DFL 概率分布，直接预测有符号连续偏移\n叠加 SBL1-CIoU 突破亚网格定位上限',
                    ha='center', va='top', fontsize=7.4, color=C['teal'])

    draw_grid_panel(6.92, 1.85, '常规 DFL 检测头 (reg_max=16)', is_signed=False)
    draw_grid_panel(9.62, 1.85, 'Signed-Head (reg_max=1)', is_signed=True)

    # Formula bar at bottom of panel (b)
    box(ax, 6.85, 0.48, 5.20, 0.58,
        r'SBL1-CIoU 辅助损失：$L = L_{\mathrm{CIoU}} + \lambda \cdot \|t - t^*\|_1 / (\sqrt{w \cdot h} + \tau_0)$（仅训练期生效）',
        fc='#FFFBEB', ec=C['amber'], lw=1.2, title_size=7.4, bold=False, title_color=C['navy'])

    save_fig(fig, 'fig03_bisgp_and_signed_head')


# ============================================================
# 图 4：轻量化单目标跟踪网络 Rep-LightTrack 结构图
# ============================================================
def draw_fig04():
    fig, ax = plt.subplots(figsize=(12.6, 5.9))
    ax.set_xlim(0, 12.6)
    ax.set_ylim(0, 5.9)
    ax.axis('off')

    # Template branch (top)
    group_box(ax, 0.15, 3.35, 5.55, 2.35, '模板分支（初始化单次前向计算）', fc='#F8FAFC', ec=C['blue'], label_color=C['blue'])
    box(ax, 0.32, 3.88, 1.35, 1.15, '模板图像 Z\n1×3×127×127', '首帧目标裁剪', fc='#FFFFFF', ec=C['slate'], title_size=8.3)
    box(ax, 1.92, 3.88, 1.72, 1.15, 'RepVGG-A0 骨干\n(共享权重, Stride=8)', 'Stage1 + Stage2\n推理单路 3×3 折叠', fc=C['blue_bg'], ec=C['blue'], lw=1.7, title_size=8.2)
    box(ax, 3.90, 3.88, 1.65, 1.15, 'MFFN + 均值池化', '浅层对齐 + SE门控\n输出 8×8 模板特征', fc=C['teal_bg'], ec=C['teal'], lw=1.6, title_size=8.2)
    arrow(ax, 1.69, 4.45, 1.90, 4.45, C['blue'])
    arrow(ax, 3.66, 4.45, 3.88, 4.45, C['teal'])

    # Search branch (middle/bottom-left)
    group_box(ax, 0.15, 0.35, 5.55, 2.75, '搜索分支（逐帧高频前向，训练态总参数 1.49 M）', fc='#F8FAFC', ec=C['teal'], label_color=C['teal'])
    box(ax, 0.32, 1.45, 1.35, 1.15, '搜索图像 X\n1×3×255×255', '当前帧搜索窗', fc='#FFFFFF', ec=C['slate'], title_size=8.3)
    box(ax, 1.92, 1.45, 1.72, 1.15, 'RepVGG-A0 骨干\n(共享权重, Stride=8)', '高密度特征网格\n输出 32×32', fc=C['blue_bg'], ec=C['blue'], lw=1.7, title_size=8.2)
    box(ax, 3.90, 1.45, 1.65, 1.15, 'MFFN 多尺度融合', 'Stride=2 Rep对齐\nSE 通道门控 + 残差', fc=C['teal_bg'], ec=C['teal'], lw=1.6, title_size=8.2)
    arrow(ax, 1.69, 2.02, 1.90, 2.02, C['teal'])
    arrow(ax, 3.66, 2.02, 3.88, 2.02, C['teal'])

    # Shared weight indicator
    ax.annotate('', xy=(2.78, 3.86), xytext=(2.78, 2.62),
                arrowprops=dict(arrowstyle='<->', color=C['navy'], lw=1.3, ls='--'), zorder=5)
    ax.text(3.38, 3.24, '权值共享', ha='center', va='center', fontsize=7.6, color=C['navy'], fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.12', fc='white', ec='none'))

    # Structural re-parameterization inset box (bottom left, 2 clean lines)
    box(ax, 0.32, 0.46, 5.23, 0.78,
        '结构重参数化等价折叠（训练多分支 → 推理单路 3×3 直链）',
        r'训练 3×3∥1×1∥Identity (含BN) $\Rightarrow$ 推理单路 3×3 Conv ($W=W_3+\mathrm{Pad}(W_1)+W_0$)',
        fc='#EFF6FF', ec='#60A5FA', lw=1.1, title_size=7.6, sub_size=6.5, title_color=C['navy'], sub_color=C['slate'])

    # DAC Matching Module (center)
    group_box(ax, 6.00, 1.30, 2.75, 4.40, '动态注意力相关匹配（DAC）', fc='#F8FAFC', ec=C['amber'], label_color=C['amber'])
    box(ax, 6.18, 4.30, 2.38, 0.88, '模板空间显著性门控', '突出模板前景目标区域\n抑制模板边缘背景噪声', fc=C['amber_bg'], ec=C['amber'], title_size=8.3)
    box(ax, 6.18, 3.05, 2.38, 0.92, '模板-搜索联合通道调制', '基于显著模板生成通道权重\n同步调制模板与搜索特征', fc='#FEF3C7', ec=C['amber'], lw=1.7, title_size=8.3)
    box(ax, 6.18, 1.62, 2.38, 1.05, '像素级相关 + RepConv 投影', '32×32 高密关联响应图\n增强相似杂波判别力', fc=C['teal_bg'], ec=C['teal'], lw=1.6, title_size=8.3)
    arrow(ax, 7.37, 4.28, 7.37, 3.99, C['amber'])
    arrow(ax, 7.37, 3.03, 7.37, 2.69, C['amber'])

    # Connect Template & Search to DAC
    arrow(ax, 5.57, 4.62, 6.16, 4.70, C['blue'])
    arrow(ax, 5.57, 2.02, 6.16, 3.38, C['teal'], rad=0.10)

    # Dual-tower Prediction Head (right)
    group_box(ax, 9.05, 1.30, 3.40, 4.40, '双塔预测头与小目标回归优化', fc='#F8FAFC', ec=C['purple'], label_color=C['purple'])
    box(ax, 9.23, 3.95, 1.55, 1.20, '分类/中心度\n共享特征塔', 'RepConv 堆叠\n输出 32×32', fc=C['purple_bg'], ec=C['purple'], lw=1.5, title_size=8.2)
    box(ax, 10.95, 4.55, 1.35, 0.62, '前景分类 C', '32×32 得分', fc='#FFFFFF', ec=C['purple'], title_size=7.9)
    box(ax, 10.95, 3.78, 1.35, 0.62, '中心度 M', '抑制畸变框', fc='#FFFFFF', ec=C['purple'], title_size=7.9)
    arrow(ax, 10.80, 4.72, 10.93, 4.84, C['purple'])
    arrow(ax, 10.80, 4.22, 10.93, 4.10, C['purple'])

    box(ax, 9.23, 2.95, 3.07, 0.65, '联合排序打分：S(x,y) = √[C(x,y)·M(x,y)]', '融合中心度质量约束抑制偏移候选', fc='#F3E8FF', ec=C['purple'], lw=1.3, title_size=7.8)
    arrow(ax, 11.62, 3.76, 11.62, 3.62, C['purple'])

    box(ax, 9.23, 1.55, 3.07, 1.12, '独立边界框回归特征塔', '限幅指数尺度解码：d = exp(clamp(p))·s\n消除极小尺度零点截断\n训练期消融：CIoU / Inner-CIoU / NWD', fc=C['amber_bg'], ec=C['amber'], lw=1.6, title_size=8.2, sub_size=7.3)

    # DAC -> Dual-tower arrows
    arrow(ax, 8.58, 2.30, 9.21, 4.45, C['purple'], rad=-0.08)
    arrow(ax, 8.58, 2.10, 9.21, 2.10, C['amber'])

    # Bottom static ONNX contract bar (2 clean lines)
    box(ax, 6.00, 0.35, 6.45, 0.76,
        '纯静态双输入部署接口：模板 (1×3×127×127) + 搜索 (1×3×255×255)',
        '全标准卷积基础算子，无动态分支拼接与访存碎片，适配 RK3588 INT8 定点量化部署',
        fc='#ECFDF5', ec=C['teal'], lw=1.2, title_size=7.8, sub_size=7.2, title_color=C['teal'], sub_color=C['slate'])

    save_fig(fig, 'fig04_rep_lighttrack_arch')


if __name__ == '__main__':
    draw_fig01()
    draw_fig02()
    draw_fig03()
    draw_fig04()
