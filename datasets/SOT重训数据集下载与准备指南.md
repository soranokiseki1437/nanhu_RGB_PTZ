# SOT 重训与抗虚警评估数据集下载与准备指南

> **归属工程**：[RGB_PTZ_Integrated](file:///d:/PyProjects/RGB_PTZ_Integrated)  
> **覆盖数据集**：`Drone-vs-Bird`（地对空飞鸟干扰与抗虚警校验集）、`LaSOT`（大规模长时单目标跟踪通用基准）

---

## 一、 磁盘空间占用与存储配置总览

| 数据集 | 规模与序列数 | 压缩包精确体积 | 解压后净占用 | 建议预留空间（逐包解压删包 / 压缩包并存） |
| :--- | :--- | :---: | :---: | :---: |
| **Drone-vs-Bird**（官方挑战赛版） | 77 段训练视频（SD ~ 4K） | 约数 GB ~ 十余 GB | 视抽帧比例而定 | **≥ 30–50 GB** |
| **Drone-vs-Bird**（社区图像子集） | 预处理图像帧子集（仅联调脚本） | 约 1 GB | 约 1 GB | **≥ 3 GB** |
| **LaSOT**（主集） | 70 类 / 1,400 段视频 | **247.98 GB**（230.95 GiB） | 约 250–280 GB | 逐包解压并删包 **≥ 320–350 GB**<br>压缩包与解压并存 **≥ 500 GB** |
| **LaSOT-ext**（扩展集，可选） | 15 类 / 150 段视频 | **63.88 GB**（59.50 GiB） | 约 65–70 GB | **≥ 100 GB**（并存需 **≥ 140 GB**） |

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

### 2.2 官方原版真货获取与国内校园网拉取规范
WOSDETC 官方原版 77 段视频受科研数据使用协议（DUA）限制，**国内不存在公开免申请的官方原版镜像**；获取官方完整原版数据的唯一正规途径为邮件申请：

1. **官方 GitHub 仓库（标注文件、评测工具与目录规范）**：  
   `https://github.com/wosdetc/challenge`
2. **原始视频序列邮件申请流程**：
   * 使用**高校教育邮箱（`.edu.cn`）**提交申请（更容易通过学术身份审核）；
   * 从官方仓库获取并填写签署 **Data Usage Agreement（DUA，数据使用协议）**；
   * 将签字后的 DUA 发送至官方竞赛组委会邮箱：**`wosdetc@googlegroups.com`**；
   * 审核通过后，组委会将通过邮件回复训练与测试视频序列的下载链接。
3. **国内校园网多线程断点续传下载**：
   收到官方邮件下载链接后，使用 `aria2c` 开启多线程与断点续传拉取视频压缩包，避免大文件单线程连接超时中断：
   ```powershell
   aria2c -x 16 -s 16 -c "<官方邮件提供的视频下载链接>" -d D:\Datasets_SOT\Drone-vs-Bird\videos
   ```
4. **等待审核期间的管线联调替代源（非官方 77 段基准）**：
   第三方社区（如 Mendeley Data、Kaggle、OpenDataLab）收录的 ~1 GB 预处理图像子集并非官方 77 段连续长视频基准，仅用于在等待 DUA 审核期间先行验证 `VaL_CNN` 数据加载与训练脚本通路，不可替代官方基准用于最终消融评测。
5. **辅助标注与格式转换开源工具参考**：
   * 辅助标签规范与帧转换说明：`https://raysonlaroca.github.io/supp/drone-vs-bird/`
   * 竞赛数据加载参考仓库：`https://github.com/yjwong1999/IJCNN2025-DvB`、`https://github.com/i-sahajmistry/BvD-ICASSP-2023`

### 2.3 标注格式与本地目录组织
* **官方逐帧文本标注格式**（每个视频对应一份 `.txt` 文件，仅记录存在无人机目标的帧，末尾包含目标类别字段）：
  ```text
  <framenum> <num_objs> <top_x_1> <top_y_1> <width_1> <height_1> <class_1> [<top_x_2> <top_y_2> <width_2> <height_2> <class_2> ...]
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
* **官方权威入口与真伪校验索引**：
  * **作者官方项目与下载汇总页**：`https://hengfan2010.github.io/projects/LaSOT/`
  * **Stony Brook 官方下载页（须使用 `http://` 访问）**：`http://vision.cs.stonybrook.edu/~lasot/download.html`
  * **官方 70 类分卷 CRC-32 / MD5 / SHA-1 校验表**：`http://vision.cs.stonybrook.edu/~lasot/data/md5.txt`
  * **官方扩展集 SHA-1 校验表**：`http://vision.cs.stonybrook.edu/~lasot/data/extension_subset_sha1.txt`
  * **官方评测工具库**：`https://github.com/HengLan/LaSOT_Evaluation_Toolkit`
* **数据体量与版本划分**：
  * **会议版（LaSOT 主集，70 类 / 1,400 段视频）**：70 个独立类别 `.zip` 压缩包总计 **247.98 GB**（230.95 GiB），解压后净占约 **250–280 GB**；覆盖长时连续跟踪、全遮挡重现、视野出界与显著尺度变化；
  * **期刊扩展子集（LaSOT-ext，新增 15 类 / 150 段视频）**：15 个类别 `.zip` 压缩包总计 **63.88 GB**（59.50 GiB），解压后约 **65–70 GB**；包含高难度相似干扰物与小尺度运动目标。
* **工程定位**：用于自研轻量 SOT 网络（`Rep-LightTrack`）的长时表观表征、尺度回归与抗遮挡能力预训练及长时跟踪评测。

### 3.2 国内校园网可用下载渠道与实操规范

#### 渠道一：官方百度网盘免提取码分流（校园网最稳直达）

作者团队官方维护、无需提取码的国内网盘分流（作者主页已停供单独测试集网盘包，需下载全量后按 `testing_set.txt` 划分）：
* **70 类独立 `.zip` 分卷分享（推荐，便于分批下载与按 `md5.txt` 逐包校验）**：  
  `https://pan.baidu.com/s/1xFANiqkBHytE7stMOLUpLQ`
* **全量单目录打包分享（官方整包 MD5：`2f9fb392c6e2ce0192bba0d531703e2d`）**：  
  `https://pan.baidu.com/s/1UbcQIU-Fpps7Jqq4WHRRkA`

#### 渠道二：Hugging Face 作者官方仓库 `l-lt/LaSOT`（命令行自动化断点续传）

仓库 `l-lt/LaSOT` 与 `l-lt/LaSOT-ext` 由论文第一作者 Heng Fan 维护，内容为 70 个类别 `.zip` 与 `training_set.txt` / `testing_set.txt`（扩展集为 15 个类别 `.zip`）。

**校园网实操三条必避规则**：
1. **必须关闭 Xet 协议**：`l-lt/LaSOT` 已启用 Hugging Face Xet 存储，国内镜像或校园网拉取时必须设置 **`$env:HF_HUB_DISABLE_XET="1"`**，否则会触发 `xet-read-token` 报错；
2. **严禁将 `hf-mirror.com` 路由到海外代理**：镜像站检测到海外出口 IP 会直接返回 `HTTP 308` 跳转回 `huggingface.co` 导致镜像失效。校园网直连时启用 `HF_ENDPOINT="https://hf-mirror.com"`；若本机已开启 Clash/代理且节点在海外，需在代理规则中将 `hf-mirror.com` 设为 `DIRECT`，或直接不设 `HF_ENDPOINT` 走代理拉取官方源；
3. **压缩包解压层级**：单个 `<cat>.zip` 解压后直接展开 `<cat>-1\`、`<cat>-2\` 目录（无外层 `<cat>\` 父目录），必须按类别解压至 `LaSOT\<cat>\` 下；建议下载并核对 `md5.txt` 后逐包解压并删除原 `.zip`，以节省约 231 GiB 磁盘缓冲空间。

**PowerShell 环境配置**：
```powershell
pip install -U huggingface_hub
$env:HF_ENDPOINT="https://hf-mirror.com"
$env:HF_HUB_DISABLE_XET="1"
```

**Python 拉取与按类别规范解压脚本**：
```python
import os
import zipfile
from pathlib import Path

os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
os.environ["HF_HUB_DISABLE_XET"] = "1"

from huggingface_hub import snapshot_download

zip_root = Path(r"D:\Datasets_SOT\LaSOT_zips")
lasot_root = Path(r"D:\Datasets_SOT\LaSOT")
lasot_root.mkdir(parents=True, exist_ok=True)

# 1. 拉取 LaSOT 主集压缩包（70 个 .zip + training_set.txt + testing_set.txt，约 230.95 GiB）
#    若需分批拉取，可追加参数：allow_patterns=["training_set.txt", "testing_set.txt", "airplane.zip", "bird.zip"]
snapshot_download(
    repo_id="l-lt/LaSOT",
    repo_type="dataset",
    local_dir=str(zip_root),
    max_workers=4,
)

# 2. 按需拉取 LaSOT-ext 扩展集压缩包（15 个 .zip，约 59.50 GiB）
# snapshot_download(
#     repo_id="l-lt/LaSOT-ext",
#     repo_type="dataset",
#     local_dir=r"D:\Datasets_SOT\LaSOT-ext_zips",
#     max_workers=4,
# )

# 3. 将 split 文件移动到 LaSOT 根目录，并逐包解压至 LaSOT\<category>\ 后删包释放空间
for txt_name in ("training_set.txt", "testing_set.txt"):
    src = zip_root / txt_name
    if src.exists():
        src.replace(lasot_root / txt_name)

for zf_path in sorted(zip_root.glob("*.zip")):
    cat_dir = lasot_root / zf_path.stem
    cat_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zf_path, "r") as zf:
        zf.extractall(cat_dir)
    zf_path.unlink()  # 确认解压无误后删除原 zip；如需保留校验请先核对 md5.txt 再删除
