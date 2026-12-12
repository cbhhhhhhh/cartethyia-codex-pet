# Codex Pet Plus 0.7.0 · macOS

适用于 Apple Silicon（M 系列）与 macOS 27.2 或更新版本。首次连接需要支持本地插件的 Codex。应用使用本地 ad hoc 签名，未经 Apple 公证。应用、Codex 插件和角色资源分别更新。

## 安装与升级

1. 从 [v0.7.0](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.7.0) 下载 DMG 和同名 .sha256 文件，在下载目录运行下方校验命令。若校验失败，停止安装，重新下载。
2. 从 0.4.3 升级时，退出所有桌宠实例，保留原 DMG，把 `~/Library/Application Support/CodexPetPlus` 整个复制到安全位置。该目录可能含私人对话、待办和模型设置。应用内导出的 .petbackup 不含角色影片，无法代替资源回退副本。
3. 打开映像，把应用拖入「应用程序」。升级时替换原位置的应用，早期版本可能在个人目录 `~/Applications`。弹出映像，从安装位置启动。遇到系统拦截时，确认来源和校验值可信后，在「系统设置 → 隐私与安全性」中仅为本应用选择「仍要打开」。
4. 新用户按向导选择位置和陪伴方式，默认仅工作提醒。「连接本机 Codex」会注册本地插件，必要时先备份 Codex 配置。按 Codex 的提示审阅 hooks，再开启一个新回合。已有连接通常沿用原路径。要重新连接，从设置打开向导。
5. 初装包含卡提 2.3.0 标准影片。其他六位可以在「角色库」预览和分别下载 2.2.0 标准包。升级后原有选装角色仍可用，点各自的「更新至」后才有新互动。高清与网页轨道需匹配新版，按需重新下载。先更新标准包，再添加同版高清或网页组件。
6. 「数据与更新」提供存储管理、档案备份和连接诊断。备份未加密，恢复时创建新档案。请重新配置凭据和远程主机授权。默认不会远程监控，也不会为用量页连接外部统计服务。

```bash
shasum -a 256 -c Codex-Pet-Plus-0.7.0-macOS-arm64.dmg.sha256
```

## 回退与卸载

回退前退出应用并另存最新资料。把 [0.4.3](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.4.3) 的应用和升级前的 `characters` 目录一起恢复到原位置。0.4.3 不识别新版日记和部分新设置，保留最新副本以便以后升级。整目录还原会让聊天、待办和设置回到备份时刻。

**完整卸载会删除本机桌宠档案**。先导出需要保留的内容，确认备份，再退出所有窗口并执行下方命令。此命令只处理本地文件和插件，保留账户同步的内置宠物偏好。

```bash
bash "$HOME/Library/Application Support/CodexPetPlus/installer/uninstall.sh" --local-only
```

## English

Apple Silicon and macOS 27.2+ are required. Install a plugin-capable Codex to receive work events. The app is ad hoc signed and has no Apple notarization.

1. Download the DMG and its SHA-256 file from [v0.7.0](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.7.0). Verify the checksum using the first command above. Stop if it fails.
2. Quit every pet window. Keep your previous installer and a private copy of `~/Library/Application Support/CodexPetPlus` before upgrading. A .petbackup export excludes movie packs.
3. Drag the app to Applications or replace your existing copy in its original location, including `~/Applications` if applicable. Eject the image and open the installed copy. Only approve an exception for this app in Privacy & Security if you trust the source and checksum.
4. Select a position and a mode, connect the local Codex plugin, review its hooks if requested and start a new turn. Chat and model whispers send context to your selected Codex or API provider. Offline character lines need no model.
5. Cartethyia 2.3.0 Standard is included. Preview or update other roles individually in Characters. Get each matching 2.2.0 standard pack first, followed by any desired HD or web parts. Earlier optional roles keep working offline with their earlier repertoire.
6. To roll back, quit and save your latest data separately. Restore the previous DMG and pre-upgrade characters directory together. Restoring the entire backup also rewinds history. To uninstall, back up first, quit and use the second command above. It removes local data and plugin files without changing the account pet selection.

[使用指南](GUIDE-macOS.md) · [Usage & privacy](USAGE-0.7.0.md) · [QA](QA-0.7.0.md)
