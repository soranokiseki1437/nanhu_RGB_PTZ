# Checkpoint 2026-12-22 #86（归档）

- **记录人**：Antigravity
- **类型**：工程仓库结构规整与全链路研发基线核验
- **核心内容**：
  1. **检测与重捕基线锁定**：`Anti-UAV-Merged` 300 轮重训 `yolo11n_merged_scratch.onnx`（2.96 ms）与 `yolo11s_merged_scratch.onnx`（4.73 ms）DirectML 推理基线及 7 序列冷重捕门控参数（`areaRatio [0.03, 16.0]`、`SoftKernelOnHighConf`）保持稳定。
  2. **双内核跟踪与工程文档同步**：`ISotTracker` / `OnnxSotTracker` 双内核架构、Release 构建目标（主工程、`test_amft`、`test_sot_tracker`）与根目录行为准则 `AGENTS.md`、`README.md`、`待执行方案/` 完成一致化对齐。
