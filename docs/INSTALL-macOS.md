# Codex Pet Plus for macOS

**0.4.2** 内置卡提 2.1.0。莉莉、弗洛洛、菲比、达妮娅、守岸人和西格莉卡可按需下载。每一包都包含经典版，安装后可以离线切换。播放动画无需模型或服务器。

**Version 0.4.2** includes Cartethyia 2.1.0. Download any of the other six characters from the library. Every pack includes the classic edition. All animations play locally.

升级前建议在退出应用后备份 `~/Library/Application Support/CodexPetPlus`。旧版若使用的是随应用安装的莉莉，新版会先显示卡提。打开「角色库 → 莉莉」下载或导入莉莉即可恢复。原有记忆和聊天仍属于莉莉。已独立安装的其他旧角色仍可使用，点「检查角色更新」可升级。

Before upgrading, quit and back up `~/Library/Application Support/CodexPetPlus`. If you used the bundled Lily, the new app temporarily displays Cartethyia. Download or import Lily from her card to resume with her existing history. Independently installed packs remain available until you update them.

需要 Apple Silicon（M 系列）、macOS 27.2 或更新版本，以及支持本地插件的 Codex 桌面应用。

1. 下载 macOS arm64 的 DMG 及同名 `.sha256`。在下载目录执行 `shasum -a 256 -c Codex-Pet-Plus-0.4.2-macOS-arm64.dmg.sha256`。
2. 打开磁盘映像，将 **Codex Pet Plus.app** 拖到 **Applications**。覆盖升级时，先退出旧桌宠，再用新版替换 **原来同一位置** 的应用。早期安装器默认放在个人主目录的「应用程序」中。
3. 从应用程序打开，先选角色和摆放位置，点「下一步」后选择陪伴方式，再点 **连接本机 Codex**。若 Codex 提示审阅 hooks，在 Codex 的设置中确认，然后开启一个新回合。桌宠使用本地签名。若 macOS 阻止首次打开，在核对校验值后，到「系统设置 → 隐私与安全性」对这个应用使用「仍要打开」。
4. 在桌宠右键或菜单栏进 **角色库**，预览动作、切换角色、导入 `.petpack` 或检查该角色的更新。点击「仅工作提醒」模式下的设置可按需开启 Codex 账户或 API。API 密钥存入钥匙串或由指定环境变量提供。
5. 旧版档案在首次读取时迁入卡提的角色目录。旧模型可在「设置 → 模型」查看容量并手动移入废纸篓。聊天中途切换角色会中断当前回复。角色更新保留用户填写的人设和历史。
6. **完全卸载**会删除角色设置和记忆。若要保留，先退出应用并复制整个 `~/Library/Application Support/CodexPetPlus`。执行 `bash "$HOME/Library/Application Support/CodexPetPlus/installer/uninstall.sh" --local-only` 卸载本机插件与应用。需要恢复以前明确同步过的 Codex 宠物偏好时，去掉 `--local-only`。

在宠物右键菜单或菜单栏打开「角色库」。卡提随应用安装。在「可下载」中选中角色，点「下载角色包」，完成后可以先预览点播动作，再点「切换到」。下次启动可以离线使用已安装的角色。

## 回到旧版

只想找回原来的点播动作时，在「角色库」选中已更新的伙伴，点「使用经典版」。随时可点「切回新版」。两套动画沿用同一份人设、聊天和设置。

如需回退整个应用，先退出并另存当前用户目录。用 [0.4.0 的 Mac 安装包](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.4.0) 替换同一位置的应用。若也要恢复旧角色包，请把升级前备份中的 `characters` 安装目录放回原处，保留当前的 `profiles`。需要完整回到升级前时，可以恢复整个旧备份，但升级之后新增的聊天只存在于较新的备份中。

## English

Requires Apple Silicon, macOS 27.2 or newer, and Codex Desktop with local plugin support. Verify the DMG against its SHA-256 file, drag the app to Applications, then launch the installed copy. On upgrade, quit the old pet and replace the copy in its original Applications folder. In the welcome window choose a character and placement. On the second screen choose reminder/chat mode, then select **Connect local Codex**. Review the pet hooks in Codex if prompted. This release is locally signed. If macOS blocks the verified application, use **Open Anyway** in Privacy & Security. The character library is available in the pet and menu-bar menus. To uninstall, back up your support directory if you want to keep your memories, then run the command above.

In the library, select a downloadable character and choose **下载角色包**. Preview an action, then choose **切换到**. For an installed pack, choose **检查角色更新**. The current macOS catalog offers Cartethyia 2.1.0 and six 2.0.0 packs.

Choose **使用经典版** for the older actions or **切回新版** for the new ones. To revert the entire app, quit, keep a separate copy of your current data and replace the app in place with the [0.4.0 Mac build](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.4.0). Restore the earlier backup’s top-level `characters` directory if you also want to roll back installed packs. Keep `profiles` for your recent chats. Restoring the entire old backup will also roll back those chats.
