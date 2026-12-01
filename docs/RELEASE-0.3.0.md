# Codex Pet Plus 0.3.0 · macOS

卡提希娅和莉莉可以住进同一个应用。卡提会提裙行骑士礼，莉莉会捧起白百合行花礼。选中角色库里的动作即可预览，点「切换到」才会改变桌面伙伴。

| | 卡提希娅 Cartethyia | 莉莉 Lily |
| --- | --- | --- |
| 角色包版本 | 1.0.0 | 1.0.0 |
| 独立点播动作 | 109 | 109 |
| 对话插画 | 10 | 10 |
| 基础动画 / 注视方向 | 9 / 16 | 9 / 16 |

- **角色库**支持本地导入、独立动作预览、角色版本检查与单独更新。正在执行的 Codex 回合在角色切换后继续跟踪。
- **聊天、人设与记忆**按档案、角色分别保存。切换时取消正在输出的回复。从 0.2.2 升级后，旧聊天、图片、自定义人设和近期记忆归入卡提档案。
- **模型来源**支持 Codex 账户和兼容 API。新装默认仅工作提醒，旧版本地模型档案在用户选择服务前也仅工作提醒。旧权重可以在「设置 → 模型」查看容量并手动移入废纸篓。
- **首次运行**可选择角色、桌宠摆放位置及聊天方式，随后由向导注册本机 Codex 插件。应用采用本地签名。
- **Windows** 当前可用版本为 [0.2.2](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.2.2)。Windows 0.3.0 的真机移植与验收说明见 [Windows 交接提示词](WINDOWS-HANDOFF-0.3.0.md)。

## Mac 安装

需要 Apple Silicon 和 macOS 27.2 或更新版本。下载 DMG 与同名 SHA-256 文件，核对后把应用拖入「应用程序」，再从那里打开。升级时退出旧桌宠，覆盖原安装位置。浏览器下载的本地签名应用可能需要在「系统设置 → 隐私与安全性 → 仍要打开」确认一次。[安装与卸载](INSTALL-macOS.md) · [验收记录](QA-0.3.0.md)

## English

The Mac release includes two independently versioned characters. Each ships with 109 distinct action animations, ten conversation illustrations, nine base states and sixteen gaze directions. Lily’s flower craft, perfume mixing and work scenes have their own movement, dialogue and artwork. Preview a character in the library before switching. The app keeps personas, chat histories and memory separate. The work monitor continues following the same root Codex turn.

Import a local `.petpack` or check an individual character for updates from the library. Updates retain user settings and memories. New installations start in reminder-only mode. To enable chat, choose your Codex account or a compatible API. Old local-model profiles retain their data and require an explicit provider choice. Old weights can be moved to Trash from Model Settings.

Download the Apple Silicon DMG and its SHA-256 file. Quit any older copy, replace it in its original Applications folder, then launch the installed app and complete the local plugin setup. This build is ad-hoc signed. It requires macOS 27.2 or later. The current Windows installer remains available in the 0.2.2 release.
