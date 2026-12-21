import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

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
    'amber': '#B76E00',
    'amber_bg': '#FEF6E4',
    'red': '#B83232',
    'red_bg': '#FDECEC',
    'purple': '#5B4B8A',
    'purple_bg': '#F2EFFA',
    'slate': '#334155',
    'gray_bg': '#F8FAFC',
    'muted': '#475569',
}

def save_fig(fig, name):
    fig.savefig(os.path.join(SRC_DIR, f'{name}.svg'), bbox_inches='tight', facecolor='white')
    fig.savefig(os.path.join(EXP_DIR, f'{name}.png'), dpi=450, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'Saved {name}.svg & .png')

def box(ax, x, y, w, h, title, sub='', fc='#FFFFFF', ec='#2B6CB0', lw=1.4,
        title_size=9.0, sub_size=7.5, title_color='#1E293B', sub_color='#475569',
        bold=True, radius=0.08, ls='-'):
    p = FancyBboxPatch((x, y), w, h, boxstyle=f'round,pad=0.02,rounding_size={radius}',
                       facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=3)
    ax.add_patch(p)
    if sub:
        ax.text(x + w/2, y + h*0.66, title, ha='center', va='center',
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
    ax.text(x + 0.14, y + h - 0.16, label, ha='left', va='top',
            fontsize=8.8, fontweight='bold', color=label_color, zorder=2)

def arrow(ax, x1, y1, x2, y2, color='#334155', lw=1.35, ls='-', rad=0.0, text='', tx=None, ty=None, tsize=7.3):
    arr = FancyArrowPatch((x1, y1), (x2, y2),
                          connectionstyle=f'arc3,rad={rad}',
                          arrowstyle='-|>,head_length=5.5,head_width=3.2',
                          color=color, linewidth=lw, linestyle=ls, zorder=5)
    ax.add_patch(arr)
    if text:
        mx = (x1 + x2)/2 if tx is None else tx
        my = (y1 + y2)/2 if ty is None else ty
        ax.text(mx, my, text, ha='center', va='center', fontsize=tsize, color=color,
                bbox=dict(boxstyle='round,pad=0.12', fc='white', ec='none', alpha=0.90), zorder=6)


# ============================================================
# 图 5：检测-跟踪四态协同状态机与分级重捕流程图
# ============================================================
def draw_fig05():
    fig, ax = plt.subplots(figsize=(12.4, 6.2))
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 6.2)
    ax.axis('off')

    # Top bar: Initial Target Feature Anchor & AMFT Evaluator
    box(ax, 0.25, 5.18, 3.90, 0.80, '首帧锁定：提取初始目标外观特征（保持不变）',
        '内缩框饱和度加权 HSV 直方图 + 归一化灰度纹理 ZNCC', fc='#EFF6FF', ec=C['blue'], lw=1.4, title_size=8.3, sub_size=7.3)
    box(ax, 4.45, 5.18, 7.70, 0.80, 'AMFT 三维可靠度评估与动态门限（逐帧在线监测）',
        r'$R(t)=w_1 S_1(t)+w_2 S_2(t)+w_3 S_3(t)$（置信度+运动连续性+HSV巴氏区分度）；$\tau(t)=\mathrm{clip}(\tau_0-\alpha\sigma(t),\tau_1,\tau_2)$',
        fc=C['teal_bg'], ec=C['teal'], lw=1.4, title_size=8.3, sub_size=7.3)
    arrow(ax, 4.17, 5.58, 4.43, 5.58, C['blue'])

    # Main State Machine Group
    group_box(ax, 0.25, 1.55, 11.90, 3.35, '四态协同状态机与分级重捕流程', fc='#F8FAFC', ec='#64748B', label_color=C['navy'])

    # State 1: TRACK_NORMAL
    box(ax, 0.45, 2.75, 2.65, 1.65, '① 正常跟踪态\nTRACK_NORMAL',
        '• 单目标跟踪器高频独占运行\n• YOLO 检测休眠（零算力占用）\n• 首帧异常立即冻结模板更新\n  防单帧扰动误唤醒',
        fc=C['teal_bg'], ec=C['teal'], lw=2.0, title_size=8.8, sub_size=7.2)

    # State 2: TRACK_OCCLUDED
    box(ax, 3.75, 2.75, 2.95, 1.65, '② 短时遮挡态（≤15 帧）\nTRACK_OCCLUDED',
        '• 每帧唤醒 YOLO 全图推理\n• 按卡尔曼预测筛选局部邻域候选\n• 联合检测置信度与初始外观核验\n• 单帧命中即可快速恢复',
        fc=C['amber_bg'], ec=C['amber'], lw=2.0, title_size=8.6, sub_size=7.2)

    # State 3: TRACK_LOST
    box(ax, 7.35, 2.75, 3.05, 1.65, '③ 目标丢失态（>15 帧）\nTRACK_LOST',
        '• 降低唤醒频度，放开全图检索\n• 放宽面积比容限适配远近大尺度\n• 初始外观核验 + 连续两帧位置\n  一致性确认（抑制空视野误报）',
        fc=C['red_bg'], ec=C['red'], lw=2.0, title_size=8.6, sub_size=7.2)

    # State 4: TRACK_RECOVER (bottom center, widened for generous padding)
    box(ax, 3.75, 1.72, 4.75, 0.72, '④ 重捕恢复态（TRACK_RECOVER，单帧过渡）',
        '重置跟踪框位置与尺度；若由丢失态恢复则清零 KF 速度/协方差与 PID 积分',
        fc=C['purple_bg'], ec=C['purple'], lw=2.0, title_size=8.4, sub_size=7.0)

    # State transitions
    arrow(ax, 3.12, 3.60, 3.73, 3.60, C['amber'], lw=1.6, text='连续多帧异常\n确认失锁', ty=4.05, tsize=7.0)
    arrow(ax, 6.72, 3.60, 7.33, 3.60, C['red'], lw=1.6, text='遮挡超时\n(>15 帧)', ty=4.05, tsize=7.0)
    arrow(ax, 5.22, 2.73, 5.22, 2.46, C['purple'], lw=1.5, text='单帧命中', tx=4.72, ty=2.58, tsize=7.0)
    arrow(ax, 8.85, 2.73, 7.75, 2.46, C['purple'], lw=1.5, text='双帧连续确认命中', tx=8.90, ty=2.55, tsize=7.0)
    # Forced return from RECOVER -> NORMAL
    ax.plot([3.73, 1.78], [2.08, 2.08], color=C['teal'], lw=1.7, zorder=4)
    arrow(ax, 1.78, 2.08, 1.78, 2.73, C['teal'], lw=1.7, text='下一帧强制回归\n(检测重新休眠)', tx=2.68, ty=1.88, tsize=7.0)

    # AMFT arrow down to NORMAL
    arrow(ax, 1.78, 5.16, 1.78, 4.42, C['blue'], ls='--')
    arrow(ax, 5.22, 5.16, 5.22, 4.42, C['teal'], ls='--', text='联合置信底线与外观判定', tx=6.45, ty=4.97, tsize=7.1)

    # Bottom bar: Optical Zoom Dual-Trigger Calibration
    group_box(ax, 0.25, 0.22, 11.90, 1.12, '旁路事件机制：光学变焦双触发尺度校准', fc='#EFF6FF', ec=C['blue'], label_color=C['blue'])
    box(ax, 0.45, 0.36, 3.45, 0.64, '变焦维持阶段：固定周期步进校准', '将大范围尺度变化拆解为多次小幅更新', fc='#FFFFFF', ec=C['blue'], title_size=8.0, sub_size=7.1)
    box(ax, 4.30, 0.36, 3.65, 0.64, '变焦停止时刻：终态收敛校准 + 离焦重试', '配置多帧离焦容错窗口防止对焦未稳漏检', fc='#FFFFFF', ec=C['blue'], title_size=8.0, sub_size=7.1)
    box(ax, 8.35, 0.36, 3.60, 0.64, '单次唤醒检测 + 多维择优匹配', '综合置信度/KF距离/长宽比/外观重置尺度', fc=C['blue_bg'], ec=C['blue'], lw=1.5, title_size=8.0, sub_size=7.1)
    arrow(ax, 3.92, 0.68, 4.28, 0.68, C['blue'])
    arrow(ax, 7.97, 0.68, 8.33, 0.68, C['blue'])
    # Arrow from zoom bar up into RECOVER/NORMAL
    ax.plot([10.95, 11.65, 11.65, 8.52], [1.02, 1.02, 2.08, 2.08], color=C['blue'], lw=1.3, ls='--', zorder=4)
    arrow(ax, 8.80, 2.08, 8.52, 2.08, C['blue'], lw=1.3, ls='--')
    ax.text(11.30, 1.56, '同步重置\n尺度与滤波', ha='center', va='center', fontsize=6.9, color=C['blue'],
            bbox=dict(boxstyle='round,pad=0.10', fc='white', ec='none'))

    save_fig(fig, 'fig05_amft_state_machine')