```

#### 渠道三：`LaSOT-ext` 官方 HTTP 直连备选
* **扩展集单文件直连（59.19 GiB / 63.56 GB，须用 `http://`）**：  
  `http://vision.cs.stonybrook.edu/~lasot/data/LaSOT_extension_subset.zip`
* 可配合 `aria2c -x 8 -s 8 -c` 断点续传拉取，下载后与 `extension_subset_sha1.txt` 比对 SHA-1 校验码。

#### 渠道四：第三方平台备选（OpenDataLab）
* `OpenDataLab`（`https://opendatalab.com/OpenDataLab/LaSOT`）属于需注册登录并配置 AK/SK 的第三方备选渠道；使用前需登录官网确认目标条目是否提供平台原生文件直下，不作为无账号校园网环境的首选通道。

### 3.3 本地目录组织与完整性校验
* **本地目录结构**：
  ```text
  D:\Datasets_SOT\
  ├── LaSOT\
  │   ├── training_set.txt
  │   ├── testing_set.txt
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
* **完整性与真伪校验**：
  1. **哈希真伪校验**：解压前在 PowerShell 中对任意下载包执行 `Get-FileHash <cat>.zip -Algorithm MD5`（扩展集用 `-Algorithm SHA1`），与官方 `md5.txt` / `extension_subset_sha1.txt` 逐项比对一致（例如 `airplane.zip` 的 MD5 应为 `3116C3B9F7AB328B254D2D5647963C94`）；
  2. **目录结构校验**：确认 `LaSOT\` 根目录下共包含 **70** 个类别文件夹，累计 **1,400** 个子序列目录，且存在 `training_set.txt` 与 `testing_set.txt`；
  3. **序列文件校验**：每个序列目录下均包含 `img\` 帧目录与行数一致的 `groundtruth.txt`、`full_occlusion.txt`、`out_of_view.txt`；
  4. **扩展集校验**：若拉取 `LaSOT-ext\`，确认包含 **15** 个类别目录、累计 **150** 个子序列。
