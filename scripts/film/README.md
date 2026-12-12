# 七位角色的动画制作 · Character film production

日常安装只需下载 Mac DMG。角色包已经包含播放所需的全部文件，用户电脑无需安装模型或运行 ComfyUI。

For the app, install the Mac DMG. For an independent character update, use the character library. The optional production archive contains the selected generation graphs, reference frames and green-screen footage. No model weights or server credentials are included.

## Mac 0.7.0 · 七位角色的新增互动

在签名的 0.4.3 版本上增补，旧组件逐一核验。每位分别制作 caress、poke、doze、awaken、peek、blush、balance、keepsake 的完整演出。MiniMax-H3 从已有角色形象生成整身动作。SeedVR2 超分，随后制作透明、遮罩及网页轨道。显存较小时可减小 VAE 的时空分块，保持目标尺寸和时间线。片段之间不做肢体拆分或淡化叠图。

- 每段原始动作与超分成果进入 render.sh。以角色名和动作名组成文件前缀，例如 `lily_caress`。同一前缀的成品包含透明 2K .mov、标准 -small.mov、点击 .mask 和网页 .mp4。
- `check_interactions.py` 比较待机接点、重复帧、边缘和帧间变化，配合逐段抽帧复核。同一角色所有片段的遮罩和接点再由 `tests/verify-packs043.py` 与播放器测试覆盖。
- `python3 -B scripts/film/interactions.py --source OLD_PARTS --ready READY all` 要求本地备齐 21 个原版组件和 56 段新增互动的全部轨道。输出到 `dist/070-packs` 并写新版目录，不能代替离线签名。公开分发的是成品和校验文件，模型、工作目录及签名私钥不随应用发布。

## 先看一段完整动作

角色库可预览每个动作，并可打开和保存带透明通道的 2048 × 2048 原片。QuickTime 和部分播放器可能将透明区域显示为黑色。检查细发丝、手指和琴弓时，可用下面的工具生成深浅两种背景的演示片。

```sh
swiftc -O scripts/film/movie.swift -o /tmp/pet-movie
python3 scripts/film/proof.py /tmp/pet-movie /tmp/light.mp4 films/violin.mov --background f6f2ed
python3 scripts/film/proof.py /tmp/pet-movie /tmp/dark.mp4 films/violin.mov --background 323947
```

上例中的 `films` 指解开的角色包目录下的同名文件夹。连续传入多段原片可以按原始时间拼接，检查空手姿态和鞋底位置。桌面点播中途打断的实际表现请用原生测试窗口检查。

## 从制作包重建

每位角色的独立 Release 都有可选的 `-production.zip` 和同名校验文件。可从[当前目录](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.2/characters/index-042.json)中的下载地址找到对应版本。进入解压目录运行 `shasum -a 256 -c SHA256SUMS`。制作包和对应应用源码配套，脚本位于仓库的 `scripts/film`。素材权利见 NOTICE。

