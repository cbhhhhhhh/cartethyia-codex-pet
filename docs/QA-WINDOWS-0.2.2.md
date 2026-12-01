# Windows x64 0.2.2 真机验收

**已通过 Windows 真机验收。** 验收日期为 2026-12-01，以下时间均为北京时间。

| 发行对象 | 标识 |
| --- | --- |
| Mac 0.2.2 标签提交 | `45c3a41407373a7a7208169d55681587cc6eabf7` |
| 既有 Windows 0.2.1 构建 | `8518b126443796a63a9fe8b9f00c380bd5f98e8b` |
| 本次 Windows 构建 | `d64f21747e0189b8fa5a14c98f9e6015cab601f4`，安装目录 `windows-build.json` 标为干净工作树 |
| Windows 安装程序 | `Cartethyia-0.2.2-Windows-x64-Setup.exe`，125,842,867 字节 |
| Windows SHA-256 | `4ef80daea1e1c8a4a4212415df5439f30216f2d966c2c384b8ac2197fd87b9be` |
| 对照 Mac ZIP 的 SHA-256 | `fefe6dde5a4a8dd83c5d6d59c382b10f30f1e9980d4a03da3cf7799bf661fc43` |

原生 Windows 11 专业版 23H2，build 22631，x64。Intel Core i5-14600KF，20 个逻辑处理器，RTX 5060 Ti。实际连接一台 G52E，2560×1440，Windows 缩放 125%（120 DPI）。系统同时列出虚拟显示适配器。Codex 桌面版 26.1120.6357.0，CLI 0.171.0-alpha.13.2，内嵌 Python 3.13.9、PySide6 6.9.3，Inno Setup 6.7.3。EXE 未作 Authenticode 签名。

[升级前逐项基线](WINDOWS-PARITY-0.2.2.md) · [Mac 行为规范](BEHAVIOR-0.2.2.md) · [Windows 机器可读记录](qa/windows-0.2.2/results.json) · [GitHub 公开下载回验](qa/windows-0.2.2/public-downloads.json)

## 安装、回退、数据

相同 Windows 用户下用两个版本的真实安装程序做全新安装、卸载、**0.2.1 → 0.2.2 → 0.2.1 → 0.2.2** 以及卸载恢复。每次覆盖后比对多行人设、聊天、记忆、待办、自定义角色图集、快捷键和 API 模型配置，保留后来新增的第三方 Codex 配置。旧 `replyArt` 在聊天与碎碎念两处正确迁移，显式新设置优先。默认禁词可改、可清空；数值设置即时生效且重启保留。

日常安装已从原先的 0.2.1 升级，期间曾换用修正普通最大化识别的候选包。以最终 EXE 再次覆盖安装，351 个安装文件通过核验，重复启动保持一个日常实例，开始菜单再次启动可打开设置。对升级前的实际用户备份逐项比较，原配置的所有已有字段、聊天、记忆、交互记录、提醒数据库和第三方 Codex 配置均保留。卸载及回退操作在隔离档案进行。在用户解锁后，用相同两份安装程序又完整跑了一次隔离新装、卸载、两次升级、中间回退及最终卸载，并校验日常安装的卸载注册恢复、原 PID 连续。插件为 0.2.2-win.1，注册了七类钩子。开始菜单图标、托盘、当前用户专用命名管道与备份 ACL、三个 MCP 工具和 Windows SAPI 朗读已验证。

## 角色、动作和气泡