# ============================================================
# 图 6：卡尔曼前馈与防抖限幅 PID 云台视觉伺服控制框图
# ============================================================
def draw_fig06():
    fig, ax = plt.subplots(figsize=(12.4, 5.4))
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 5.4)
    ax.axis('off')

    # Input observation (left)
    box(ax, 0.20, 2.55, 1.75, 1.10, '视觉感知输出', '当前目标观测中心\n$(p_x, p_y)$ 与跟踪状态', fc=C['blue_bg'], ec=C['blue'], lw=1.5, title_size=8.4, sub_size=7.3)

    # 4D Constant-Velocity KF Observer
    box(ax, 2.30, 2.40, 2.30, 1.40, '4D 常速度卡尔曼观测器',
        r'状态 $\mathbf{x}=[p_x,p_y,v_x,v_y]^T$' + '\n遮挡态速度阻尼衰减\n丢失态速度置零防发散',
        fc=C['teal_bg'], ec=C['teal'], lw=1.8, title_size=8.5, sub_size=7.2)
    arrow(ax, 1.97, 3.10, 2.28, 3.10, C['blue'])

    # Top Feedforward Branch
    box(ax, 5.30, 4.18, 2.55, 0.82, '速度前馈补偿通道', r'前馈输出：$u_{\mathrm{ff}} = K_f \cdot \hat{v}$' + '\n补偿采集/推理/通信/电机滞后',
        fc=C['amber_bg'], ec=C['amber'], lw=1.5, title_size=8.3, sub_size=7.2)
    ax.plot([3.45, 3.45, 5.28], [3.82, 4.59, 4.59], color=C['amber'], lw=1.35, zorder=4)
    arrow(ax, 5.00, 4.59, 5.28, 4.59, C['amber'])
    ax.text(4.35, 4.76, r'估计速度 $\hat{v}_x, \hat{v}_y$', ha='center', va='center', fontsize=7.4, color=C['amber'])

    # Middle Feedback Branch: N-step lookahead + image center diff
    box(ax, 4.95, 2.65, 1.85, 0.90, '超前 N 帧位置预测', r'$\hat{p}+N\cdot\hat{v} - (W/2, H/2)$' + '\n滞后补偿脱靶量 $e$',
        fc='#EFF6FF', ec=C['blue'], lw=1.5, title_size=8.2, sub_size=7.1)
    arrow(ax, 4.62, 3.10, 4.93, 3.10, C['teal'])

    # Deadzone + P + Anti-windup I (middle-right, extra top space for group label)
    group_box(ax, 7.05, 1.65, 2.75, 2.48, '防抖死区与限幅 PID 控制器', fc='#F8FAFC', ec=C['purple'], label_color=C['purple'])
    box(ax, 7.20, 2.82, 1.25, 0.80, '单轴对称\n防抖死区', '入死区清零\n该轴积分项', fc=C['purple_bg'], ec=C['purple'], title_size=7.8, sub_size=6.9)
    box(ax, 8.62, 2.82, 1.05, 0.80, '比例 P +\n限幅积分 I', r'$K_p e^\prime + I$' + '\n双向抗饱和', fc='#FFFFFF', ec=C['purple'], title_size=7.7, sub_size=6.9)
    box(ax, 7.20, 1.80, 2.47, 0.72, '原始误差微分项 D（不经死区截断）', '消除死区边界微分尖峰，首帧跳过', fc='#FFFFFF', ec=C['purple'], title_size=7.7, sub_size=6.9)
    arrow(ax, 6.82, 3.22, 7.18, 3.22, C['blue'])
    arrow(ax, 8.47, 3.22, 8.60, 3.22, C['purple'])
    ax.plot([6.92, 6.92, 7.18], [3.22, 2.16, 2.16], color=C['blue'], lw=1.25, zorder=4)
    arrow(ax, 6.98, 2.16, 7.18, 2.16, C['blue'], lw=1.25)

    # Summation node
    s_circ = patches.Circle((10.22, 3.22), 0.22, facecolor='#FEF3C7', edgecolor=C['navy'], lw=1.7, zorder=5)
    ax.add_patch(s_circ)
    ax.text(10.22, 3.22, '+', ha='center', va='center', fontsize=14, fontweight='bold', color=C['navy'], zorder=6)

    # Connect FF, P+I, D into Summation node
    ax.plot([7.87, 10.22], [4.59, 4.59], color=C['amber'], lw=1.35, zorder=4)
    arrow(ax, 10.22, 4.59, 10.22, 3.46, C['amber'])
    arrow(ax, 9.69, 3.22, 9.98, 3.22, C['purple'])
    ax.plot([9.69, 10.22], [2.16, 2.16], color=C['purple'], lw=1.35, zorder=4)
    arrow(ax, 10.22, 2.16, 10.22, 2.98, C['purple'])

    # Output saturation + Pelco-D + PTZ plant
    box(ax, 10.65, 2.55, 1.58, 1.35, '限幅与串口驱动', r'$u=\mathrm{clip}(\cdot,\pm u_m)$' + '\nPelco-D 指令\n软限位/停机冗余',
        fc=C['blue_bg'], ec=C['navy'], lw=1.6, title_size=8.1, sub_size=7.0)
    arrow(ax, 10.46, 3.22, 10.63, 3.22, C['navy'])

    # Bottom Plant + Feedback loop
    box(ax, 8.95, 0.35, 3.28, 0.85, '双轴云台执行机构与光学变焦相机', '方位/俯仰视轴闭环运动，采集下一帧图像',
        fc='#ECFDF5', ec=C['teal'], lw=1.6, title_size=8.3, sub_size=7.2)
    arrow(ax, 11.44, 2.53, 11.44, 1.22, C['navy'], text='RS485', tx=11.82, ty=1.88)

    # Feedback arrow from Plant back to Visual Perception
    ax.plot([8.93, 1.07], [0.77, 0.77], color=C['teal'], lw=1.45, zorder=3)
    arrow(ax, 1.07, 0.77, 1.07, 2.53, C['teal'], lw=1.45, text='闭环图像反馈', tx=1.65, ty=1.62)

    # Recovery Reset Mechanism (bottom-middle, widened & clean 2-line wrap)
    box(ax, 2.00, 1.05, 4.82, 0.92, '丢失态重捕平滑恢复机制（联动四态状态机）',
        'TRACK_LOST 跨视野重捕瞬间：清零 KF 速度/协方差与 PID 积分/微分历史，\n消除大位置跳变引起的前馈与积分冲击，平稳拉回画面中心',
        fc=C['red_bg'], ec=C['red'], ls='--', lw=1.35, title_size=8.0, sub_size=6.7)
    arrow(ax, 3.45, 1.99, 3.45, 2.38, C['red'], ls='--', text='重置速度/协方差', tx=4.22, ty=2.18, tsize=6.8)
    ax.plot([6.84, 8.40], [1.38, 1.38], color=C['red'], lw=1.2, ls='--', zorder=4)
    arrow(ax, 8.40, 1.38, 8.40, 1.63, C['red'], ls='--', text='清空积分/微分', tx=7.65, ty=1.48, tsize=6.8)

    save_fig(fig, 'fig06_ptz_servo_control')


