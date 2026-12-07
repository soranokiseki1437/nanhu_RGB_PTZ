# Checkpoint 归档：#84

### Checkpoint 2026-12-02 #84
- **记录人**：Antigravity (Gemini 4 Neon High)
- **类型**：代码自检 5 项并发/UI/构建修复与 `LightTrackM_CASIA-ft_ep27` 全量 20 序列对照评测
- **核心内容**：
  1. **并发安全与 UI/构建修复**：
     - [objecttracker.h](file:///d:/PyProjects/RGB_PTZ_Integrated/objecttracker.h)：补全 `#include <atomic>`、`#include <deque>` 与 `Q_DECLARE_METATYPE(AMFTTrackingState)`，将 `m_redetectionEnabled` 改为 `std::atomic<bool>`；
     - [main.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/main.cpp)：注册 `TrackingKernel` 与 `AMFTTrackingState` 跨线程元类型；
     - [onnxsottracker.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/onnxsottracker.cpp)：`OnnxSotTracker::loadModel()` 入口补充 `std::lock_guard<std::recursive_mutex> lock(m_mutex)`；
     - [mainwindow.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/mainwindow.cpp)：`refreshTrackKernelList()` 对 `comboTrackKernel` 配置 `AdjustToMinimumContentsLengthWithIcon`、`setMinimumContentsLength(12)`、`Qt::ToolTipRole` 与 `index < 0` 保护；`refreshModelList()` 默认检测模型回退顺序对齐为 `yolo11s_merged_scratch.onnx` -> `yolo11n_merged_scratch.onnx` -> `yolov8n.onnx`；
     - 双路重编 `build/release/` 与 `build/app_build/release/`（均 0 错误且同步 `lighttrack_casia_ft_ep27_*.onnx`），`test_amft.exe` 回归验收 **5/5 PASS**。
  2. **全量 20 序列 DirectML 同口径对照评测（`Anti-UAV-Tracking-V0`，24,804 帧）**：
     - 原版 `lighttrack`：AUC **50.53%**、DP@20 **63.49%**、P_norm **56.12%**、Mean CLE **135.72 px**、Lost Rate **14.64%**、SR@0.50 **62.51%**、SR@0.75 **40.44%**、T1(256/288) **1.81 / 2.04 ms**、E2E **42.48 FPS**；
     - 微调版 `lighttrack_casia_ft_ep27`：AUC **54.82%**（+4.29%）、DP@20 **71.89%**（+8.40%）、P_norm **62.84%**（+6.72%）、Mean CLE **112.22 px**（-23.50 px）、Lost Rate **20.95%**（+6.31%，主要退化集中在 `video15`/`video18`/`video20`）、SR@0.50 **69.10%**、SR@0.75 **41.74%**、T1(256/288) **1.74 / 1.92 ms**、E2E **42.15 FPS**。
  3. **RK3588 协同交接文档**：
     - 将 RK3588 端 3 项待评估修改建议、已交付模型/校准资产路径与 20 序列实测参考写入 `D:\PyProjects\RK3588\待执行方案\05_并发安全加固与SOT模型选型UI优化建议.md`。
- **下一步**：结合全量 20 序列与外场实机飞行跟踪情况持续打磨模型抗跟丢能力并推进方案 07 消融研究。
