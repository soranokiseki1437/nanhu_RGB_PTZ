# SOT 重训与抗虚警评估数据集下载与准备指南

> **归属工程**：[RGB_PTZ_Integrated](file:///d:/PyProjects/RGB_PTZ_Integrated)  
> **覆盖数据集**：`Drone-vs-Bird`（地对空飞鸟干扰与抗虚警校验集）、`LaSOT`（大规模长时单目标跟踪通用基准）

---

## 一、 磁盘空间占用与存储配置总览

| 数据集 | 规模与序列数 | 压缩包 / 下载体积 | 解压后净占用 | 建议预留空间（含解压缓冲） |
| :--- | :--- | :---: | :---: | :---: |
| **Drone-vs-Bird**（官方挑战赛版） | 77 段训练视频（SD ~ 4K） | 约数 GB ~ 十余 GB | 视抽帧比例而定 | **≥ 30–50 GB** |
| **Drone-vs-Bird**（社区图像子集） | 预处理图像帧子集（管线联调） | 约 1 GB | 约 1 GB | **≥ 3 GB** |
| **LaSOT**（主集） | 70 类 / 1,400 段视频 | 约 227 GB | 约 250–280 GB | **≥ 320–350 GB** |
| **LaSOT-ext**（扩展集，可选） | 15 类 / 150 段视频 | 约 59–64 GB | 约 65–70 GB | **≥ 80 GB** |

**存储介质与路径规范**：
* 统一存放于独立非系统盘 **NTFS 格式固态硬盘（SSD）**（推荐路径 `D:\Datasets_SOT\`），避免进入本工程 Git 仓库目录树导致仓库检索与版本控制变慢；
* `LaSOT` 包含数百万张 JPG 小文件，机械硬盘随机读取速率极低，训练与评测必须部署在 SSD 上。

---

## 二、 Drone-vs-Bird Detection Challenge 数据集

### 2.1 数据集规格与用途
* **学术出处**：WOSDETC *Drone-vs-Bird Detection Grand Challenge*（IEEE AVSS / ICASSP / IJCNN 挑战赛基准）
* **数据体量与特征**：包含 **77 段**训练视频序列（平均每段约 **1,384 帧**），分辨率覆盖标清至 **4K（3840×2160）**；画面包含多型号旋翼/固定翼无人机、远距离弱小目标（低对比度、强逆光、复杂地表与天空背景）及大量飞鸟群干扰；仅对无人机目标进行边界框标注（飞鸟作为纯负样本干扰存在）。
* **工程定位**：用于验证条件式二级抗虚警校验模块（`VaL_CNN`）及检测重捕链路在复杂飞鸟干扰下的虚警抑制能力（FP/frame）。
* **空间占用与抽帧建议**：官方原始视频总体积约数 GB 至十余 GB；若全部以无损 PNG 逐帧展开会导致磁盘占用急剧膨胀，建议按需抽取关键帧或按固定步长抽取 JPG 帧，预留 **≥ 30–50 GB** 空间即可满足视频存储、抽帧缓存与标注转换需求。

### 2.2 获取途径与国内网络拉取方式
* **官方 GitHub 仓库（标注文件、评测工具与目录规范）**：  
  `https://github.com/wosdetc/challenge`
* **原始视频序列申请流程（受科研使用协议 DUA 保护，需邮件申请）**：
  1. 从官方仓库获取并填写签署 **Data Usage Agreement（DUA，数据使用协议）**；
  2. 将签字后的 DUA 发送至官方竞赛组委会邮箱：**`wosdetc@googlegroups.com`**；
  3. 审核通过后，组委会将通过邮件回复训练与测试视频序列的下载链接。
* **国内网络多线程断点续传下载**：
  收到官方邮件下载链接后，建议使用 `aria2c` 开启多线程与断点续传拉取视频压缩包，避免大文件单线程连接超时中断：
  ```powershell
  aria2c -x 16 -s 16 -c "<官方邮件提供的视频下载链接>" -d D:\Datasets_SOT\Drone-vs-Bird\videos
  ```
* **管线早期联调过渡源**：
  在等待官方 DUA 审核期间，若需先行验证 `VaL_CNN` 训练与评测脚本通路，可从 **OpenDataLab**、**Kaggle** 或 **Mendeley Data** 获取社区整理的 Drone-vs-Bird 预处理图像子集（约 1 GB）执行管线联调。
* **辅助标注与格式转换开源工具参考**：
  * 辅助标签规范与帧转换说明：`https://raysonlaroca.github.io/supp/drone-vs-bird/`
  * 竞赛数据加载参考仓库：`https://github.com/yjwong1999/IJCNN2025-DvB`、`https://github.com/i-sahajmistry/BvD-ICASSP-2023`

### 2.3 标注格式与本地目录组织
* **官方逐帧文本标注格式**（每个视频对应一份 `.txt` 文件，仅记录存在无人机目标的帧）：
  ```text
  <framenum> <num_objs> <top_x_1> <top_y_1> <width_1> <height_1> [<top_x_2> <top_y_2> <width_2> <height_2> ...]
  ```
* **本地建议目录结构**：
  ```text
  D:\Datasets_SOT\Drone-vs-Bird\
  ├── videos\                # 原始视频序列文件
  ├── annotations\           # 逐序列官方 txt 标注文件
  └── frames_yolo\           # 按需抽帧转换后的图像与 YOLO 格式标签（可选）
  ```
* **完整性校验**：核对 `annotations\` 与 `videos\` 中 **77 段**训练序列一一对应，确保无空文件或损坏视频流。

---

## 三、 LaSOT（Large-scale Single Object Tracking）数据集

### 3.1 数据集规格与用途
* **学术出处**：Heng Fan 等人提出的大规模长时单目标跟踪基准（CVPR 2019 / IJCV 2021）
* **数据体量与版本划分**：
  * **会议版（LaSOT 主集，70 类 / 1,400 段视频）**：下载压缩包约 **227 GB**，解压后净占约 **250–280 GB**，建议预留 **≥ 320–350 GB** 空间；覆盖长时连续跟踪、全遮挡重现、视野出界与显著尺度变化；
  * **期刊扩展子集（LaSOT-ext，新增 15 类 / 150 段视频）**：下载体积约 **59–64 GB**，解压后约 **65–70 GB**，建议预留 **≥ 80 GB** 空间；包含高难度相似干扰物与小尺度运动目标。
* **工程定位**：用于自研轻量 SOT 网络（`Rep-LightTrack`）的长时表观表征、尺度回归与抗遮挡能力预训练及长时跟踪评测。

### 3.2 国内网络下载途径与命令行拉取

#### 方式一：Hugging Face 国内镜像 `hf-mirror.com`（推荐，支持断点续传与按类别分批拉取）

1. **安装依赖并配置国内镜像环境变量（PowerShell）**：
   ```powershell
   pip install -U huggingface_hub
   $env:HF_ENDPOINT="https://hf-mirror.com"
   ```

2. **Python 全量/分批拉取脚本**：
   ```python
   import os

   # 强制指向 Hugging Face 国内镜像站
   os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

   from huggingface_hub import snapshot_download

   # 1. 拉取 LaSOT 主集（70 类 / 1,400 序列，约 227 GB，自动断点续传）
   snapshot_download(
       repo_id="l-lt/LaSOT",
       repo_type="dataset",
       local_dir=r"D:\Datasets_SOT\LaSOT",
       max_workers=4,
   )

   # 若需按类别分批下载（例如仅先拉取航空/飞鸟相关类别验证），可传入 allow_patterns：
   # snapshot_download(
   #     repo_id="l-lt/LaSOT",
   #     repo_type="dataset",
   #     local_dir=r"D:\Datasets_SOT\LaSOT",
   #     allow_patterns=["airplane*", "bird*", "drone*"],
   #     max_workers=4,
   # )

   # 2. 按需拉取 LaSOT-ext 扩展集（15 类 / 150 序列，约 59–64 GB）
   snapshot_download(
       repo_id="l-lt/LaSOT-ext",
       repo_type="dataset",
       local_dir=r"D:\Datasets_SOT\LaSOT-ext",
       max_workers=4,
   )
   ```

#### 方式二：OpenDataLab（书生·万象，上海 AI Lab 国内节点直连）

适合在不使用镜像变量的情况下通过国内 CDN 高速直连下载：
```powershell
pip install -U openxlab
openxlab login
openxlab dataset get --dataset-repo OpenDataLab/LaSOT --target-path D:\Datasets_SOT\LaSOT
```

#### 方式三：百度网盘官方分流与项目主页

* **官方网站**：`https://vision.cs.stonybrook.edu/~lasot/`
* **镜像汇总页（含百度网盘全量及按类别分卷下载链接 / Google Drive / OneDrive）**：`https://hengfan2010.github.io/LaSOT/`
* **官方评测工具库**：`https://github.com/HengLan/LaSOT_Evaluation_Toolkit`
* **解压提示**：通过网盘分卷下载后，需先校验压缩包完整性再分批解压，确认序列目录无误后删除原压缩包以释放缓冲磁盘空间。

### 3.3 本地目录组织与完整性校验
* **本地建议目录结构（主集预留 ≥ 320–350 GB SSD 空间）**：
  ```text
  D:\Datasets_SOT\
  ├── LaSOT\
  │   ├── airplane\
  │   │   ├── airplane-1\
  │   │   │   ├── img\               # 连续视频帧 (*.jpg)
  │   │   │   ├── groundtruth.txt    # 逐帧 [x, y, w, h] 标注
  │   │   │   ├── full_occlusion.txt # 全遮挡属性标志
  │   │   │   ├── out_of_view.txt    # 出视野属性标志
  │   │   │   └── nlp.txt            # 文本描述
  │   │   └── ...
  │   └── ... (共 70 个类别目录)
  └── LaSOT-ext\                     # 扩展集 15 个类别目录（可选）
  ```
* **完整性校验**：
  1. 确认 `LaSOT\` 根目录下共包含 **70** 个类别文件夹，累计 **1,400** 个子序列目录；
  2. 每个序列目录下均包含 `img\` 帧目录与行数一致的 `groundtruth.txt`、`full_occlusion.txt`、`out_of_view.txt`；
  3. 若拉取 `LaSOT-ext\`，确认包含 **15** 个类别目录、累计 **150** 个子序列。
