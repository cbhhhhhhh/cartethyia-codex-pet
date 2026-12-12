# Codex Pet Plus 0.4.3 · macOS

Apple Silicon（M 系列），macOS 27.2 或更新版本。接收任务提醒需要支持本地插件的 Codex 桌面版。桌面动画可离线使用。本版使用本地 ad hoc 签名，未经 Apple 公证。

## 安装和升级

1. 在 [v0.4.3](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.4.3) 下载 DMG 与同名校验文件，进入下载目录执行 `shasum -a 256 -c Codex-Pet-Plus-0.4.3-macOS-arm64.dmg.sha256`。只安装来源和校验值均可信的文件。
2. 旧用户先退出所有伙伴窗口，备份 `~/Library/Application Support/CodexPetPlus`，保留旧 DMG。打开新映像，把应用拖到原来所在的「应用程序」目录。早期版本可能位于个人目录 `~/Applications`。新用户直接拖入 Applications。避免同时保留两个运行副本。
3. 从安装位置启动。若系统拦截，请先核实来源及摘要，再在「系统设置 → 隐私与安全性」中仅为此应用选择「仍要打开」。首次按向导选择位置和陪伴方式，默认仅工作提醒。点击「连接本机 Codex」，按提示在 Codex 审阅 hooks 并新开一个回合。聊天或碎碎念开启后，内容会发送到所选 Codex 或 API 服务。
4. 打开「角色库」。新装只含卡提 2.2.0 的标准动画。其余六位可离线查看示例，单独下载 2.1.0 标准包后切换。需要 2K 原片或网页舞台时，在对应角色的详情页添加。也可先导入匹配的标准包 `.petpack` 再导入 `.petpart`。不需要模型参与播放。
5. 原先独立安装的官方 0.4.2 整包通过校验后，在本机转换。已启用的高清偏好保留。升级前使用内置卡提高清、网页功能或希望离线保留可选轨道时，请保留旧安装映像。在「角色库 → 更多」选提取轨道，指向挂载的旧应用或匹配的角色目录。资源不全时先用标准版。0.4.3 不再提供经典版。旧角色缺失时可手动补齐，档案不丢失。首次迁移期间请留出约 2 GiB 可用空间，核实新版正常后再决定是否清空废纸篓。
6. 「设置 → 高级」可打开「存储与更新」「数据迁移」「连接诊断」。更新检查通过签名目录和 SHA-256 验证资源，应用安装需手动确认替换。备份为未加密的 `.petbackup`，可能含私人内容，请妥善保管。恢复只写入新档案，待办按需合并。登录凭据、插件授权、动作资源及原始 Codex 会话需在本机另行准备。

## 回退与卸载

回退时先退出并备份最新数据，再将 [0.4.2](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.4.2) 拖回原位置，同时从升级前备份恢复 `characters` 目录。保留近期 `profiles`，覆盖整个备份会使聊天也退回升级前。完整卸载前请另存资料，退出后运行以下命令。默认不变更账户同步的宠物偏好。

```bash
bash "$HOME/Library/Application Support/CodexPetPlus/installer/uninstall.sh" --local-only
```

## English

Apple Silicon and macOS 27.2 or newer are required. Work alerts need Codex Desktop with local plugin support. The app is ad hoc signed and has no Apple notarization.

1. Download the DMG and checksum from the release linked above. Verify with the shasum command in step 1. Quit all pet windows and back up the support folder before upgrading. Keep the previous DMG if you want to reuse optional media offline.
2. Drag the app to Applications, replacing the existing copy in its original folder. Launch the installed copy. If blocked, verify its origin and checksum first, then use Open Anyway in Privacy & Security for this app only. Choose placement and reminder mode, connect Codex and review its hooks. Enabling chat sends prompts to the chosen provider.
3. Cartethyia 2.2.0 is included. Preview the other six characters offline and download their 2.1.0 standard packs individually. Select 2K originals and web tracks separately or import a matching .petpack followed by .petpart files. The library’s More menu can recover tracks from the mounted 0.4.2 app or a matching old folder. Allow around 2 GiB scratch space. Check the new installation before emptying Trash.
4. Settings → Advanced includes storage, updates, backup and diagnostics. Keep unencrypted .petbackup files private. Restores create new profiles, exclude credentials and leave online features off. For rollback, quit, back up your current data and restore the old app and its original characters folder together. Keep recent profiles for newer chats. Back up your data before uninstalling with the local-only command above.
