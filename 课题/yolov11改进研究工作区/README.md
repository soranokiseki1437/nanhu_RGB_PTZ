# YOLOv11 可见光反无人机改进研究工作区

本目录用于系统沉淀基于 `YOLO11` 的可见光长焦反无人机目标检测网络架构分析、2024–2026 学术查重边界、候选改进方案设计与 300 轮全量消融实验资产。

---

## 一、 工作区文档目录

1. **[01_YOLO11原生架构剖析与数据集瓶颈诊断.md](file:///d:/PyProjects/RGB_PTZ_Integrated/课题/yolov11改进研究工作区/01_YOLO11原生架构剖析与数据集瓶颈诊断.md)**  
   - 解析 Ultralytics `8.4.184` (`yolo11.yaml`) 网络逐层拓扑、`TaskAlignedAssigner` 与 `v8DetectionLoss` 源码机制；
   - 统计 `DUT Anti-UAV Val`（2,620 框）与 `Anti-UAV-Merged`（11,677 Train / 5,182 Val）在 `640×640` 输入空间下的真实尺度分布，定量归因四大物理瓶颈。
2. **[02_2024至2026反无人机与小目标YOLO11文献查重与避坑矩阵.md](file:///d:/PyProjects/RGB_PTZ_Integrated/课题/yolov11改进研究工作区/02_2024至2026反无人机与小目标YOLO11文献查重与避坑矩阵.md)**  
   - 系统核查 2024–2026 反无人机与航拍小目标 YOLO11 国内外期刊及硕士论文高频套路（`ADT-YOLO`、`YOLOv11-drone`、`Ghost-YOLOv11n`、`WTA-YOLO`、`UAV-DETR`、`P2+SPDConv+NWD/WIoU` 等）；
   - 划定学术查重红线、RK3588 NPU 算子直通红线与硕士学位论文章节隔离红线。
3. **[03_改进方案构思与数学建模及消融实验设计.md](file:///d:/PyProjects/RGB_PTZ_Integrated/课题/yolov11改进研究工作区/03_改进方案构思与数学建模及消融实验设计.md)**  
   - 给出三套 100% 静态标准卷积兼容、输出保持 `(1, 5, 8400)` 的改进方案数学建模、实测参数量/GFLOPs 与 6 组阶梯消融实验矩阵及全维度评测标准。

---

## 二、 三套候选改进方案横向决策表

| 评估维度 | **方案 A（主推）：`PBC-YOLO11` (`/` `Slim`)** | **方案 B（备选）：`LitePKI-BiFPN-YOLO11`** | **方案 C（极简保底）：`SubP2-Slim + Inner-SDIoU`** |
| :--- | :--- | :--- | :--- |
| **创新构建方式** | 针对可见光长焦物理痛点的原创模块与尺度损失组合 | 跨遥感旋转检测顶会 `PKINet` 迁移与反无人机改造 | 轻量通道裁剪 + 确定性注入 + 现成损失改良 |
| **网络结构核心** | `SGPFusion` (无 P2 头子像素语义门控注入) + `C3k2-DPBC` (`RepCSDConv` 5分支折叠 + `PBCGate` 峰背差门控) + 可选 `P5-Slim` | `C3k2-LitePKI` (无空洞多核 + 1×9/9×1 深度条形锚点) + `W-P2P3-BiFPN` | `S2DDown` + `P5-Slim` |
| **损失与分配核心** | `ZSA-Loss` (变焦尺度自适应 `AdaNWD` + `CIoU` 平滑门控) + `TAL-Calib` | `Scale-Shape-NWD Loss` | `Inner-SDIoU` (`ratio=1.20`) |
| **Params / GFLOPs (vs 原生)** | `n`: 2.647M (+2.5%) / 7.04 (+10.5%)<br>`n-Slim`: **2.034M (-21.2%)** / 6.52 (+2.4%)<br>`s-Slim`: **5.466M (-41.9%)** / **20.50 (-4.3%)** | 约 `2.5M~3.0M` / `7.2~8.5 GFLOPs` | 约 `2.0M` / `6.4 GFLOPs` |
| **静态输出张量** | `(1, 5, 8400)`（免改 C++ 上位机） | `(1, 5, 8400)`（免改 C++ 上位机） | `(1, 5, 8400)`（免改 C++ 上位机） |
| **RK3588 NPU 算子直通** | 100% 标准基础算子，`RepCSDConv` 折叠为单路 `3×3` | 100% 标准基础算子（含大条形 DWConv） | 100% 标准基础算子 |
| **文献查重安全性** | 极高（无现成拼装撞车） | 高（跨域迁移+针对性无空洞/防杂波重构） | 中等 |

---

## 三、 下一步实验启动清单

待确认选定主方案（推荐优先以 **方案 A `PBC-YOLO11n` / `PBC-YOLO11n-Slim`** 开展 6 组消融，收敛达标后同步扩训 `s` 规格）后，依次执行以下工程实施：
1. 在 `scripts/` 下编写自定义模块库与 YAML 配置文件，完成随机初始化前向/反向传播、重参数化等价融合（误差 $< 10^{-5}$）、`opset 17` 静态 ONNX 导出与 `OnnxDetector` 校验；
2. 扩展 `scripts/train_uav_detector.py` 支持自定义模型结构与损失函数注册，在 `Anti-UAV-Merged`（11,772 Train）上按 300 Epochs 全量协议依次训练 `Exp 1 ~ Exp 5`；
3. 在双验证集（`Merged Val` + `DUT Val`）、分尺度桶（`<8px / 8~16px / >16px`）及 C++ `bench_exp` 7 序列冷重捕基准完成全维度评测，数据同步回填至本工作区及 [YOLO11可见光反无人机目标检测研究.md](file:///d:/PyProjects/RGB_PTZ_Integrated/课题/02_目标检测研究/YOLO11可见光反无人机目标检测研究.md)。