# ============================================================
# 图 7：嵌入式反无人机云台跟踪系统架构与三核 NPU 调度图
# ============================================================
def draw_fig07():
    fig, ax = plt.subplots(figsize=(12.4, 5.7))
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 5.7)
    ax.axis('off')

    # Column 1: External Hardware Peripherals
    group_box(ax, 0.15, 0.35, 2.55, 5.10, '一、光电前端与执行机构', fc='#F8FAFC', ec=C['slate'], label_color=C['navy'])
    box(ax, 0.32, 3.40, 2.20, 1.45, '光学变焦相机机芯', '• 高清视频流采集\n• 接口板 RJ45 传输\n• 镜头变倍/聚焦控制\n  (DC12V 供电)', fc=C['blue_bg'], ec=C['blue'], lw=1.5, title_size=8.5, sub_size=7.3)
    box(ax, 0.32, 0.70, 2.20, 1.55, '双轴光电云台', '• 方位 / 俯仰双轴伺服\n• USB 转 RS485 总线\n• Pelco-D 协议指令与\n  角度状态回传 (DC24V)', fc=C['amber_bg'], ec=C['amber'], lw=1.5, title_size=8.5, sub_size=7.3)

    # Column 2: RK3588 CPU Multithreaded Software (C++17)
    group_box(ax, 3.05, 0.35, 4.95, 5.10, '二、RK3588 嵌入式多线程软件框架（C++17 三流解耦）', fc='#F8FAFC', ec=C['blue'], label_color=C['blue'])
    box(ax, 3.25, 3.92, 4.55, 1.00, '线程 1：视频流硬件解码线程',
        '网口取流 → 硬件解码 (MPP/FFmpeg) → 单帧最新覆写式队列\n（高负载自动丢弃过期帧，避免帧积压放大控制滞后）',
        fc=C['blue_bg'], ec=C['blue'], lw=1.5, title_size=8.5, sub_size=7.3)
    box(ax, 3.25, 2.22, 4.55, 1.32, '线程 2：视觉感知与协同跟踪工作线程',
        '• 调度 Rep-LightTrack 常驻高频跟踪与 BiSGP-YOLO11 按需检测\n• 运行 AMFT 三维可靠度评估、四态状态机与初始外观核验\n• 响应变焦事件触发双触发尺度校准，输出目标中心与状态',
        fc=C['teal_bg'], ec=C['teal'], lw=1.8, title_size=8.5, sub_size=7.3)
    box(ax, 3.25, 0.65, 4.55, 1.15, '线程 3：云台视觉伺服与通信控制线程',
        '• 四维常速度卡尔曼滤波观测器 + 超前位置预测与速度前馈\n• 单轴防抖死区 + 双向限幅 PID + 丢失重捕平滑重置\n• 生成 Pelco-D 串口控制指令与软限位安全保护',
        fc=C['purple_bg'], ec=C['purple'], lw=1.5, title_size=8.5, sub_size=7.3)

    arrow(ax, 5.52, 3.90, 5.52, 3.56, C['blue'], text='单帧最新队列', tx=6.32, ty=3.73)
    arrow(ax, 5.52, 2.20, 5.52, 1.82, C['teal'], text='位置/速度/状态', tx=6.36, ty=2.01)

    # Connect Peripherals <-> CPU Threads
    arrow(ax, 2.54, 4.35, 3.23, 4.35, C['blue'], text='RJ45\n视频流', ty=4.68, tsize=7.0)
    arrow(ax, 3.23, 2.95, 2.54, 3.70, C['teal'], ls='--', text='变焦指令', tx=2.82, ty=3.55, tsize=6.8)
    arrow(ax, 3.23, 1.25, 2.54, 1.25, C['amber'], text='Pelco-D', ty=1.48, tsize=7.0)
    arrow(ax, 2.54, 0.92, 3.23, 0.92, C['slate'], ls='--', text='角度回传', ty=0.72, tsize=6.8)

    # Column 3: RK3588 3-Core NPU Async Isolation Scheduling
    group_box(ax, 8.35, 0.35, 3.90, 5.10, '三、RK3588 三核 NPU 异步调度（6.0 TOPS）', fc='#F8FAFC', ec=C['teal'], label_color=C['teal'])

    box(ax, 8.55, 3.65, 3.50, 1.28, 'NPU Core 0：单目标跟踪常驻独占',
        '模型：Rep-LightTrack (INT8 RKNN)\n输入：127×127 / 255×255 静态双张量\n特性：物理隔离独占，逐帧高频零抖动运行',
        fc=C['teal_bg'], ec=C['teal'], lw=1.9, title_size=8.4, sub_size=7.2)

    box(ax, 8.55, 1.95, 3.50, 1.38, 'NPU Core 1 & Core 2：检测按需异步唤醒',
        '模型：BiSGP-YOLO11 (INT8 RKNN)\n输入：1×3×640×640 → 1×5×8400 静态输出\n特性：正常跟踪态休眠零负载；\n仅在遮挡/丢失重捕或变焦校准时异步触发',
        fc=C['amber_bg'], ec=C['amber'], lw=1.9, title_size=8.3, sub_size=7.1)

    box(ax, 8.55, 0.58, 3.50, 1.05, '定点量化与混合精度保障（librknnrt）',
        '• 静态 ONNX (opset 17) → RKNN INT8 转换\n• 空域真实校准集抑制微弱目标量化退化\n• 回归敏感输出层支持局部混合精度保护',
        fc='#EFF6FF', ec=C['navy'], lw=1.3, title_size=8.1, sub_size=7.1)

    # Connect Thread 2 <-> NPU Cores
    arrow(ax, 7.82, 3.20, 8.53, 4.18, C['teal'], lw=1.6, text='逐帧独占', tx=8.15, ty=3.95, tsize=7.0)
    arrow(ax, 8.53, 3.92, 7.82, 3.00, C['teal'], lw=1.2, ls='--')
    arrow(ax, 7.82, 2.65, 8.53, 2.65, C['amber'], lw=1.6, ls='--', text='事件唤醒', tx=8.18, ty=2.86, tsize=7.0)
    arrow(ax, 8.53, 2.38, 7.82, 2.38, C['amber'], lw=1.2, ls='--')

    save_fig(fig, 'fig07_rk3588_system_arch')


if __name__ == '__main__':
    draw_fig05()
    draw_fig06()
    draw_fig07()