1. 准备支持 MiniMax H3 和 SeedVR2 节点的 ComfyUI。模型文件名、采样参数、种子和文字描述都在 `graphs/*.json`。这些文件采用 ComfyUI API 图格式。按各模型作者的条款单独获取权重。把制作包 `input/` 的内容复制到 ComfyUI 的 input 目录，保留子目录名。新镜头位于 `pets042/`，卡提沿用的镜头位于 `cart040/`。六位新增影片角色另附 `stance-h3.json` 和空手参考帧选择记录。
2. 复用已选定的 H3 原片时，直接执行对应的 `*-seedvr2.json` 即可。要重拍则先运行 `*-h3.json`，以同一张空手全身画面约束片头和片尾。有些镜头还有演奏姿势或持续动作的参考画面。拍摄时固定镜头、光线和绿幕，给花瓣、长发与道具留边。
3. 有 `holdH3` 的镜头各有一次独立的持续表演。原片保存在 `parts`。根据 `recipes.json` 里的 `insertAt` 取同一姿势作为这段表演的首尾参考，生成后用 `python3 scripts/film/splice.py main.mp4 hold.mp4 FRAME joined.mp4` 嵌回，再做超分。重新拍摄后应重新选取姿势和帧号。
4. 将输入超分图的影片另存为工作区的 `raw/动作ID.mp4`，将 SeedVR2 实际输出放到 `hi/动作ID.mp4`。超分在 2048 方形坐标系中处理，有些镜头跳过了纯色边缘。按配方 `crop` 的前两个坐标 X、Y，在工作区运行 `bash "$REPO/scripts/film/render.sh" 动作ID X Y`。脚本在原坐标恢复透明画布，去绿边，参照源片校色，编码并校验透明通道。拉琴的金色光效单独处理。
5. 逐段检查起势、肢体、道具接触、鞋底、服饰、持续段接缝和回到空手的过程。使用 `inspect_take.py` 生成检查图，人工选择封面和允许提前收势的帧对，写入对应的 `characters/film/editions/<角色 ID>/cuts.json`。重拍或更换超分参数后必须重新检查。随机模型、运行库和硬件不同可能影响结果。
6. 每位角色单独准备一个 ready 目录，文件名使用动作 ID。用 `python3 scripts/film/edition.py lily /path/to/ready` 打包莉莉，其他角色替换第一个参数。七份齐备后运行 `python3 scripts/film/edition.py catalog` 更新当前目录和离线卡片。发布新内容前提高对应的包版本。早期的 `package.py` 命令会写入 0.4.0 目录，只用于复现历史版本。
7. 用 `scripts/film/audit.py` 检查透明范围、时长、所有首尾组合和提前收势点，配合 `tests/macos-film.sh` 与真实窗口录制复核。附加的数值分析脚本需要 NumPy 与 OpenCV。媒体处理使用 FFmpeg、Apple 编译工具、AVFoundation 和 VideoToolbox，按一次一段预留约 15 GB 临时空间。

## 播放文件

- `films/ID.mov` 为 24 fps、2048 方形的 HEVC 透明原片，支持原生预览与导出。
- `films/ID-small.mov` 为同一条时间轴的 512 方形透明视频，供小尺寸桌面窗口节能播放。
- `films/ID.mp4` 上半部是预乘颜色，下半部是透明度，二者各为 640 方形。浏览器与后续跨平台播放器可使用这条轨道。
- `films/ID.mask` 是逐帧 96 × 96 点击区域，每行 12 字节，从左上开始，最高位在前。取当前实际显示帧的区域。
- `posters/ID.png` 是菜单使用的静态缩略图。

The source timeline uses zero-based frames. A sustain range includes its start and excludes its end. An exit pair names the last displayed frame before a permitted skip and the first frame shown after the skip. Normal playback never takes these shortcuts. When a request arrives, follow the outgoing recovery to its neutral endpoint unless two neighboring glances have an explicit matching pose. Refer to the Windows handoff in the repository for playback parity tests.

## 注视和透明轨道 · Gaze and portable tracks

每位角色保留自己的 35 段表演和状态动作，另有 16 段鼠标注视。方向从正上方顺时针编号 0 到 15。每一段都能从空手待机进入、保持呼吸和眨眼，再转回正面。可选的 `gazeJoins` 记录相邻方向之间可以直接衔接的帧，每项依次为当前帧、目标方向、目标帧。只有实际画面足够接近才使用，其他情况走本段收势。`gaze.py` 根据解码后的轮廓、脸部和相邻运动计算候选点，`footfall.py` 根据接地鞋子的移动估算步幅。数值结果还需结合实际画面检查。

独立的 `-portable-2k.zip` 供移植或创作使用。用 `python3 scripts/film/portable.py /path/to/unpacked-pack /tmp/pet-movie /tmp/tracks.zip` 可从 Mac 透明母片导出。先检查压缩包的 SHA-256，再核对 `manifest.json` 的角色、版本、轨道和源母片校验值。H.264 每帧上半为预乘颜色，下半为灰度透明度，各为 2048 方形。按有限范围 BT.709 解码后取灰度值为透明度，预乘颜色可直接按源覆盖方式合成。该文件独立于应用和角色包，普通安装无需下载。

Each of the sixteen gaze films has an entry, a sustained look and a return. Sectors start above the character and increase clockwise. Optional `gazeJoins` rows contain the outgoing frame, destination sector and incoming frame. When no close match exists, finish the recorded return. Match timing to the actual displayed frame.

The optional portable archive is exported from the full-size Mac masters. Decode limited-range BT.709 H.264 before splitting each frame into two 2048-square images. Use the top as premultiplied color and the bottom as opacity. For source-over compositing add the stored color to the background scaled by one minus opacity. Check the role, version, frame counts and both hashes in `manifest.json`. The smaller tracks inside the installable pack use the same layout.