| Windows 安装版断言 | 结果 |
| --- | --- |
| 角色及对话文件 | 对照 Mac 发布清单核验 187 项角色文件、10 张对话插画、gallery.json 和 repertoire.json，199 项 SHA-256 全部一致。[安装目录清单](qa/windows-0.2.2/installed-assets.sha256) |
| 基础图与动作 | 74 个 384×416 高清基础图块；自定义基础图保留原图。109 段独立动作逐帧比较 2,616 张 288×312 单帧，436 个关键姿势，实际时间线共 8,174 个节拍。每段验证朝向和像素，七个移动动作在窗口中实测横移最高 126、纵移最高 44 逻辑像素。 |
| 时长 | 2.00 秒 ×13、3.25 ×5、5.42 ×26、6.42 ×53、10.83 ×6、15.50 ×6。 |
| 抽取与接续 | 10/5/5/80 档位、固定时 10/90、15 处分类边界、转身后翻面、方向与移动候选、32 个编排好的节奏台词候选均经 Windows 选择逻辑验证。进入和离开动作有渐变帧，工作中发言后恢复相应工作动作，梦话保持睡姿。 |
| 命中与运动 | 真实 Win32 分层 HWND 的透明角点击落在下层按钮，身体命中桌宠。原生窗口消息控制的慢拖在半空停住；画圈与来回甩横移 2359 与 2357 物理像素后反弹。在解锁桌面用真实系统鼠标路径复测，画圈和来回甩各横移 2380 物理像素并反弹，慢拖确实停在屏幕中央。实际前台 Codex 窗内画圈的横移范围为 1050 逻辑像素。受控宿主几何验证窗内按比例保存、双位置独立、双窗同帧、四壁反射、一次受惊、正常最大化和全屏分类。 |
| 配图与优先级 | 模型接受默认前 20 张或全部 25 张测试目录；双标记两种顺序、流式分片、未知标记、纯动作及纯文字通过。碎碎念先选图再组提示，右键点选才生成。10 张菜单缩略图匹配，悬停逻辑开关两端均无聊天请求。工作气泡纯文字，同回合结果检查保持五秒，待办、终态、发言与持续工作文字按优先级恢复。 |
| 聊天 | 真实本地 GGUF 与本机回环 Chat Completions 服务均在工作时完成选图、重播、流式中断、禁谈检查。禁词约束覆盖气泡、朗读边界及历史；测试只用合成档案。真实账户另完成一次隔离聊天和一次碎碎念，两个通道分别记账，没有产生工作主回合。 扩展的联网路线多次调用时也遇到过服务超时。 |
| DPI | 在解锁的 G52E 上通过 Windows「设置 → 显示」实际切换 100%、150%、200%。HWND 分别报告 96、144、192 DPI；实际窗口分别为 144×156、216×234、288×312 像素，身体命中、透明角点透和边界均通过。完成后恢复原来的 125%。同一组比例另用 Qt 的进程级缩放交叉检查。虚拟 100% 主屏与左侧 150% 副屏的跨屏拖拽与重启恢复通过。仅有一台实物显示器。 |

五组左图取自 Mac 发布记录，右图在已解锁桌面的 Windows 安装版原生 Qt 窗口按相同姿势、相对尺寸和画布截图。中文实际使用楷体 KaiTi；Windows 与 macOS 的字形、表情和抗锯齿有差别。 [输入框](qa/windows-0.2.2/composer.webp) · [纯文字回复](qa/windows-0.2.2/plain-reply.webp) · [插画回复](qa/windows-0.2.2/illustrated-reply.webp) · [点播台词](qa/windows-0.2.2/action-cue.webp) · [工作详情](qa/windows-0.2.2/work-details.webp) · [几何与轮廓测量](qa/windows-0.2.2/cards.json)

## 真实 Codex 与受控事件

真实账户使用 gpt-6.2-sol、ultra 推理和 priority 速度。两名子智能体完成后，父任务再执行一个工具，同时另一个独立主会话也完成。子智能体完成播报 **0** 次，两个主会话各 **1** 次。子智能体的气泡数为 **0**，两主会话各一个；并行期间仍可画出另一条活跃根回合的工作状态。跳过分叉继承记录 39 条。根回合 79,843 token，子会话分别 13,894 和 13,955，合计 107,692。独立主回合 12,999，各项与各自原记录一致。缓存和推理明细不重复加总。

五个共享行为测试模块共 42 项通过，Darwin 的 vnode 监视器专用用例按平台跳过。Windows 的归属与显示另做了真机测试。

下表按安装版角色的实际绘制事件对齐本地 Codex 原始回合记录，单位为毫秒。开始和回到待机的目标分别为一秒。

