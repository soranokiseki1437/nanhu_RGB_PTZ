# Checkpoint 归档：#82

### Checkpoint 2026-11-26 #82
- **记录人**：Antigravity (Gemini 4 Hydrogen High)
- **类型**：`Anti-UAV-Merged` 检测模型主线统一收口与全链路构建验收
- **核心内容**：
  1. **检测资产与论文素材统一**：
     - 工程检测权重与部署模型统一收拢为 `weights/scratch/yolo11n_merged_scratch.pt` / `models/yolo11n_merged_scratch.onnx`（Merged mAP@50 93.27% / DUT 87.02%）与 `weights/scratch/yolo11s_merged_scratch.pt` / `models/yolo11s_merged_scratch.onnx`（Merged mAP@50 94.68% / DUT 90.19%）；
     - 远场景弱小目标推断画中画图集基于 `yolo11s_merged_scratch.pt` 重新生成，论文素材与 `yolo_merged_eval_summary.csv` 统一呈现融合模型实测指标。
  2. **C++ 工程与离线评测工具对齐**：
     - 更新 `objecttracker.cpp`、`tools/test_amft.cpp`、`tools/bench_exp.cpp`、`tools/bench_redetect.cpp` 与 `scripts/generate_distant_uav_gallery.py`，统一挂载 `yolo11{n,s}_merged_scratch` 与 `yolov8n.onnx` COCO 基线；
     - `bench_exp.exe --merged` 空载 GPU 端到端闭环耗时实测：`M11n_Sc` 单帧 `5.64 ms`（`Area03_SoftLT` `8.62 ms`，劫持 **0.00%**），`M11s_Sc` 单帧 `6.28 ms`（`Area03_SoftLT` `9.19 ms`，劫持 **0.11%**，HitCLE **4.9 px**；`RawArea03` AUC **72.92%**、DP@20 **90.81%**、Miss **7.89%**）。
  3. **编译构建与回归验证**：
     - 主工程 Release (`RGB_PTZ_Integrated.exe`) 与 `test_amft.exe`、`bench_exp.exe`、`bench_redetect.exe` 均 0 错误构建完成；`test_amft.exe` 全项 5/5 PASS（调用率 0.00%，定位误差 2.66 px）。
