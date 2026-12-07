# 第 4 章写作素材（一）：AMFT 协同状态机与防误劫持分级重捕数学建模

> **归属目录**：[课题/04_协同重捕与云台伺服控制/](file:///d:/PyProjects/RGB_PTZ_Integrated/课题/04_协同重捕与云台伺服控制)  
> **对应论文章节**：第 4 章 4.1 节、4.2 节、4.3.1–4.3.2 节、4.5.1–4.5.2 节  
> **代码事实源**：[amftevaluator.h/.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/amftevaluator.cpp)、[objecttracker.h/.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/objecttracker.cpp)、[tools/test_amft.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/tools/test_amft.cpp)、[tools/bench_exp.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/tools/bench_exp.cpp)

---

## 4.1 跟踪为主、按需唤醒检测的协同调度架构

### 4.1.1 前后端接力调度范式

在资源受限的边缘计算平台（RK3588）上，若每帧均执行全图目标检测（$640\times 640$），不仅显著挤占 NPU 总线带宽与功耗预算，且缺乏实例级身份关联能力，难以在多干扰物背景下维持同一目标的连续视轴锁定；而若仅依赖局部单目标跟踪器，一旦无人机遭遇建筑物/树冠遮挡或快速机动飞出局部搜索窗口，跟踪器将丧失视觉先验而永久漂移。

为此，本文参考“跟踪为主、按需触发检测（tracking-led, detection-on-demand）”协同调度思想 `[Ref-AMFT]`，采用“**局部单目标跟踪为主、全局目标检测按需单次唤醒**”的前后端接力协同范式：
1. **常态跟踪阶段**：单目标跟踪器以高频帧率独占运行，全图目标检测模块保持 0 FPS 休眠，零算力占用；
2. **可靠度在线监控**：每帧跟踪输出经自适应多特征融合（AMFT）可靠度评估器与不可变初始外观锚点双重核验；
3. **失锁事件驱动重捕**：仅当连续异常确认失锁时，按需唤醒全局目标检测器执行候选定位，并经多级防误劫持门控与双帧空间一致性确认后重置跟踪位置与尺度；
4. **强制回归准则**：重捕命中后仅持续 1 帧恢复态，下一帧强制切回正常局部跟踪态，检测模块立即恢复休眠。

### 4.1.2 四态协同状态机设计

协同控制器定义四类离散运行状态：$S \in \{\texttt{TRACK\_NORMAL},\, \texttt{TRACK\_OCCLUDED},\, \texttt{TRACK\_REACQUIRED},\, \texttt{TRACK\_LOST}\}$。状态转移关系如下图所示：

```mermaid
stateDiagram-v2
    [*] --> TRACK_NORMAL : 初始化目标框与不可变外观锚点
    TRACK_NORMAL --> TRACK_NORMAL : 帧可靠 (R_t >= tau_t 且通过置信与锚点底线)<br/>检测 0 FPS 休眠，更新 KF 与模板
    TRACK_NORMAL --> TRACK_OCCLUDED : 连续 4 帧不可靠 (~133 ms)<br/>冻结模板学习，触发第一级局部重捕
    TRACK_OCCLUDED --> TRACK_REACQUIRED : 第一级局部重捕通过锚点核验
    TRACK_OCCLUDED --> TRACK_LOST : 连续 15 帧重捕未果<br/>KF 速度清零，切换 3 FPS 全图待机检索
    TRACK_LOST --> TRACK_REACQUIRED : 第二级全图重捕通过锚点核验与双帧一致确认<br/>执行 KF 速度清零与伺服软启动
    TRACK_REACQUIRED --> TRACK_NORMAL : 下一帧强制回归局部跟踪 (检测休眠)
```

关键状态转移约束：
* **抗瞬态误触发迟滞**：首帧出现可靠度跌落或外观偏离时，立即冻结相关滤波模板更新并暂停 KF 协方差更新，但不立即触发检测；需**连续 4 帧异常**（30 FPS 下约 133 ms）才确认转入 `TRACK_OCCLUDED`，过滤单帧强光闪变或运动模糊引发的算力误唤醒。
* **两级失锁降频机制**：在 `TRACK_OCCLUDED` 阶段（失锁帧数 $N_{\text{lost}} < 15$）每帧执行局部邻域重捕；连续 15 帧未果则转入 `TRACK_LOST`，将全局检测频度降至每 10 帧执行 1 次（30 FPS 视频流下约 3 FPS），降低长时丢失空视野下的边缘端算力负载。

---

## 4.2 基于 AMFT 的三维跟踪可靠度自适应评估模型

为解决单一响应峰值指标在低对比度云层、突发抖动与背景杂波下易失效的问题，借鉴自适应多特征融合重检测触发机制 `[Ref-AMFT]` 并结合长焦对空遮挡诱发的“信息真空区（Information Void）”退化机理 `[Ref-GroundToAirReview]`，构建融合**响应置信度 $S_{\text{conf}}$、运动连续性 $S_{\text{mot}}$、背景可区分度 $S_{\text{bg}}$** 的三维评估模型，并结合滑动窗口统计特性自适应调整判定门限。

### 4.2.1 三维可靠度特征建模

1. **跟踪置信度维度 $S_{\text{conf}}$**
   * 对于相关滤波跟踪内核，对响应图 $R(u,v)$ 围绕峰值位置 $(u^*, v^*)$ 剔除半径 $r=5$ 像素的圆形主瓣区域，以旁瓣均值 $\mu_{\text{side}}$ 与标准差 $\sigma_{\text{side}}$ 定义峰旁比（Peak-to-Sidelobe Ratio, PSR）：
     $$\text{PSR}_t = \frac{R(u^*, v^*) - \mu_{\text{side}}}{\max(\sigma_{\text{side}},\, 10^{-6})}$$
     将其在有效工作区间 $[5,\, 25]$ 内线性归一化：
     $$S_{\text{conf}}(t) = \operatorname{clip}\!\left(\frac{\text{PSR}_t - 5}{20},\, 0,\, 1\right)$$
   * 对于深度单目标跟踪内核，设网络输出的分类前景置信度峰值为 $p_{\text{cls}}(t) \in [0, 1]$，采用线性等值映射 $\text{PSR}_{\text{eq}}(t) = 5 + 20\,p_{\text{cls}}(t)$ 接入统一评估器，使得 $S_{\text{conf}}(t) = p_{\text{cls}}(t)$，实现传统滤波与深度跟踪两类内核在同一状态机下的接口统一。

2. **运动连续性维度 $S_{\text{mot}}$**
   结合相邻帧空间重合度与速度向量突变率度量轨迹平滑性。记第 $t$ 帧目标框为 $B_t = (x_t, y_t, w_t, h_t)$、中心点为 $\mathbf{c}_t$，瞬时帧间位移 $\mathbf{v}_t = \mathbf{c}_t - \mathbf{c}_{t-1}$，近 3 帧平均位移为 $\bar{\mathbf{v}}_t = \frac{1}{m}\sum_{i=1}^{m}\mathbf{v}_{t-i}$（$m \le 3$）。定义归一化位移突变率 $D_t$：
   $$D_t = \operatorname{clip}\!\left(\frac{\|\mathbf{v}_t - \bar{\mathbf{v}}_t\|_2}{\max\big(\|\bar{\mathbf{v}}_t\|_2,\, 0.25\sqrt{w_t^2 + h_t^2},\, 5.0\big)},\, 0,\, 1\right)$$
   分母中的尺寸项 $0.25\sqrt{w_t^2+h_t^2}$ 与像素常数 $5.0$ 防止目标低速悬停（$\|\bar{\mathbf{v}}_t\|_2 \to 0$）时产生除零放大。将交并比与运动平滑项加权融合：
   $$S_{\text{mot}}(t) = 0.60\,\operatorname{IoU}(B_t, B_{t-1}) + 0.40\,(1 - D_t)$$

3. **目标-背景色彩可区分度维度 $S_{\text{bg}}$**
   以当前目标框 $B_t$ 为中心向外扩展 $2.5$ 倍构建局部上下文区域 $B_t^{\text{ext}}$，并通过二值掩码挖除内部目标区域，得到纯净环形背景区域 $\Omega_{\text{bg}} = B_t^{\text{ext}} \setminus B_t$。在 HSV 颜色空间分别提取目标区与环形背景区的 $16 \times 8$ 维色相-饱和度（H-S）联合直方图并作 $L_1$ 归一化（灰度图像退化为 16-bin 灰度直方图），记为 $H_{\text{fg}}$ 与 $H_{\text{bg}}$。以巴氏距离（Bhattacharyya Distance）度量前景与背景的分布差异：
   $$S_{\text{bg}}(t) = d_{\text{Bhatt}}(H_{\text{fg}}, H_{\text{bg}}) = \sqrt{1 - \sum_{i} \sqrt{H_{\text{fg}}(i)\, H_{\text{bg}}(i)}} \in [0, 1]$$
   当目标飞入同色低对比度云层或被背景遮挡物覆盖时，$H_{\text{fg}}$ 与 $H_{\text{bg}}$ 趋近重合，$S_{\text{bg}}(t)$ 显著下降，提前预警漂移风险。

### 4.2.2 滑动窗口动态门限与三重可靠度联合判据

将三维特征加权融合得到综合可靠度得分 $R_t$：
$$R_t = w_{\text{conf}}\,S_{\text{conf}}(t) + w_{\text{mot}}\,S_{\text{mot}}(t) + w_{\text{bg}}\,S_{\text{bg}}(t)$$
其中默认权重取 $w_{\text{conf}} = 0.45$、$w_{\text{mot}} = 0.35$、$w_{\text{bg}} = 0.20$。

为适应不同飞行工况下的自然波动，维护长度为 $K = 10$ 的综合得分滑动窗口 $\mathcal{W}_t = \{R_{t-K+1}, \dots, R_t\}$，当窗口样本数 $\ge 3$ 时计算窗口标准差 $\sigma_t$，并据此在线调整动态判定门限 $\tau_t$：
$$\tau_t = \operatorname{clip}(\tau_0 - \alpha\,\sigma_t,\, \tau_{\min},\, \tau_{\max})$$
式中基准门限 $\tau_0 = 0.65$，灵敏度调节系数 $\alpha = 0.5$，门限上下界 $[\tau_{\min}, \tau_{\max}] = [0.35, 0.75]$。

进一步结合内核置信底线与初始外观锚点一致性（见 4.3.1 节），定义单帧综合可靠判据：
$$\text{Reliable}(t) = \big(R_t \ge \tau_t\big) \land \big(c_{\text{ker}}(t) \ge c_{\min}\big) \land \neg\text{AnchorMismatch}(t)$$
其中深度跟踪内核底线 $c_{\min} = 0.70$（相关滤波内核 $\text{PSR}_{\min} = 7.0$）；当候选区与初始锚点满足 $S_{\text{hist}} < 0.32$ 或 $(S_{\text{hist}} < 0.45 \land \text{ZNCC} < 0.10)$ 时，判定触发外观漂移告警 $\text{AnchorMismatch}(t) = \text{true}$。

---

## 4.3 不可变外观锚点与防误劫持分级重捕机制

在长焦对空反无人机任务中，重捕阶段面临两类典型失效模式：① 目标失锁后，全图检测器可能对屋檐反光、飞鸟或高对比度背景结构输出高置信度框，引发**有效帧劫持（Hijack）**并永久污染跟踪模板（相关抗干扰与候选校验思想参见 `[Ref-KeepTrack]`、`[Ref-MDTC]`）；② 目标飞出视野的纯背景帧（Absent Frames）中出现瞬态单帧误检，导致系统**空视野误锁（Absent FP）**。为此，设计“不可变首帧外观锚点 + 两级几何门控 + 高置信软核校验 + 双帧空间一致性确认”的分级重捕机制。

### 4.3.1 不可变初始目标外观锚点（TargetAnchor）

在目标初始锁定帧 $t=0$ 处提取并永久固化外观锚点 $\mathcal{A}_0$，全跟踪周期内禁止被重捕过程覆写，杜绝模板漂移导致的身份替换：
1. **内缩色彩-亮度直方图特征**：将目标框四边各内缩 $10\%$（最小保留 $4\times 4$ 像素）以抑制边框背景渗入，在 HSV 空间分别提取 $16\times 8$ 维 H-S 直方图 $H_{HS}^{(0)}$ 与 16 维 V 亮度直方图 $H_{V}^{(0)}$，同时记录初始平均饱和度 $\bar{S}_0$。
2. **饱和度自适应直方图相似度**：对任一候选框 $B_c$，基于巴氏距离定义相似度 $\phi(H_1, H_2) = \operatorname{clip}(1 - d_{\text{Bhatt}}^2(H_1, H_2),\, 0,\, 1)$，构造自适应加权直方图相似度：
   $$w_s = \operatorname{clip}\!\left(\frac{\bar{S}_0 - 15}{45},\, 0.25,\, 0.65\right), \quad S_{\text{hist}}(B_c) = w_s\,\phi\!\big(H_{HS}^{(0)}, H_{HS}^{(c)}\big) + (1 - w_s)\,\phi\!\big(H_{V}^{(0)}, H_{V}^{(c)}\big)$$
   当无人机机身为黑/白/灰低饱和度涂装时，$w_s$ 自动回落至 $0.25$，提高亮度分布权重，避免低饱和度下的色相噪声误拒真目标。
3. **归一化灰度结构纹理特征（ZNCC）**：将候选区域与初始目标区域统一缩放至 $24\times 24$ 灰度块，经去均值与 $L_2$ 单位化得到向量 $\hat{\mathbf{p}}_0, \hat{\mathbf{p}}_c \in \mathbb{R}^{576}$，计算零均值归一化互相关：
   $$\text{ZNCC}(B_c) = \operatorname{clip}\!\big(\langle \hat{\mathbf{p}}_0,\, \hat{\mathbf{p}}_c \rangle,\, -1,\, 1\big)$$

### 4.3.2 两级重捕门控、高置信软核校验与双帧空间确认

针对短时遮挡（`TRACK_OCCLUDED`，$N_{\text{lost}} < 15$）与彻底丢失（`TRACK_LOST`，$N_{\text{lost}} \ge 15$）两种态势，采用差异化几何约束与评分策略：

| 约束维度 | 第一级：局部时空重捕 (`TRACK_OCCLUDED`) | 第二级：全图冷启动重捕 (`TRACK_LOST`) |
| :--- | :--- | :--- |
| **唤醒频度** | 每帧唤醒 | 每 10 帧唤醒 1 次（3 FPS 低功耗待机） |
| **搜索半径 $R_{\max}$** | $\min\!\big(0.40\,D_{\text{frame}},\, \max(3 W_t,\, 1.5 v_{\text{KF}} N_{\text{lost}} + 80)\big)$ | 全图无截断（$D_{\text{frame}} = \sqrt{W_{\text{img}}^2 + H_{\text{img}}^2}$） |
| **检测置信门限** | $c_{\text{det}} \ge 0.25$ | $c_{\text{det}} \ge 0.35$ |
| **长宽比偏差容限** | $\frac{|r_{\text{det}} - r_t|}{\max(r_t, 0.1)} \le 2.0$ | $\frac{|r_{\text{det}} - r_t|}{\max(r_t, 0.1)} \le 2.0$ |
| **面积比容限 (`Area03`)** | $r_{\text{area}} = A_{\text{det}} / A_t \in [0.08,\, 8.0]$ | $r_{\text{area}} \in [0.03,\, 16.0]$（覆盖远近大尺度缩放） |
| **直方图底线** | $S_{\text{hist}} \ge 0.40$ | $S_{\text{hist}} \ge 0.45$ |
| **综合录用门限** | $J_{\text{cand}} \ge 0.30$ | $J_{\text{cand}} \ge 0.40$ |
| **时序确认策略** | 单帧通过即恢复 | 必须通过**双帧空间一致性确认 (`Lag1`)** |

1. **高置信软核外观核验（`SoftLT`）**
   对于通过几何粗筛的候选框 $B_c$，调用跟踪内核的只读初始模板探测接口（`peekBox` / `detectOnlyBackup`）得到不破坏当前状态的内核锚点匹配得分 $S_{\text{ker}}(B_c)$（要求响应峰值中心相对候选框中心偏移不超过 $0.75\max(w_c, h_c) + 12$ px）。
   * **常规严格门控**：深度内核要求 $S_{\text{ker}} \ge 0.68$（局部级 $0.60$），且排除 $(S_{\text{hist}} < 0.62 \land \text{ZNCC} < 0.20)$；
   * **高置信强直方图软门控**：当目标因高速机动发生大角度姿态翻转导致模板相关度下降，但同时满足 $c_{\text{det}} \ge 0.65 \land S_{\text{hist}} \ge 0.50$ 时，允许内核模板门限软化至底线保护（仅拦截 $S_{\text{ker}} < 0.25 \land S_{\text{hist}} < 0.65$ 的极端误检）。
   * 锚点融合匹配得分定义为：
     $$S_{\text{anchor}}(B_c) = 0.45\,S_{\text{hist}}(B_c) + 0.35\,S_{\text{ker}}(B_c) + 0.20\,\operatorname{clip}\!\big(\text{ZNCC}(B_c),\, 0,\, 1\big)$$

2. **分级候选综合评分**
   * 第一级局部重捕（融合距离二次衰减与尺度对称惩罚）：
     $$J_{\text{local}}(B_c) = 0.50\,S_{\text{anchor}}(B_c) + 0.50\,c_{\text{det}}\!\left(1 - \frac{d^2}{R_{\max}^2}\right)\min\!\left(r_{\text{area}},\, \frac{1}{r_{\text{area}}}\right)$$
   * 第二级全图重捕（无位置先验，强化外观锚点与长宽比权重）：
     $$J_{\text{global}}(B_c) = 0.55\,S_{\text{anchor}}(B_c) + 0.30\,c_{\text{det}} + 0.15\,\max(0,\, 1 - 0.5\,\Delta r_{\text{aspect}})$$

3. **双帧空间一致性确认（`Lag1`）与无覆写恢复**
   在 `TRACK_LOST` 全图检索下，首帧出现合格候选 $B_{c}^{(1)}$ 后进入待确认态；紧邻下一次有效检测命中候选 $B_{c}^{(2)}$ 时，校验两帧中心欧氏距离 $\Delta d = \|\mathbf{c}^{(2)} - \mathbf{c}^{(1)}\|_2$ 是否满足空间连续上界：
   $$\Delta d \le 2.5\,\max\!\big(w^{(2)}, h^{(2)}, w^{(1)}, h^{(1)}\big) + 150.0$$
   满足后方确认重捕成功，执行**无覆写状态恢复**（对深度跟踪器仅重置中心坐标与尺度、保持初始模板特征不变；对相关滤波内核按 $0.85$ 权重融合初始备份模板），从根源避免背景污染。

---

## 4.5 离线消融与闭环仿真验证（已就绪实验数据）

### 4.5.1 零先验冷启动重捕策略消融实验

在 `DUT Anti-UAV` `[Ref-DUT-AntiUAV]` 7 组典型长焦跟踪序列（采样 925 帧含目标有效帧 + 64 帧目标出视野缺失帧，零位置先验、仅持第 0 帧不可变外观锚点，评测程序 [tools/bench_exp.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/tools/bench_exp.cpp)）上，对重捕门控策略执行逐项消融对比：

| 检测模型与重捕策略组合 | 重捕 AUC (%) | 重捕 DP@20 (%) | 漏检率 Miss (%) | 有效帧劫持 Hijack (%) | 命中平均误差 CLE (px) | 缺失帧误报 Absent FP (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `YOLOv8n (COCO)` + `Area03_SoftLT` | 35.29 | 38.59 | 57.95 | 7.89 | 78.6 | 0.0 (0/64) |
| `YOLO11n_Merged` + `RawBase` | 53.35 | 64.22 | 34.59 | 0.65 | 7.7 | 17.2 (11/64) |
| `YOLO11n_Merged` + `RawArea03` | 69.56 | 85.19 | 12.54 | 0.54 | 6.9 | 17.2 (11/64) |
| `YOLO11n_Merged` + `Area03_SoftLT` | 68.38 | 83.24 | 14.49 | **0.00** | 4.6 | 15.6 (10/64) |
| `YOLO11n_Merged` + `Area03_SoftLT_Lag1` | 67.44 | 81.95 | 16.00 | **0.00** | **4.4** | **4.7 (3/64)** |
| `YOLO11s_Merged` + `RawBase` | 56.96 | 69.95 | 29.19 | 0.11 | 4.8 | 7.8 (5/64) |
| `YOLO11s_Merged` + `RawArea03` | **72.92** | **90.81** | **7.89** | 0.11 | 4.8 | 7.8 (5/64) |
| `YOLO11s_Merged` + `Area03_SoftLT` | 69.75 | 85.41 | 13.30 | 0.11 | 4.9 | 7.8 (5/64) |
| `YOLO11s_Merged` + `Area03_SoftLT_Lag1` | 69.15 | 84.43 | 14.27 | **0.11** | 4.9 | **4.7 (3/64)** |

实验结论分析：
1. **尺度容限放宽（`RawBase` → `RawArea03`）**：将面积比由 `[0.15, 6.0]` 放宽至 `[0.03, 16.0]` 后，`YOLO11s_Merged` 的冷重捕 AUC 由 `56.96%` 提升至 `72.92%`（+15.96%），DP@20 由 `69.95%` 提升至 `90.81%`（+20.86%），漏检率由 `29.19%` 降至 `7.89%`，验证了宽尺度容限对长焦远近缩放重捕的必要性。
2. **锚点软核校验（`SoftLT`）**：在保持 `83%–85%` 高 DP@20 的同时，将 `YOLO11n_Merged` 有效帧劫持降至 `0.00%`、`YOLO11s_Merged` 压稳在 `0.11%`（925 帧仅 1 次误锁），命中中心误差收敛至 `4.4–4.9 px`；相对通用 COCO 模型（劫持 `7.89%`、CLE `78.6 px`），误锁与定位精度均实现量级改善。
3. **双帧空间确认（`Lag1`）**：在牺牲极小有效帧召回（DP@20 变化 $\le 1.3\%$）的代价下，将 `YOLO11n_Merged` 缺失帧误报由 `15.6%`（10/64）压降至 `4.7%`（3/64），`YOLO11s_Merged` 由 `7.8%`（5/64）同步压降至 `4.7%`（3/64），有效抑制空视野瞬态虚警触发的误锁。

### 4.5.2 AMFT 协同状态机五维闭环验证

基于 `DUT Anti-UAV` `video01` 长焦真实航迹及抗异物劫持场景（[tools/test_amft.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/tools/test_amft.cpp)），完成 5 项闭环功能与性能验证（5/5 PASS）：
1. **稳态零频休眠验证**：连续 60 帧正常巡航期间全局检测误唤醒次数为 **0 次**（检测模块保持 0 FPS 休眠），最大中心定位误差 $< 8.0\text{ px}$；
2. **瞬态强干扰抑制验证**：在单帧注入强反光过曝扰动时，依靠 $S_{\text{mot}}$ 运动连续性平滑与连续 4 帧迟滞判定，状态机保持 `TRACK_NORMAL`，未引发算力误触发；
3. **突发遮挡单次拉回与强制回归验证**：人为注入连续 4 帧全黑完全遮挡后准确转入 `TRACK_OCCLUDED`；目标重现首帧单次唤醒检测精准重锁转入 `TRACK_REACQUIRED`，且紧邻下一帧强制回归 `TRACK_NORMAL`；
4. **全长调用率与定位精度统计**：100 帧含遮挡全长运行中，全局检测调用率 $\le 5.0\%$（稳态区 0.00%），平均中心误差 $\le 8.0\text{ px}$（实测 2.22 px 级）；
5. **抗相似异物劫持与原目标回归验证**：目标消失期间持续注入高置信度（0.90–0.92）同尺寸异物，DSST 与 LightTrack 双内核均按序完成 `OCCLUDED → LOST` 状态演进且全程拒绝异物劫持；当原目标以较低置信度（0.78）在远端重现时，双内核均通过不可变锚点核验精准回归原目标（最终误差 $< 15\text{ px}$）。

> **【待补充图表与扩展实验占位】**
> * 图 4-1：检测-跟踪协同四态状态机转移框图（基于上文 Mermaid 绘制矢量图）；
> * 图 4-2：AMFT 三维可靠度得分（$S_{\text{conf}}, S_{\text{mot}}, S_{\text{bg}}$）、综合得分 $R_t$ 与动态门限 $\tau_t$ 随突发遮挡演变的时序曲线图；
> * 表 4-x：待第 2 章改进 YOLO11 与第 3 章改进 SOT 模型定型后，在全量 20 序列上补充“纯局部跟踪 vs 接入 AMFT 协同重捕”的完整 9 维 OPE 对照表（AUC / DP@20 / CLE / Lost Rate / 全局检测调用率）。

---

## 本节引用文献速查表（正文标注对照）

| 标注代号 | 论文题目 | 出处 / 年份 / DOI | 对应正文内容 | 本地归档路径 |
| :--- | :--- | :--- | :--- | :--- |
| `[Ref-AMFT]` | *Adaptive Multi-Feature Fusion-Based UAV Detection and Tracking Collaboration Framework Trigger Mechanism* | IEEE IMCEC 2025/2026 (`10.1109/IMCEC66174.2025.11331589`) | 4.1 协同唤醒范式、4.2 三维可靠度评估与动态门限 | [AMFT_IMCEC2025.pdf](file:///d:/PyProjects/RGB_PTZ_Integrated/reference/papers/05_光电云台机电伺服与协同闭环_PTZ_Servo_AMFT/AMFT_IMCEC2025.pdf) |
| `[Ref-GroundToAirReview]` | *Recent Research Progress on Ground-to-Air Vision-Based Anti-UAV Detection and Tracking Methodologies: A Review* | MDPI *Drones*, 2025, 9(1), 58 (`10.3390/drones9010058`) | 4.2 遮挡“信息真空区”退化机理 | [GroundToAir_Review_Drones2025.pdf](file:///d:/PyProjects/RGB_PTZ_Integrated/reference/papers/01_综述与数据基准_Surveys_Benchmarks/GroundToAir_Review_Drones2025.pdf) |
| `[Ref-MDTC]` | *Anti-UAV Target Tracking with Motion Association Integration* | MDPI *Electronics*, 2026, 15(4), 839 (`10.3390/electronics15040839`) | 4.3 遮挡后运动关联与阈值重锁校验思路 | 详见 [04_课题核心参考文献与技术规划参考.md](file:///d:/PyProjects/RGB_PTZ_Integrated/课题/01_文献综述与数据集/04_课题核心参考文献与技术规划参考.md) |
| `[Ref-KeepTrack]` | *Learning Target Candidate Association to Keep Track of What Not to Track (KeepTrack)* | ICCV 2021 (`arXiv:2103.16556`) | 4.3 候选干扰物解耦与抗劫持校验思路 | [KeepTrack_ICCV2021.pdf](file:///d:/PyProjects/RGB_PTZ_Integrated/reference/papers/03_轻量结构与重参数化SOT_Lightweight_Rep/KeepTrack_ICCV2021.pdf) |
| `[Ref-DUT-AntiUAV]` | *Vision-Based Anti-UAV Detection and Tracking* | IEEE *T-ITS*, 2022 (`10.1109/TITS.2022.3181559`) | 4.5.1–4.5.2 冷重捕与 `video01` 测试基准 | [DUT_AntiUAV_TITS2022.pdf](file:///d:/PyProjects/RGB_PTZ_Integrated/reference/papers/01_综述与数据基准_Surveys_Benchmarks/DUT_AntiUAV_TITS2022.pdf) |
