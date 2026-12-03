# Mac 0.4.0 验收 · Cartethyia 2.0.0

测试设备为 Apple M4，macOS 27.2.1（26B131）。正式安装包使用本地签名，未经过 Apple 公证。本轮没有 Windows 真机结论。

## 先看真实窗口

三个示例使用应用的 Mac 窗口和播放器，开启桌面 2K。测试程序按指定时刻发出点播、睡眠或工作状态请求。ScreenCaptureKit 只录制测试窗口。公开录像为 624 × 624，保留采集到的每帧时间戳。工作示例使用可重复的状态输入。完整分辨率请看[分章演示](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.0/Cartethyia-0.4.0-preview.mp4)或在角色库中打开透明原片。

| 录像 | 可核对的动作 | 请求与画面时间 |
| --- | --- | --- |
| [拉琴中途改写手记](qa/0.4.0/handoff.mp4) | 第 4.63 秒点播写手记，约第 9 秒收琴后接入，最后空手待机 | [记录](qa/0.4.0/handoff.json) |
| [工作、等待审批、完成](qa/0.4.0/work.mp4) | 打字和举纸条分别经历一次循环。收到空闲状态后允许庆祝动作收尾 | [记录](qa/0.4.0/work.json) |
| [睡着和醒来](qa/0.4.0/sleep.mp4) | 入睡，闭眼持续，唤醒后回到待机 | [记录](qa/0.4.0/sleep.json) |

切换允许等到合适的收势。连续请求只接最后一项。实测最长的测试路径还需 168 个时间轴步进，按收势速度 1.2 倍估算约 5.8 秒，另加解码和调度开销。状态数据可以早于画面切换。

## 清晰度和动作衔接

- **素材**　35 段整身动画，12 项可点播，合计 5,924 帧、246.83 秒。MiniMax H3 生成表演，SeedVR2 超分，导出 2048 × 2048 透明 HEVC，24 fps。桌面默认 512，网页舞台 640。10 张插画和 16 向注视保留原画。[角色库截图](qa/0.4.0/movie-library.png) · [章节与起始帧](qa/0.4.0/chapters.json)
- **解码**　逐段解码 35 条 2K 和 35 条 512 透明轨道。每帧兼有透明与不透明像素。跨平台轨道完整读取并验证跳转，共 6,022 次读帧。逐段检查了成片抽帧、差异较大的收势点和实际切换录像。向左陪小车跑时有 6 帧光效延伸到画布边缘，人物完整。
- **接缝**　[画面检查](qa/0.4.0/audit.json)覆盖 1,225 组有向首尾组合。将跨平台轨道合成到相同底色，缩至 128 方形后，最大全图平均绝对差为 1.7252／255。6 个持续片段的循环边界均低于 1.26／255。跨平台轨道内未发现完全相同的相邻帧。全图指标有助于定位异常，仍可能遗漏手指、发丝或道具等局部细节。
- **时序**　对每一对动作分别在 5 个进度点插入连续请求，共 6,125 组，检查最后请求优先、合法收势和有限步内结束。另将每个可能的打断帧与逐帧参考逻辑对照。清单有 92 对可提前收势的位置。这些组合由时间轴测试覆盖，窗口实录另见上表。
- **窗口播放**　两次完整拉琴测试均观察到全部 243 个播放帧号。第一次帧间隔中位数 42.33 ms，P95 为 44.82 ms，最长 69.20 ms。第二次分别为 42.25、45.19、51.81 ms。数值反映原生窗口播放时钟，不能保证其他机器在任意负载下帧间隔完全相同。

## 功能、安装与回退

