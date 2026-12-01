# Mac 0.3.0 验收记录

2026 年 12 月 2 日，Apple M4，macOS 27.2.1，Codex Desktop 26.1120.50957。验收对象为本地签名的 `Codex-Pet-Plus-0.3.0-macOS-arm64.dmg`。挂载映像，安装到原位置，核对应用可执行文件和签名资源后，从安装位置启动。磁盘映像 SHA-256 为 `4b58f58d60ccc45e2e494bc89beef50809b14813a1286cfcf70be1fe891afbbf`。

## 升级与桌面体验

| 实测项目 | 结果 |
| --- | --- |
| 首次向导 | 新装可先选角色和摆放位置，下一步默认仅工作提醒。返回保留选择。确认后由向导注册本机插件。[原生界面](qa/0.3.0/native.json) · [向导截图](qa/0.3.0/welcome.png) |
| 从 0.2.2 升级 | 使用真实旧版程序和隔离的测试档案。旧聊天、个人设定和摆放位置保留。旧本地模型档案在首次主动聊天时打开服务选择。覆盖安装、回滚、重装、卸载共 16 项通过。卸载后测试账户的 Codex 配置逐字节还原，其他宠物仍在。[升级记录](qa/0.3.0/upgrade.json) |
| 角色与动画 | 每角 109 段动作、10 张插画、9 种基础状态和 16 个注视方向。逐个解码全部 218 段动作，每段 24 个不同画面、至少 4 个不同关键姿势，空帧 0。动作采用 6 档时长，范围 2 至 15.5 秒。卡提有 32 条动作提示，其中 14 条配图。莉莉有 45 条，其中 26 条配图。[素材测量](qa/0.3.0/art.json) · [动作对照](qa/0.3.0/characters.webp) |
| 角色库与档案隔离 | 保持卡提在桌面，预览莉莉，再切换角色。切回后人设、历史和设置恢复。覆盖 A 回复中切到 B 再切回 A，迟到回复不会写回。角色包导入、重复导入、同版本冲突、损坏、降级及独立升级保留档案均有自动测试。[角色库实拍](qa/0.3.0/library.png) · [回归用例](../tests/test_characters030.py) |
| 工作状态 | 实际 Codex CLI 回合启动后 217 ms 显示工作动画，结束后 729 ms 回到待机。在子任务结束前切换角色，主任务持续工作。独立验证审批、打断、报错、成功通知和恢复待机。62 次本机 hook 计时中位 3.792 ms，P95 为 4.949 ms。[桌面回归](qa/0.3.0/desktop-regressions.json) · [主回合事件](qa/0.3.0/work-events.json) · [hook 计时](qa/0.3.0/hook-latency.json) |
| 聊天与碎碎念 | 测试通过系统安装的 Codex app-server 和兼容 API 两条通路。回环模型服务接收合成人设、消息和图片，返回可中断的流式回复。分别验证两角人设、附件、普通纯文本回复及工作碎碎念的选图和动作。这轮验收的云端模型费用为零。[模型通路](qa/0.3.0/model-routes.json) · [原生桌面](qa/0.3.0/desktop-regressions.json) |
| 交互与兼容 | 真实 WindowServer 验证窗口、穿透、右键、键盘焦点、慢拖悬停、画圈甩出、碰壁、隐藏停动画和 broker 崩溃恢复。浏览器舞台另外通过 12 项检查。测试机接一台物理显示器，多屏接缝、间隙、边界采用模拟布局覆盖。[原生回归](qa/0.3.0/desktop-regressions.json) · [浏览器舞台](qa/0.3.0/browser.json) |

`python3 -B -m unittest discover -s tests -p 'test_*.py'` 共运行 53 个用例，全部通过。Mac 专项验收还包括 `tests/macos-characters.sh`、`tests/macos-dmg-upgrade.py`、`tests/macos-role-events.py` 和 `scripts/test-native.sh`。

## 一小时连续运行

已安装的 GUI 和事件服务保持同一组 PID，持续 **3600.06 秒**。每 30 秒采样，共 **121 个样本**。在开始后的前三分钟以及结束时使用 macOS `leaks` 检查两个进程。Codex CLI 在采样期间实际运行了 **5 次**，5 次完成，各次耗时 1.662 至 1.689 秒。[逐次采样](qa/0.3.0/soak.json) · [统计结果](qa/0.3.0/stability.json) · [CLI 探测](qa/0.3.0/cli-probes.json)

| 指标 | GUI 与事件服务合计 |
| --- | --- |
| 预热 60 秒后，常驻内存中位 / P95 / 峰值 | 161.0 / 161.78 / 162.56 MiB |
| 首 10 分钟与末 10 分钟常驻内存中位 | 146.01 → 161.0 MiB |
| 待机 CPU 平均 / 中位 / P95 | 1.50% / 0.4% / 5.9%（22 个样本） |
| 开始与结束的泄漏检查 | GUI 0 → 0，事件服务 0 → 0 个泄漏块 |
| 独立可见待机试验 | 保持自动动画和窗口可见 144.06 秒，平均 CPU 1.638%，最忙的 12 秒为 2.322%，内存峰值 172.28 MiB |

最后 20 分钟的合计内存读数分布在 160.97 至 162.53 MiB。CPU 采用单核百分比。独立可见试验使用隔离档案和累计 CPU 时间，覆盖整段待机动画。[可见待机结果](qa/0.3.0/visible-idle.json) · [首次泄漏检查](qa/0.3.0/leaks-start.json)

这份记录覆盖上述 Mac 和一小时观测。真实云端回答的质量、其他显示器硬件组合与 Windows 0.3.0 需要在对应环境中验证。Windows 上一版真机记录和本次交接说明分别见 [0.2.2 验收](QA-WINDOWS-0.2.2.md) 与 [Windows 0.3.0 任务](WINDOWS-HANDOFF-0.3.0.md)。

## English summary

The final DMG ran on an Apple M4 with macOS 27.2.1 for 3600.06 seconds. All 121 process samples found the same running app and broker. Five Codex CLI probes completed. After warm-up their combined resident memory peaked at 162.56 MiB. The final macOS `leaks` check reported 0 leaked blocks in the GUI and 0 in the broker. A separate visible, automatically animated idle run averaged 1.638% CPU. Account and API routing used synthetic messages and loopback model responses. Physical display coverage was one monitor.