| 场景 | 开始至首次工作绘制 | 审批请求至等待绘制 | 结束至终态绘制 | 结束至待机绘制 |
| --- | ---: | ---: | ---: | ---: |
| 成功 | 162 | — | 66 | 581 |
| 用户中断 | 76 | — | 138 | 138 |
| 失败 | 76 | — | 121 | 655 |
| 审批后成功 | 94 | 244 | 134 | 665 |

本地官方 app-server 连接受控 Responses 服务时，同时挂起两次工具调用，先返回一个仍保持工作。通过官方目标接口设置并读取 active，目标中间轮结束时完成播报为 0。补充归属测试经真实当前用户命名管道投递受控事件，覆盖 SQLite 与 JSONL 历史、hook 重复、改写时间戳的继承、全勾计划、Stop、超时与通知排队。预算测试按模型、缓存和主子归属估算；当日只提醒一次，设置 0 时关闭。真实账户返回 7 天额度窗口，本次账户响应未提供可归属的本轮美元或积分基线，显示「暂未提供」。

## 真实桌面的边界

在已解锁的实际前台验证了右键菜单、悬停预览、Codex 窗内拖放与甩出、最小化与恢复、普通最大化、其他应用全屏及播放视频的进入与退出。安装实例在真实全屏隐藏并恢复，Ctrl+V 的多行中文即时写入配置。 Windows 原生外部窗口已独立走过普通、最大化、无边框全屏、恢复四个状态；另用 WPF MediaElement 实际解码 320×180 的本地影片验证播放中切换全屏的几何。锁屏阶段的视频记录里前台桌宠可见性为空。一台物理显示器的系统级缩放与 Qt 模拟双屏的条件均列于上表。

## 连续运行

同一最终 EXE 实际安装后监测 `runtime/pythonw.exe`。日常档案与仅用于合成聊天的独立档案分别核对 PID、进程创建时间、映像、安装清单、EXE 哈希和心跳。工作集为 Windows RSS，CPU 以一个逻辑核为 100%；空闲均值仅采用相邻两次状态均为 idle 的区间。每 30 秒采样，不把短时推理内存计入常驻 GUI。

| 档案 | PID | 开始–结束 | 秒 / 采样 | 全程 / 空闲 CPU | 首 → 尾 MiB（变化） | 峰值 MiB | 锁屏采样 |
| --- | ---: | --- | ---: | --- | --- | ---: | ---: |
| 日常 | 46292 | 21:42:22–22:42:22 | 3600.000 / 121 | 0.234% / 0.312% | 98.00 → 95.40（-2.60） | 103.27 | 121/121 |
| 独立测试档案 | 27660 | 21:42:41–22:42:41 | 3600.000 / 121 | 0.285% / 0.28% | 92.23 → 100.43（+8.20） | 108.18 | 121/121 |
| 同一测试进程续测 | 27660 | 22:22:22–23:22:22 | 3600.000 / 121 | 0.297% / 0.297% | 100.82 → 99.76（-1.06） | 102.31 | 85/121 |

| 真实 Codex 探测耗时（秒） | 0 分 | 15 分 | 30 分 | 45 分 | 60 分 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 日常 | 190.34（一次重试） | 6.91 | 203.79（超时） | 5.25 | 6.43 |
| 独立测试档案 | 167.13（一次重试） | 10.06 | 203.59（超时） | 6.33 | 6.04 |
| 同一测试进程续测 | 6.64 | 5.42 | 8.25 | 5.33 | 4.35 |

首次探测期间账户后端出现 HTTP 429，两个实例各重试一次。首轮第 30 分钟的两次云端问答均超过 100 秒，保留原始失败。对同一存活的测试进程另开重叠的 60 分钟时间窗，并把官方回合的探测期限设为 300 秒。单独的可见空闲窗口在 150.0 秒内平均 CPU 0.312%，GUI 峰值 105.22 MiB；冷启动到首次可见窗口与状态就绪 0.538 秒，其间 Windows 记录的峰值工作集 103.32 MiB。小时测试档案的实际 Qwen 聊天另以 100 毫秒采样，GUI 峰值 101.11 MiB，按需 llama-server 峰值 1104.32 MiB。分别强制 CPU 与自动 Vulkan 时，以 OS 高水位测得 1805.41 和 1747.23 MiB，两种后端均流式回复并退出。

