# Windows 先升级到 0.4.2

以下内容可以直接发给 Windows 主机上的 Codex。

```text
你正在我的 Windows 主机上操作 Codex Pet Plus。先把日常安装安全升级到已发布的 Windows x64 0.4.2，用它作为后续升级基线。只操作此 Windows 主机。仓库是 https://github.com/cbhhhhhhh/cartethyia-codex-pet 。

1. 查明当前安装、运行中的进程、角色包、档案和项目工作区。如果已经是 0.4.2，验证健康状态即可。如果是更新的版本则不要降级。保护现有 Git 改动，不重置工作区，不改 Codex 或 ChatGPT 安装文件。
2. 直接从 https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.4.2 获取 Codex-Pet-Plus-0.4.2-Windows-x64-Setup.exe 和同名 .sha256。不要拿较新的 Mac 标签或仓库 HEAD 代替 Windows 安装包。使用 PowerShell Get-FileHash -Algorithm SHA256 核验。实际安装器应为 856945782 字节，SHA-256 必须同时匹配校验文件与 cb5188db736b4b78eb04e02831e3e058b2faad4203fa06c029dd25f63fc7a58a。安装器无 Authenticode 签名，校验失败立即停止，不关闭系统防护。
3. 先退出旧桌宠并在本机备份安装目录、所有档案、配置、角色、聊天、记忆、待办数据库和 Codex 配置。使用原用户和原目录覆盖安装，支持从 0.3.0 直接升级，不先卸载。按仓库 docs/WINDOWS.md 和 docs/QA-WINDOWS-0.4.2.md 验证。只保留我主动选装的角色，不替我下载其他角色和 2K。缺失角色时保留原资料和选择。
4. 启动核实版本、开始菜单、托盘、点播、拖拽、切角色、真实工作状态、主任务与子智能体事件归属、异常后返回待机。验证重启保留设置，逐项比对升级前后的历史、记忆和待办。只用隔离副本测试卸载。若升级失败，恢复原日常应用和资料，报告具体原因。不要提交或发布任何 GitHub 内容，不把个人聊天、配置或密钥发到外部。
5. 把本机最终版本、安装位置、校验值、备份位置、测试结果和未测项发给我。此任务只到 Windows 0.4.2。
```
