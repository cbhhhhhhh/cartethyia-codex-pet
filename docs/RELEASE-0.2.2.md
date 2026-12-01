# 卡提希娅 Codex 桌宠 v0.2.2 · macOS / Windows

### 中文

- **卡提可以在 Codex 窗口里玩了。** 慢拖后松手可停在窗口中间，快速画圈、甩动或拉弹弓会在四壁反弹。快速撞击会触发一次反应。调整 Codex 窗口大小后保留相对位置。「两个位置」各自记住落点。「关闭」与收起快捷键共用状态，再次唤醒会回到原来的模式。
- **109 段点播动作重新编排。** 行礼约 2 秒，小提琴演奏 15.5 秒。角色以待机的站立比例和脚底线对齐，基础画面采用按需加载的 Retina 图块，动作单元提升到 288 × 312。32 个动作有专属台词，其中 14 个还配置了场景插画。[同尺寸对比图](qa/0.2.2/art-comparison.webp)
- **聊天、碎碎念和工作有各自的选图时机。** 普通聊天由模型按语境选择动作与配图，可以只说话或只做动作。启用碎碎念配图时先抽图，再结合人设为这张图说一句。工作气泡展示实际工具或计划进度，发言结束后继续当前工作动作。等待审批时动作轮换，子任务和未收尾的目标回合会与主任务完成分别处理。[行为细则与 dsh-pet 源码对照](BEHAVIOR-0.2.2.md)
- **设置与全屏。** 可在「设置 → 聊天」用 ⌘V 粘贴多行人设，也可分别开启聊天选图、碎碎念配图和聊天动作。其他应用全屏时的隐藏检测现会检查窗口层级、前景辅助窗口及系统全屏状态。实际覆盖的系统场景见验收记录。[Mac 验收记录](QA-0.2.2.md)

适用于 **Apple Silicon、macOS 27.2 或更新版本**。从本 Release 的 Assets 下载 `Cartethyia-Codex-Pet-macOS-arm64.zip` 和 `SHA256SUMS`，在下载目录运行 `shasum -a 256 -c SHA256SUMS`，解压后双击 **安装.command**。覆盖升级保留人设、历史、待办和模型配置。Windows x64 0.2.2 已通过真机验收。[Mac 安装说明](INSTALL-macOS.md) · [Windows x64 0.2.2](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.2.2/Cartethyia-0.2.2-Windows-x64-Setup.exe) · [Windows 真机验收](QA-WINDOWS-0.2.2.md)

### English

- **Window-bound physics.** Drag and park the pet inside the foreground Codex window. A quick circle, flick or slingshot makes her bounce off its edges. Fast impacts trigger a reaction. Each view remembers its own position. Off and the visibility shortcut restore the previous display mode.
- **109 retimed animations.** A curtsy takes about two seconds and the violin performance lasts 15.5 seconds. The base and action poses share a standing scale and foot line. Retina base tiles load on demand. Action frames measure 288 × 312 pixels. There are 32 actions with their own lines and 14 with matching illustrations.
- **Contextual speech and work.** Chat can choose an illustration, perform an action, or reply with text. Chatter first chooses a picture and then writes a line to match it. Work captions follow real tools and plan steps. Speech gives way to the current work animation when it finishes. Approval waits can cycle through several poses.
- **Settings and fullscreen handling.** Paste a multiline persona with Command-V. Chat illustrations, chatter illustrations and chat actions have separate switches. Fullscreen detection checks additional foreground windows and system presentation state.

**Apple Silicon, macOS 27.2 or later.** Download the Mac ZIP and `SHA256SUMS` from Assets, run `shasum -a 256 -c SHA256SUMS`, unpack the ZIP and open **安装.command**. Windows x64 0.2.2 is available from the same release. [Mac QA](QA-0.2.2.md) · [Windows x64 0.2.2](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.2.2/Cartethyia-0.2.2-Windows-x64-Setup.exe)

<!-- measured-start -->

### Mac 真机验收 · Mac acceptance

主实例连续 3600.06 秒，5 次 Codex 请求通过。独立随机动作档案连续 3600.06 秒，平均 CPU 1.880%，峰值 RSS 163.52 MiB。本次已实测真实无边框窗口的全屏几何。测试期间 Mac 锁屏，其他应用通过绿色按钮进入独立全屏空间后的隐藏和恢复仍待解锁复验。 [验收数据](QA-0.2.2.md)

The installed companion ran for 3600.06 seconds and passed all five local Codex checks. A separate session with random animations averaged 1.880% CPU and peaked at 163.52 MiB RSS over 3600.06 seconds. Real borderless-window geometry passed. The Mac was locked during acceptance, so switching another app into and out of a native fullscreen Space still needs an unlocked-desktop check. [Acceptance report](QA-0.2.2.md)

<!-- measured-end -->

## Windows x64

Windows 10 1809（build 17763）及以上或 Windows 11 x64。双击安装程序即可安装至当前账户；0.2.1 用户可直接覆盖升级。再次从开始菜单打开进入设置。卸载入口为 Windows「设置 → 应用 → 安装的应用」。本机覆盖、回退、再升级和独立档案的卸载恢复均已验证。日常人设、聊天、记忆、待办及其他 Codex 配置会保留。

[Windows 安装包](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.2.2/Cartethyia-0.2.2-Windows-x64-Setup.exe) · [SHA-256](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.2.2/SHA256SUMS-Windows.txt) · [Windows 真机验收](QA-WINDOWS-0.2.2.md) · [Windows 构建源码](https://github.com/cbhhhhhhh/cartethyia-codex-pet/tree/d64f21747e0189b8fa5a14c98f9e6015cab601f4)