首轮小时内实际点播「小声哼一支歌」、本地聊天、收起与恢复，并在独立安装实例上执行真实本地 Codex 回合；工作状态首次绘制为 83 毫秒，结束后 632 毫秒绘制待机。此回合的模型提供方为本机测试服务，云账户时延另见上表。

续测的同一 PID 再次完成本地聊天、点播、收起与恢复。受控本地 Codex 回合从开始到绘制 104 毫秒，从结束到待机 591 毫秒，完成播报一次。

[日常进程全量脱敏采样](qa/windows-0.2.2/daily-samples.jsonl) · [测试进程全量脱敏采样](qa/windows-0.2.2/hour-samples.jsonl)

[同一测试 PID 续测的全量脱敏采样](qa/windows-0.2.2/network-hour-samples.jsonl)

两个进程均保持原 PID 和创建时间，异常退出为 0。Windows Application 日志的 1000、1001 与 1026 事件在各自测量窗口内未匹配到对应程序故障。

## 复测命令

在仓库根目录的 PowerShell 中运行。$app 指向实际安装目录。安装内嵌的 Python 用于加载实际的 PySide6。采样、原生 GUI 输入及图像测量可使用装有 psutil、pywin32、pywinauto、NumPy 和 Pillow 的 Windows 开发 Python。结果目录可自行指定。前台复测需要已解锁并打开 Codex 主窗口。

```powershell
$app = Join-Path $env:LOCALAPPDATA "Programs/CartethyiaPet"
$qt = Join-Path $app "runtime/python.exe"
$out = Join-Path $PWD ".build/recheck-0.2.2"
$null = New-Item -ItemType Directory -Force $out
python -m pytest -q tests/test_behavior022.py
python windows/qa_upgrade.py "$out/lifecycle" --isolated-only
& $qt -X utf8 -B windows/qa_art.py $app "$out/art"
& $qt -X utf8 -B windows/qa_parity.py "$out/parity"
& $qt -X utf8 -B windows/qa_parity.py "$out/screens" --screens
python windows/qa_compare_cards.py "$out/screens" "$out/comparisons"
& $qt -X utf8 -B windows/qa_scale.py $app "$out/dpi"
python windows/qa_display_scale.py $app "$out/physical-dpi"
python windows/qa_native_motion.py $app "$out/desktop-gestures.json" --actual-cursor
& $qt -X utf8 -B windows/qa_media022.py "$out/media.json"
& $qt -X utf8 -B windows/qa_routes.py $app "$out/routes.json" --sources local api
& $qt -X utf8 -B windows/qa_account_chat.py $app "$out/codex-chat.json"
& $qt -X utf8 -B windows/qa_family.py $app "$out/family.json"
& $qt -X utf8 -B windows/qa_goal_turn.py $app "$out/goal.json"
python windows/qa_transitions_isolated.py $app "$out/turns"
```

用空目录创建独立合成档案，同一磁盘上复用已经校验的本地模型。其日常档案与测试档案拥有不同的本地管道和状态文件。第一个窗口运行采样，第二个窗口执行交互；两个窗口使用相同的路径变量。最后一行在采样进程结束后执行。

```powershell
$area = Join-Path $out "hour-profile"
python windows/qa_soak_actions.py $app $area start
$petPid = [int](Get-Content (Join-Path $area pid) -Raw)
$beat = Join-Path $area "local/CartethyiaPet/profiles/hour/status.json"
$exe = Join-Path $PWD "dist/Cartethyia-0.2.2-Windows-x64-Setup.exe"
python windows/qa_soak.py $petPid "$out/hour" --seconds 3600 --probes --probe-timeout 300 --installer $exe --status-file $beat
```

```powershell
python windows/qa_soak_actions.py $app $area chat
python windows/qa_soak_actions.py $app $area action
python windows/qa_soak_actions.py $app $area toggle
python windows/qa_soak_actions.py $app $area work
& $qt -X utf8 -B windows/qa_foreground.py --observe-pid $petPid --output "$out/foreground.json"
& $qt -X utf8 -B windows/qa_video_fullscreen.py --observe-pid $petPid "$out/video.json"
python windows/qa_soak_actions.py $app $area stop
```
