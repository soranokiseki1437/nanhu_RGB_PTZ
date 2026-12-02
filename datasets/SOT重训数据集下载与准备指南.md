# 可见光反无人机 SOT 数据集下载与准备指南

> **归属工程**：[RGB_PTZ_Integrated](file:///d:/PyProjects/RGB_PTZ_Integrated)  
> **覆盖数据集**：`MM-UAV`（RGB 支路）、`UAV-Anti-UAV`（V1.5 纯 RGB）、`VETD220`（APS 可见光支路）、`FRED`（RGB 支路）  
> **存储规范**：统一存放于独立非系统盘 **SSD**（建议目录 `D:\Datasets_AntiUAV_RGB\` 或训练机对应高速数据盘）；仅保留可见光图像帧与标注文件，跳过事件流与红外流以节省空间。

---

## 一、 空间需求与数据集总览

| 数据集 | 视角与模态 | 真实规模与划分 | 拉取筛选策略 | 建议预留空间（SSD） |
| :--- | :--- | :--- | :--- | :---: |
| **`MM-UAV`** (arXiv:2511.18344) | 地对空；提取 **RGB 支路** | `1,200` train / `121` test 序列 | 仅保留 RGB 视频/帧与标注（跳过 IR 与 Event 流），按 `track_id` 拆为 SOT 单目标序列 | **≥ 180–240 GB** |
| **`UAV-Anti-UAV`** (arXiv:2512.07385, V1.5) | 空对空；**纯 RGB** | `1,400` train / `420` test 序列（5 类无人机） | 全量拉取（原生 SOT 目录格式，用 `Videos2Frames.py` 抽帧） | **≥ 150–220 GB** |
| **`VETD220`** (*IEEE T-CSVT*) | 地对空；提取 **APS 可见光支路** | `220` 序列（分 `train` / `test`） | 仅保留 `aps/` 可见光帧与 `label.txt`（跳过 `event/`） | **≥ 20–40 GB** |
| **`FRED`** (ACM MM 2025) | 地对空；提取 **RGB 支路** | 分 `train` / `test` 序列 | 仅保留 RGB 帧与 `coordinates_rgb.txt` / `coordinates.txt`（跳过事件流） | **≥ 40–80 GB** |

---

## 二、 `MM-UAV`（RGB 支路，地对空）

### 2.1 官方信息与下载渠道
* **论文与项目主页**：[arXiv:2511.18344](https://arxiv.org/abs/2511.18344) | `https://xuefeng-zhu5.github.io/MM-UAV/`
* **官方代码与评测仓库**：`https://github.com/JJGU2291/MM-UAV-Benchmark`、`https://github.com/JJGU2291/MM-UAV-Evaluation-ToolKit`
* **国内公开下载入口**：
  * **魔搭 ModelScope（推荐国内直拉）**：`https://www.modelscope.cn/datasets/JinjieGu/MM-UAV`
  * **百度网盘**：`https://pan.baidu.com/s/1xYzvams9X972rGBm-RgY_g?pwd=mmmm`（提取码：`mmmm`）

### 2.2 拉取与 SOT 标准化命令
```bash
pip install -U modelscope
# 通过 ModelScope CLI 或 SDK 拉取至高速数据盘（按仓库结构仅保留 RGB 支路文件）
modelscope download --dataset JinjieGu/MM-UAV --local_dir ./MM-UAV_raw
```
* **格式转换规范**：原始 `MM-UAV` 按多目标跟踪（MOT，带 `track_id`）组织；训练准备脚本按每个视频内连续出现的 `track_id` 拆分为独立的单目标跟踪（SOT）序列文件夹（过短片段 `< 15` 帧或目标尺寸 `<= 2 px` 自动过滤），保留对应 RGB 图像帧与逐帧 `[x, y, w, h]` 标注，清理原始红外与事件流文件。

### 2.3 目标目录结构与校验清单
```text
MM-UAV/
├── train_sot/                 # 由 1,200 段地对空 RGB 训练视频拆分的单目标轨迹序列
│   ├── seq_0001_id1/
│   │   ├── img/               # *.jpg
│   │   └── groundtruth.txt    # 逐帧 [x, y, w, h]
│   └── ...
└── test_sot/                  # 由 121 段地对空 RGB 测试视频拆分的单目标轨迹序列
```
* **完整性校验**：确认 `train_sot/` 与 `test_sot/` 全部由 `MM-UAV` 原始 `train` 与 `test` 严格隔离转换，严禁跨划分混用；抽查每条序列图像帧数与 `groundtruth.txt` 行数一致。

---

## 三、 `UAV-Anti-UAV`（V1.5，纯 RGB 空对空）

### 3.1 官方信息、协议与下载渠道
* **论文与官方仓库**：[arXiv:2512.07385](https://arxiv.org/abs/2512.07385) | `https://github.com/983632847/Awesome-Multimodal-Object-Tracking/tree/main/UAV-Anti-UAV`
* **使用许可（严格遵守）**：`Academic Research Use Only`（仅限学术研究使用，严禁商用与军用）。
* **公开下载入口**：
  * **百度网盘（国内首选）**：`https://pan.baidu.com/s/139xn-nKY4KbTOupCn2XDyg?pwd=UAVU`（提取码：`UAVU`）
  * **Google Drive**：`https://drive.google.com/drive/folders/1Rvd7HcYirOEclB1xcnPNA_mL3fpvwgWI?usp=sharing`

### 3.2 抽帧与目录结构
下载并解压 `Train`（1,400 序列）与 `Test`（420 序列）后，使用官方仓库提供的 `Videos2Frames.py` 将各序列 `.mp4` 抽取为 `imgs/*.jpg` 帧序列。

```text
UAV-Anti-UAV/
├── Train/
│   ├── UAV-Anti-UAV_Train_000001/
│   │   ├── imgs/                  # 00000001.jpg ~ ...
│   │   ├── groundtruth_rect.txt   # 逐帧 [x, y, w, h]
│   │   ├── absent.txt             # 目标缺失标记 (1=缺失, 训练时过滤)
│   │   ├── attributes.txt
│   │   └── language.txt
│   └── ... (共 1,400 条训练序列)
└── Test/
    ├── UAV-Anti-UAV_Test_000001/
    └── ... (共 420 条测试序列)
```
* **完整性校验**：`Train/` 下共 **1,400** 个序列目录，`Test/` 下共 **420** 个序列目录；每个目录均已抽出 `imgs/` 且图片数量与 `groundtruth_rect.txt`、`absent.txt` 行数匹配。

---

## 四、 `VETD220`（APS 可见光支路，地对空）

### 4.1 官方信息与下载渠道
* **官方仓库**：`https://github.com/QiuuuJY/VETD220`
* **百度网盘下载**：`https://pan.baidu.com/s/1-d7QWWP78XauCHS5_KfXYg`（提取码：`qwer`）

### 4.2 精简解压与目录结构
解压后仅保留各序列内的 **`aps/`**（可见光强度帧）与 **`label.txt`**（逐帧目标框），删除 `event/` 目录以节省存储空间。

```text
VETD220/
├── train/
│   ├── list_train.txt
│   ├── sequence_001/
│   │   ├── aps/                   # 可见光强度帧
│   │   └── label.txt              # 逐帧边界框标注
│   └── ...
└── test/
    ├── list_test.txt
    └── ...
```
* **完整性校验**：对照 `list_train.txt` 与 `list_test.txt`，确认总计 **220** 个序列的 `aps/` 图像帧数与 `label.txt` 行数一一对应。

---

## 五、 `FRED`（RGB 支路，地对空）

### 5.1 官方信息与下载渠道
* **论文与项目主页**：[arXiv:2506.05163](https://arxiv.org/abs/2506.05163)（ACM MM 2025）| `https://github.com/miccunifi/FRED` | `https://miccunifi.github.io/FRED/`
* **公开下载入口**：
  * **Hugging Face**：`https://huggingface.co/datasets/GabrieleMagrini/FRED`
  * **Google Drive 镜像**：`https://drive.google.com/drive/folders/1pISIErXOx76xmCqkwhS3-azWOMlTKZMp?usp=share_link`
  * **划分索引文件**：`https://github.com/miccunifi/FRED/tree/main/dataset_splits`

### 5.2 国内镜像拉取与精简脚本（仅提取 RGB 帧与标注）
```python
import os
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
os.environ["HF_HUB_DISABLE_XET"] = "1"

from huggingface_hub import snapshot_download

snapshot_download(
    repo_id="GabrieleMagrini/FRED",
    repo_type="dataset",
    local_dir="./FRED_archives",
    max_workers=4,
)
```
* **解压筛选规范**：`FRED` 按序列打包为 `.zip`，且在 RGB 图像周边做了统一对齐填充：
  - 仅解压 RGB 图像目录与 **`coordinates_rgb.txt`**（不含填充区的纯 RGB 原始边界框）及 `coordinates.txt`，跳过事件相机数据流；
  - 多目标片段按文件中给出的 `id` 拆分为单目标轨迹序列。

### 5.3 目标目录结构与校验清单
```text
FRED/
├── train_rgb/
│   ├── seq_001/
│   │   ├── rgb/                   # RGB 图像帧
│   │   ├── coordinates_rgb.txt    # 逐帧边界框与 ID
│   │   └── coordinates.txt
│   └── ...
└── test_rgb/
    └── ...
```
* **完整性校验**：依据 `FRED/dataset_splits` 核对 `train_rgb/` 与 `test_rgb/` 序列总数齐全，每条序列均可正常解析 `coordinates_rgb.txt` 且无损坏帧。
