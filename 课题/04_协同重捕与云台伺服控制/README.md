# 第 4 章素材目录：检测-跟踪协同重捕状态机与光电云台伺服控制

## 本章核心内容与对应工程源码

| 论文小节 | 核心内容 | 对应工程源码 |
| :--- | :--- | :--- |
| **4.1–4.2** | 跟踪为主按需唤醒检测架构、四态状态机与 AMFT 三维可靠度评估（$S_{conf}, S_{mot}, S_{bg}$ 与动态门限 $\tau_t$） | [amftevaluator.h](file:///d:/PyProjects/RGB_PTZ_Integrated/amftevaluator.h)、[amftevaluator.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/amftevaluator.cpp) |
| **4.3** | 不可变首帧外观锚点、分级防误劫持重捕（`Area03 + SoftLT + Lag1`）与 30 倍变焦双触发尺度校准 | [objecttracker.h](file:///d:/PyProjects/RGB_PTZ_Integrated/objecttracker.h)、[objecttracker.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/objecttracker.cpp)、[lensmanager.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/lensmanager.cpp)、[bench_exp.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/tools/bench_exp.cpp) |
| **4.4** | 光电云台机电时延分析、卡尔曼滤波多步速度前馈、积分分离 PID、动态死区与失锁重捕伺服软启动 | [trackingcontroller.h](file:///d:/PyProjects/RGB_PTZ_Integrated/trackingcontroller.h)、[trackingcontroller.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/trackingcontroller.cpp)、[ptzcontroller.cpp](file:///d:/PyProjects/RGB_PTZ_Integrated/ptzcontroller.cpp) |

## 已沉淀论文素材与待补图表
- [x] [01_AMFT状态机与防误劫持分级重捕数学建模.md](file:///d:/PyProjects/RGB_PTZ_Integrated/课题/04_协同重捕与云台伺服控制/01_AMFT状态机与防误劫持分级重捕数学建模.md)（对应 4.1、4.2、4.3.1–4.3.2、4.5.1–4.5.2）
- [x] [02_光学变焦尺度校准与光电云台伺服控制建模.md](file:///d:/PyProjects/RGB_PTZ_Integrated/课题/04_协同重捕与云台伺服控制/02_光学变焦尺度校准与光电云台伺服控制建模.md)（对应 4.3.3、4.4、4.5.3）
- [ ] `figures/`（状态转移图、控制框图、AMFT 遮挡时序曲线、冷重捕策略消融对比图、前馈/软启动/变焦实机响应曲线）
