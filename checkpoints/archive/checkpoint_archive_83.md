# Checkpoint 归档：#83

### Checkpoint 2026-12-02 #83
- **记录人**：Antigravity (Gemini 4 Neon High)
- **类型**：`LightTrackM_CASIA-ft_ep27` 模型交付、RKNN 转换与 SOT 内核即插即用改造
- **核心内容**：
  1. **CASIA 微调版 LightTrack 静态 ONNX 导出与校验**：
     - 归档权重 `weights/sot/lighttrack_casia_ft_ep27.pth`（源自 `F:\LightTrack_finetuned\LightTrackM_CASIA-ft_ep27.pth`）；
     - 扩展 `scripts/export_lighttrack_onnx.py` 与 `scripts/verify_lighttrack_onnx.py` 支持 `--prefix` 参数，导出 `models/lighttrack_casia_ft_ep27_{template,search_256,search_288}.onnx`（opset 17），E1/E2/E3 全部通过（PyTorch vs ORT CPU 最大相对误差 `2.568e-06`）。
  2. **SOT 跟踪内核即插即用选型**：
     - `mainwindow.cpp` 新增 `refreshTrackKernelList()`，自动扫描 `models/` 中完整的 `<prefix>_template.onnx` + `_search_256.onnx` + `_search_288.onnx` 三件套注入 `comboTrackKernel`，并同步扩展 `refreshModelList()` 过滤规则；
     - `configmanager.h/.cpp` 新增 `tracking/sotModel` 持久化；`trackingcontroller.h/.cpp` 与 `onnxsottracker.h` 支持按前缀动态重建并加载对应 `ISotTracker` 实例；`tools/test_sot_tracker.cpp` 新增 `--prefix` 参数。
  3. **局部烟雾验证**：
     - `test_sot_tracker.exe --gpu --seq video01,video02 --prefix lighttrack_casia_ft_ep27`（仅 2 组子集）：AUC 76.76%、DP@20 97.71%、Mean CLE 5.02 px；`test_amft.exe` 5/5 PASS。
