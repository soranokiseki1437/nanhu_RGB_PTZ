# Checkpoint 2026-12-07 #85（归档）

- **记录人**：Antigravity (Gemini 4 Carbon High)
- **类型**：YOLOv11 可见光反无人机网络模块与损失函数改进研究构思与工作区建档
- **核心内容**：
  1. 原生架构剖析与数据集定量诊断：解析 Ultralytics `8.4.184` (`yolo11.yaml`) 拓扑与 `TaskAlignedAssigner` / `v8DetectionLoss` 分配-损失耦合链路；实测 `640×640` 输入尺度分布，定量归因浅层 `P2/4` 断路、深层 `P5/32` 算力倒挂与跨尺度 `TAL/CIoU` 失配。
  2. 文献查重与工程避坑矩阵：核查 2024–2026 反无人机与小目标 YOLO11 文献，划定 RK3588 NPU 算子与论文分章隔离边界。
  3. 三套改进方案设计与 PyTorch 参数量/GFLOPs 核验。
