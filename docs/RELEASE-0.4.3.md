# Codex Pet Plus 0.4.3 · 轻量安装，按需添加角色

**Mac · Apple Silicon · macOS 27.2 起**　[下载 DMG，103.2 MiB](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.3/Codex-Pet-Plus-0.4.3-macOS-arm64.dmg) · [SHA-256](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.3/Codex-Pet-Plus-0.4.3-macOS-arm64.dmg.sha256)

**Windows x64 · Windows 10 1809 起、Windows 11**　[下载安装程序，224.1 MiB](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.3/Codex-Pet-Plus-0.4.3-Windows-x64-Setup.exe) · [SHA-256](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.3/Codex-Pet-Plus-0.4.3-Windows-x64-Setup.exe.sha256)

## Windows 0.4.3 补发

1. 退出所有桌宠窗口，先备份资料与旧安装。核对 SHA-256 后双击 EXE，用同一账户安装到原目录。保留人设、聊天、记忆、待办和设置。可从 Windows「设置 → 应用 → 安装的应用」卸载。EXE 没有 Authenticode 签名，应用更新和角色目录由独立的 Windows RSA 密钥签名。
2. 标准包随附卡提，另六位可先离线预览。网页舞台复用 H.264 标准轨。便携 2K 用于桌面播放，透明 MOV 供单独导出。[Windows 安装与回退](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/main/docs/WINDOWS.md) · [角色下载与校验](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/main/docs/CHARACTER-PACKS.md#windows-043)
3. 原标签保留在 [Mac 发布提交](https://github.com/cbhhhhhhh/cartethyia-codex-pet/commit/2f46c42b8fe262dfa69dbe8fb0de60b8416bf97e)。Windows 使用后续的[构建源码 `cff1f8b7bb88c941ab23dc9a75ac227fcbe17a22`](https://github.com/cbhhhhhhh/cartethyia-codex-pet/tree/cff1f8b7bb88c941ab23dc9a75ac227fcbe17a22)。[Windows 真机验收与一小时记录](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/main/docs/QA-WINDOWS-0.4.3.md)

安装程序 SHA-256 为 `229c59fa80d66bebd0e88bc91cf51e1dd30fa3b35e016ed9a32221a140c35e11`。

## 这次有什么变化

- **下载量减少约 87%**。DMG 从 799.2 MiB 缩到 103.2 MiB。首次启动就能离线点播卡提，其余六位可先看演示，再选择安装。
- **每位伙伴一套现行动作**。保留七位角色共 357 段完整动画，包含点播、表情、工作动作和动态注视。标准版与高清版共享原来的帧序和交接点。新版官方包已移除经典动画。
- **按角色管理画质**。从角色库添加或移除 2K 透明原片、网页舞台。支持暂停、继续、取消，目录有独立签名。下载后校验内容，角色升级前试读实际视频帧。
- **设置 → 高级**。在「存储与更新」查占用和版本，在「数据迁移」备份到本地，在「连接诊断」检查事件、插件以及通知授权。备份文件未加密，恢复到新档案，聊天通道需重新确认。

[角色库实拍](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.3/docs/qa/0.4.3/library.png) · [可选画质](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.3/docs/qa/0.4.3/tracks.png) · [迁移](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.3/docs/qa/0.4.3/transfer.png)

## 安装及从 0.4.2 升级

1. 在同一目录下载 DMG 和 .sha256 文件，执行 `shasum -a 256 -c Codex-Pet-Plus-0.4.3-macOS-arm64.dmg.sha256`。
2. 退出旧桌宠，备份 `~/Library/Application Support/CodexPetPlus`，保留旧 DMG。将新版拖入「应用程序」，覆盖升级请替换原位置的副本。采用本地 ad hoc 签名，未经 Apple 公证。首次打开可能需要在系统设置中单独确认。
3. 原有官方角色整包校验通过后在本机迁移。想要离线保留卡提高清或网页资源，可从「角色库 → 更多」提取旧应用的对应轨道。确认新版正常后再清空废纸篓。下载单独的角色附件时请核对应用和角色版本。

[安装、回退及卸载](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.3/docs/INSTALL-macOS.md) · [独立角色包](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.3/docs/CHARACTER-PACKS.md) · [Mac 验收与限制](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.4.3/docs/QA-0.4.3.md)

## English

The Mac DMG is now 103.2 MiB. Start with Cartethyia offline and preview the other six companions before downloading. Standard packs keep all 357 current animations across seven characters. Add 2K originals or web tracks per character. Settings → Advanced includes resumable downloads, update checks, local profile backup and connection diagnostics.

Verify the checksum, quit all pet windows and back up the support folder. Replace the old app in place. Keep the previous DMG to recover optional media offline. This build is ad hoc signed and has no Apple notarization. Backups are unencrypted. Restore into a new profile, then reconfigure online providers locally.

**Windows x64**　Verify the checksum above. Quit the app, back up your profiles and run the unsigned EXE in the same folder as 0.4.2. Remove it through Settings → Apps → Installed apps. The web stage shares the standard H.264 track. Portable 2K playback and original MOV export are separate options. The tag stays on the Mac release commit. See the Windows source and acceptance links above.