| 检查 | 结果 |
| --- | --- |
| Python 回归 | 62 项通过，含主回合归属、角色隔离、角色包和播放清单校验 |
| [原生交互](qa/0.4.0/host.json) | 49 项通过，含菜单、注视、工作状态、睡眠、双窗、隐藏暂停解码、清晰度与兼容 |
| [移动](qa/0.4.0/travel.json) | 实测左右移动距离和步幅，墙面转向、落地反弹、空中停驻通过 |
| [角色库](qa/0.4.0/library.json) | 75 项通过，含七角色、本地导入、角色切换、经典版和向导 |
| 网页舞台 | [新播放器 6 项](qa/0.4.0/browser-film.json)和[原有功能 13 项](qa/0.4.0/browser.json)通过 |
| [DMG 升降级](qa/0.4.0/upgrade.json) | 19 项通过。在隔离用户目录运行 0.3.2 → 0.4.0 → 0.3.2 → 0.4.0，再卸载。核对设置、映射、记忆、聊天、插件备份及无关宠物 |
| 发布材料 | 校验 DMG、角色包、35 章预览、制作包及各自 SHA-256。制作包内部 132 个文件校验通过，75 份生成图使用的输入均在包内 |

从 Git 暂存内容单独解出一份源码，只放入固定版本的角色包和 Python 运行时缓存，重新构建并再跑 62 项测试，全部通过。正式 DMG 使用一小时验收的原始构建。发布源码在打包后清理了文件末尾空行，补充了测试录像和文档。重新构建的资源与 DMG 相比仅两个文本文件少了末尾空行。

## 一小时运行

两组进程同时运行。安装版沿用升级前选中的角色。另一个隔离档案启动同一签名构建的卡提，用默认 512 轨道在屏幕上待机。两组数据分别计算，每组都包含图形进程与本地事件进程。

| 项目 | 实测 |
| --- | --- |
| [正式 DMG 安装版](qa/0.4.0/installed.json) | 连续 3600.06 秒，121 个采样点。两进程身份全程一致 |
| 常驻内存 | 预热后首尾十分钟 RSS 中位数分别为 146.88 和 97.31 MiB。预热后采样峰值 192.59 MiB |
| [进程检查](qa/0.4.0/stability.json) | 起止两次 Apple leaks 检查均报告两个安装版进程 0 个泄漏。该结果仅覆盖本次观测 |
| 本机 Codex CLI | 开始、每隔约 15 分钟及结束时共 5 次，均通过。耗时中位数 1.86 秒。使用真实 CLI 与隔离的本机模拟响应，不测云端速度 |
| [卡提可见待机](qa/0.4.0/visible.json) | 连续 3600.10 秒，120 次采样均有可见窗口。按进程累计 CPU 时间计算，平均 1.717%（一核为 100%），合计 RSS 采样峰值 116.52 MiB |

待机测试关闭随机点播、主动发言、聊天和通知，保留自然呼吸。它衡量的是小尺寸窗口安静待机的开销。持续播放 2K、开多个窗口或频繁对话时开销会变化。公开报告省略了本机任务状态。

## 如何复测

在 Apple Silicon Mac 上安装 Xcode 命令行工具、Python、FFmpeg。素材分析需要 NumPy 与 OpenCV。网页测试还需要本机 Google Chrome 和 Node.js。请在仓库根目录执行。窗口用例需要可见的图形会话，录像只取测试程序自己的窗口。

```sh
bash scripts/build.sh
python3 -B -m unittest discover -s tests -v
bash tests/macos-film.sh
out="$(mktemp -d)"
export PET_PLUS_HOME="$PWD/.build/film-test/home" CODEX_HOME="$PWD/.build/film-test/codex"
check="$PWD/.build/film-test/check"
"$check" host "$out/host"
"$check" travel "$out/travel.json"
"$check" record "$out/handoff.mp4"
"$check" record-work "$out/work.mp4"
"$check" record-sleep "$out/sleep.mp4"
pack="$PWD/.build/Codex Pet Plus.app/Contents/Resources/pets/cartethyia"
swiftc -O scripts/film/movie.swift -o "$out/movie"
python3 -B scripts/film/audit.py "$pack" "$out/audit.json" --decoder "$out/movie"
python3 -B tests/film/browser.py "$pack"
python3 -B tests/browser.py
python3 -B tests/macos-visible-idle.py "$PWD/.build/Codex Pet Plus.app" "$out/visible.json" --seconds 3600
```

[安装与回滚](INSTALL-macOS.md) · [制作说明](../scripts/film/README.md) · [Windows 移植任务](WINDOWS-HANDOFF-0.4.0.md)
