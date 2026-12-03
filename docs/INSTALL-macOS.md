# Codex Pet Plus for macOS

需要 Apple Silicon（M 系列）、macOS 27.2 或更新版本，以及支持本地插件的 Codex 桌面应用。

1. 下载 macOS arm64 的 DMG 及同名 `.sha256`。在下载目录执行 `shasum -a 256 -c Codex-Pet-Plus-0.3.2-macOS-arm64.dmg.sha256`。
2. 打开磁盘映像，将 **Codex Pet Plus.app** 拖到 **Applications**。覆盖升级时，先退出旧桌宠，再用新版替换 **原来同一位置** 的应用。早期安装器默认放在个人主目录的「应用程序」中。
3. 从应用程序打开，先选角色和摆放位置，点「下一步」后选择陪伴方式，再点 **连接本机 Codex**。若 Codex 提示审阅 hooks，在 Codex 的设置中确认，然后开启一个新回合。桌宠使用本地签名。若 macOS 阻止首次打开，在核对校验值后，到「系统设置 → 隐私与安全性」对这个应用使用「仍要打开」。
4. 在桌宠右键或菜单栏进 **角色库**，预览动作、切换角色、导入 `.petpack` 或检查该角色的更新。点击「仅工作提醒」模式下的设置可按需开启 Codex 账户或 API。API 密钥存入钥匙串或由指定环境变量提供。
5. 旧版档案在首次读取时迁入卡提的角色目录。旧模型可在「设置 → 模型」查看容量并手动移入废纸篓。聊天中途切换角色会中断当前回复。角色更新保留用户填写的人设和历史。
6. **完全卸载**会删除角色设置和记忆。若要保留，先退出应用并复制整个 `~/Library/Application Support/CodexPetPlus`。执行 `bash "$HOME/Library/Application Support/CodexPetPlus/installer/uninstall.sh" --local-only` 卸载本机插件与应用。需要恢复以前明确同步过的 Codex 宠物偏好时，去掉 `--local-only`。

在宠物右键菜单或菜单栏打开「角色库」。卡提和莉莉随应用安装。在「可下载」中选中角色，点「下载角色包」，完成后可以先预览点播动作，再点「切换到」。下次启动可以离线使用已安装的角色。

## English

Requires Apple Silicon, macOS 27.2 or newer, and Codex Desktop with local plugin support. Verify the DMG against its SHA-256 file, drag the app to Applications, then launch the installed copy. On upgrade, quit the old pet and replace the copy in its original Applications folder. In the welcome window choose a character and placement. On the second screen choose reminder/chat mode, then select **Connect local Codex**. Review the pet hooks in Codex if prompted. This release is locally signed. If macOS blocks the verified application, use **Open Anyway** in Privacy & Security. The character library is available in the pet and menu-bar menus. To uninstall, back up your support directory if you want to keep your memories, then run the command above.

In the character library, select one of the five downloadable characters, choose **下载角色包** (Download pack), preview an action, then choose **切换到** (Switch to). Installed packs work offline. Each character retains its own chat history and persona.

已安装的按需角色可在「角色库 → 检查更新」更新，各自的聊天、记忆和人设保存在用户档案中。0.3.2 对应卡提希娅／莉莉 1.2.0，其余五位 1.1.0。

For an existing optional character, open its card in the character library and choose **检查更新** (Check for updates). In macOS 0.3.2 the bundled character packs are at 1.2.0 and the five downloadable packs are at 1.1.0.
