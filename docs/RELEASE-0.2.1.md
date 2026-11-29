# 卡提希娅 Codex 桌宠 0.2.1

## 桌面与配图

- 点播动作进入和结束时，用约 180 毫秒淡出上一幅画面。Mac 遵循系统的「减少动态效果」设置。
- 右键卡提，打开「配图」，把鼠标移到某一项即可看大图。离开菜单会收起预览。点击才会尝试生成与配图相关的回复。
- 设置中可选「仅桌面」「仅 Codex 窗口」「两个位置」。Codex 视图跟随前台 Codex 窗口，切换到其他应用或最小化 Codex 时收起。双位置共用同一份聊天、工作事件和用量。桌面视图可在其他应用全屏时自动隐藏，并在退出全屏后恢复。
- 大小、重力、弹性、地面摩擦和甩出力度可用数字编辑。聊天设置把「地名，天气」放入可编辑的禁用词。删除一个类别即可解除对应过滤，也可清空，另有人设明确要求时继续遵循人设。

## 任务费用与每日提醒

右键「当前任务用量」，可查看主回合及已关联子会话的 API 等值美元估算。输入分为普通和缓存两部分，输出已含推理 token。按请求使用相应的模型与上下文档位，未记录服务档时使用 Standard。订阅的实际扣款请看账户账单。模型未知或 token 拆分不足时会标出未定价样本，工具调用费和缓存写入附加费另计。[OpenAI 官方价格](https://developers.openai.com/api/docs/pricing)

在桌面设置填写每日美元警戒线，0 表示关闭。主档案按本机自然日累加桌宠运行期间观测到的工作任务样本。超过警戒线后，卡提挥手并用气泡提醒，当天最多一次。不同显示位置共用这次提醒。数字不会追溯补算安装前的历史账单。

## 下载

Apple Silicon、macOS 27.2 或更新版本可下载 [Mac 安装包](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.2.1/Cartethyia-Codex-Pet-macOS-arm64.zip) 和 [SHA256SUMS](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.2.1/SHA256SUMS)。解压后双击「安装.command」，升级会保留人设与历史。

Windows 10 1809（17763）及以上、Windows 11 x64 可下载 [Windows 0.2.1 安装包](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.2.1/Cartethyia-0.2.1-Windows-x64-Setup.exe) 和 [Windows 校验文件](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.2.1/SHA256SUMS-Windows.txt)。安装或从 0.2.0 升级时，直接双击 EXE。角色与个人档案会保留。在 Windows「设置 → 应用 → 安装的应用」卸载，用户档案与其他 Codex 配置保留。[Windows 使用说明](WINDOWS.md)

Windows x64 安装包的构建提交是 [8518b126443796a63a9fe8b9f00c380bd5f98e8b](https://github.com/cbhhhhhhh/cartethyia-codex-pet/tree/8518b126443796a63a9fe8b9f00c380bd5f98e8b)。该包已在 Windows 11 专业版 23H2 上验收，含真实前台切换与同一进程的一小时连续采样。[Windows 验收报告](QA-WINDOWS-0.2.1.md)

[Mac 验收记录与一小时采样](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.2.1/docs/QA-0.2.1.md) · [Windows 构建与补包步骤](https://github.com/cbhhhhhhh/cartethyia-codex-pet/blob/v0.2.1/docs/WINDOWS-DEVELOPMENT.md)
