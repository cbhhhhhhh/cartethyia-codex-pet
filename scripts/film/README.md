# 卡提希娅动画制作 · Cartethyia film production

日常安装只需下载 Mac DMG。角色包已经包含播放所需的全部文件，用户电脑无需安装模型或运行 ComfyUI。

For the app, install the Mac DMG. For an independent character update, use the character library. The optional production archive contains the selected generation graphs, reference frames and green-screen footage. No model weights or server credentials are included.

## 先看一段完整动作

角色库可预览每个动作，并可打开和保存带透明通道的 2048 × 2048 原片。QuickTime 和部分播放器可能将透明区域显示为黑色。检查细发丝、手指和琴弓时，可用下面的工具生成深浅两种背景的演示片。

```sh
swiftc -O scripts/film/movie.swift -o /tmp/pet-movie
python3 scripts/film/proof.py /tmp/pet-movie /tmp/light.mp4 films/violin.mov --background f6f2ed
python3 scripts/film/proof.py /tmp/pet-movie /tmp/dark.mp4 films/violin.mov --background 323947
```

上例中的 `films` 指解开的角色包目录下的同名文件夹。连续传入多段原片可以按原始时间拼接，检查空手姿态和鞋底位置。桌面点播中途打断的实际表现请用原生测试窗口检查。

## 从制作包重建

[卡提 2.0.0 制作包](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/pack-cartethyia-v2.0.0/cartethyia-2.0.0-production.zip) 与同名校验文件放在角色 Release 中。解压后先运行 `shasum -a 256 -c SHA256SUMS`。制作包和应用源码配套使用，脚本位于仓库的 `scripts/film`。素材权利见 NOTICE。

1. 准备支持 MiniMax H3 和 SeedVR2 节点的 ComfyUI。模型文件名、采样参数、种子和文字描述都在 `graphs/*.json`。这些文件采用 ComfyUI API 图格式。按各模型作者的条款单独获取权重。把制作包的 `input/cart040` 放进 ComfyUI 的 input 目录，保留子目录名。
2. 复用已选定的 H3 原片时，直接执行对应的 `*-seedvr2.json` 即可。要重拍则先运行 `*-h3.json`，以同一张空手全身画面约束片头和片尾。有些镜头还有演奏姿势或持续动作的参考画面。拍摄时固定镜头、光线和绿幕，给花瓣、长发与道具留边。
3. 有 `holdH3` 的镜头各有一次独立的持续表演。原片保存在 `parts`。根据 `recipes.json` 里的 `insertAt` 取同一姿势作为这段表演的首尾参考，生成后用 `python3 scripts/film/splice.py main.mp4 hold.mp4 FRAME joined.mp4` 嵌回，再做超分。重新拍摄后应重新选取姿势和帧号。
4. 将输入超分图的影片另存为工作区的 `raw/动作ID.mp4`，将 SeedVR2 实际输出放到 `hi/动作ID.mp4`。超分在 2048 方形坐标系中处理，有些镜头跳过了纯色边缘。按配方 `crop` 的前两个坐标 X、Y，在工作区运行 `bash "$REPO/scripts/film/render.sh" 动作ID X Y`。脚本在原坐标恢复透明画布，去绿边，参照源片校色，编码并校验透明通道。拉琴的金色光效单独处理。
5. 逐段检查起势、肢体、道具接触、鞋底、服饰、持续段接缝和回到空手的过程。使用 `inspect_take.py` 生成检查图，人工选择封面和允许提前收势的帧对，写入 `characters/film/cartethyia.json`。重拍或更换超分参数后必须重新检查。随机模型、运行库和硬件不同可能影响结果。
6. 在 Mac 仓库根目录运行 `python3 scripts/film/package.py /path/to/ready`。分发新内容时先提高角色版本，生成新的独立角色包和目录条目。不要覆盖已发布版本的校验值。普通应用构建会校验并使用固定版本的成品包。
7. 用 `scripts/film/audit.py` 检查透明范围、时长、所有首尾组合和提前收势点，配合 `tests/macos-film.sh` 与真实窗口录制复核。附加的数值分析脚本需要 NumPy 与 OpenCV。媒体处理使用 FFmpeg、Apple 编译工具、AVFoundation 和 VideoToolbox，按一次一段预留约 15 GB 临时空间。

## 播放文件

- `films/ID.mov` 为 24 fps、2048 方形的 HEVC 透明原片，支持原生预览与导出。
- `films/ID-small.mov` 为同一条时间轴的 512 方形透明视频，供小尺寸桌面窗口节能播放。
- `films/ID.mp4` 上半部是预乘颜色，下半部是透明度，二者各为 640 方形。浏览器与后续跨平台播放器可使用这条轨道。
- `films/ID.mask` 是逐帧 96 × 96 点击区域，每行 12 字节，从左上开始，最高位在前。取当前实际显示帧的区域。
- `posters/ID.png` 是菜单使用的静态缩略图。

The source timeline uses zero-based frames. A sustain range includes its start and excludes its end. An exit pair names the last displayed frame before a permitted skip and the first frame shown after the skip. Normal playback never takes these shortcuts. For a queued request, follow the outgoing recovery to its neutral endpoint before switching. Refer to the Windows handoff in the repository for playback parity tests.
