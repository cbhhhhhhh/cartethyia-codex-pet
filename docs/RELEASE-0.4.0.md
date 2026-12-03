# Codex Pet Plus 0.4.0 · 卡提的整段动画

这次先更新 Mac 上的卡提希娅。可以先点播「拉一段小提琴」，等她开始拉弓，再点「写下旅途一笔」。卡提会先收琴，再打开手记。连续选了好几个动作时，她会接最后一个。

[观看 Mac 窗口实录](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.0/docs/qa/0.4.0/handoff.mp4) · [工作与审批](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.0/docs/qa/0.4.0/work.mp4) · [入睡和醒来](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.0/docs/qa/0.4.0/sleep.mp4) · [下载整套动作演示](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.0/Cartethyia-0.4.0-preview.mp4) · [验收记录](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.0/docs/QA-0.4.0.md)

## 下载安装

| 系统 | 下载 |
| --- | --- |
| Apple Silicon，macOS 27.2 或更新 | [0.4.0 DMG](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.0/Codex-Pet-Plus-0.4.0-macOS-arm64.dmg) · [SHA-256](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.0/Codex-Pet-Plus-0.4.0-macOS-arm64.dmg.sha256) |
| Windows x64 | 本次尚未提供 Windows 0.4.0 安装包。[上一版 Windows 下载](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.3.0) |

1. 下载 DMG 和校验文件。在下载目录运行 `shasum -a 256 -c Codex-Pet-Plus-0.4.0-macOS-arm64.dmg.sha256`。
2. 退出旧桌宠。打开 DMG，将应用拖入「应用程序」。升级时替换原来的副本，避免同时留下两份。此版使用本地签名，尚未经过 Apple 公证。只在确认来源和校验值后，按需在「隐私与安全性」中允许打开。
3. 首次使用按向导连接本机 Codex。升级会保留当前选择。打开「角色库」选择卡提即可体验新动画。日常使用无需配置视频模型。

## 这一版有哪些变化

- **卡提角色包 2.0.0** 提供 35 段完整影片，其中 12 项可直接点播。其余用于待机、工作、聊天、睡眠和移动等场景。角色库可以逐项预览。保留原来的 10 张对话插画和 16 向注视。
- **动作和收势** 由 MiniMax H3 生成整段画面，使用 SeedVR2 超分到 2048 × 2048，按每秒 24 帧制作透明视频。小提琴沿用已选定的表演。切换时只在选定的相近姿势提前收势，必要时会等几秒。工作、思考、等待审批、审阅、悬提和睡眠各有持续片段。
- **清晰度** 桌面默认使用同源 512 轨道以节省资源。「设置 → 动作」可启用桌面 2K。角色库可直接查看和导出透明 MOV。网页舞台使用单独的 640 轨道。
- **七人菜单** 保留常用操作，点播支持缩略图、随机表演和最近三项。漫游移至「运动」，回中和收起移至「桌面」，打开 Codex、网页舞台、本地接口、重载配置和首次向导移至「高级」。
- **保留旧版** 莉莉及另外五位角色继续使用原来的动作。卡提可在角色库点「使用经典版」恢复之前的点播库。切换动画版本保留人设、设置和聊天。已下架的动作映射在新版中暂用对应状态的默认动作。

[独立角色包与可选制作素材](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/pack-cartethyia-v2.0.0) · [安装、卸载和回滚](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.0/docs/INSTALL-macOS.md) · [Windows 移植说明](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.0/docs/WINDOWS-HANDOFF-0.4.0.md)

## English

**Mac 0.4.0** includes Cartethyia 2.0.0, with 35 complete performances and 12 on-demand choices. The remaining clips cover interactions, work, rest and movement. Six other characters retain their existing artwork and animations. All seven use the shorter menu.

Download the Mac DMG and checksum from the table above. Apple Silicon and macOS 27.2 or later are required. Quit the previous app, verify the checksum, and replace the app in its original Applications folder. This build is ad hoc signed and has no Apple notarization. New users can connect to local Codex in the welcome assistant. Existing users keep their current selection. Open the character library to switch to Cartethyia.

The new performances were generated with MiniMax H3 and restored with SeedVR2. The library can preview and export the transparent 2048 × 2048, 24 fps movies. The desktop uses a lighter 512 track by default. Enable full resolution under Settings → Actions. The browser stage uses a 640 track. Playback needs no generation service.

Try requesting the journal while Cartethyia is playing the violin. The latest request waits for a suitable recovery, which can take a few seconds. Work and sleep can continue in the middle of a performance. To bring back the earlier repertoire, select the classic edition in the library. Both editions share the same preferences and history.

The Windows 0.4.0 installer is pending separate native testing. The Windows link above opens the earlier compatible release.
