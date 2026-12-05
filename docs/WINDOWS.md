# Codex Pet Plus 0.4.2 · Windows

适用于 Windows 10 1809 或更新版本的 x64 桌面，包括 Windows 11。标准影片和可选高清影片使用系统 Media Foundation 的 H.264 解码器。Windows N 版需要安装微软的 Media Feature Pack。无需独立显卡、HEVC 扩展或 Apple 软件。当前安装器未作 Authenticode 签名。

## 安装与覆盖升级

从本项目现有的 [v0.4.2 发行页](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.4.2) 获取 Windows x64 安装器与同名 `.exe.sha256`。在下载目录用 PowerShell 比对文件摘要，两个值应相同。

```powershell
(Get-FileHash .\Codex-Pet-Plus-0.4.2-Windows-x64-Setup.exe -Algorithm SHA256).Hash
Get-Content .\Codex-Pet-Plus-0.4.2-Windows-x64-Setup.exe.sha256
```

双击 EXE，以平日使用 Codex 的同一 Windows 用户安装。已装 0.3.0 可以直接覆盖。首次向导可以选择只接收工作提醒，也可配置 Codex 账户或兼容 API。开始菜单再次打开应用会显示设置。托盘保留唤醒、收起、静音与退出。

## 角色、画质与操作

安装包内置卡提希娅 2.1.0。莉莉、弗洛洛、菲比、达妮娅、守岸人和西格莉卡各为 2.0.0。在「角色库」可看到每份下载的大小，也可导入已下载的 `.petpack`。每位角色拥有 35 段整身影片及 16 段动态注视，其中 12 项可以点播。桌面与 Codex 窗口显示同一动作。单击身体进入对话，双击或右键打开菜单。慢拖可以停在半空，快速画圈松手会甩出并反弹。

角色库提供动作预览、经典版切换、版本检查和透明 2K MOV 原片保存。默认播放 640 方形的透明合成画面。按角色获取 2K 高清资源后可单独预览，在「设置 → 动作」启用桌面高清播放。高清资源与原片各有用途。下载失败时仍可播放标准版。切换经典版保留角色身份、旧动作映射和独立对话。

若覆盖升级前使用的是旧安装器随附的莉莉，新版先显示卡提并保留莉莉的选择、人设和记忆。在角色库下载或导入莉莉即可恢复，也可明确选择继续使用卡提。已自行安装的角色会继续出现在角色库。

## 连接与隐私

工作事件通过当前用户的本机命名管道传给 GUI。应用合并 hook 与只读的本地 Codex 会话记录。没有可靠记录时显示空闲或未知。账户额度、线程跳转和用量明细取决于 Codex 所提供的字段。

工作提醒可离线使用。启用聊天或碎碎念后，所选服务会收到当前角色的人设和选用的上下文。API 密钥由 Windows 凭据管理器或环境变量提供。天气默认关闭。在「高级」手动打开浏览器舞台才会启动仅绑定环回地址的接口。带令牌的舞台链接可以控制当前伙伴，请勿转发。关闭本地接口会撤销该链接。

## 回退和卸载

默认程序目录为 `%LOCALAPPDATA%\Programs\CartethyiaPet`，个人资料在 `%LOCALAPPDATA%\CartethyiaPet`。请在备份个人资料后，使用同一用户运行[原 0.3.0 安装器](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.3.0/Codex-Pet-Plus-0.3.0-Windows-x64-Setup.exe)回退。旧程序不支持影片角色。再覆盖安装 0.4.2 即可继续使用新版资料。

从 Windows「设置 → 应用 → 安装的应用」或开始菜单的卸载入口移除程序。卸载只撤销本项目登记的插件，用户后来增加的 Codex 配置、角色资料、待办与备份会保留。
