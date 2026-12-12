# Windows 构建与接口

## Windows 0.4.3

[Windows 构建提交](https://github.com/cbhhhhhhh/cartethyia-codex-pet/tree/cff1f8b7bb88c941ab23dc9a75ac227fcbe17a22) 在 Mac 发布标签 `v0.4.3` 之后。以下代码重建 Windows 版本。打包器会重建 `.build/windows-app-0.4.3`，请在干净的 x64 Windows 开发目录中运行。需要 Python 3.13、Inno Setup 6、Git 与系统的 x64 .NET Framework 编译器。

```powershell
git switch --detach cff1f8b7bb88c941ab23dc9a75ac227fcbe17a22
python -B windows/build.py
Get-FileHash .\dist\Codex-Pet-Plus-0.4.3-Windows-x64-Setup.exe -Algorithm SHA256
```

- 构建器检查独立 RSA 签名及 `characters/windows-043.json`，只将卡提标准版展开到 `src/pets/cartethyia`。六张封面与短预览使用已发布的角色目录和 Mac 实录。可把已下载的 `cartethyia-2.2.0-windows.petpack` 放入 `PET_PLUS_BUILD_CACHE` 指定的目录。设置 `PET_PLUS_RUNTIME_FROM` 时只从现有构建复制 `windows/runtime043.json` 列出的文件，每个文件的 SHA-256 都必须匹配。本次使用此路径复用 0.4.2 的运行时。未设置时按构建脚本的版本和哈希下载依赖。
- 生成新版本角色组件时，`python -B windows/pack043.py <已校验的旧版缓存目录>` 读取 0.4.2 的七个完整包和便携轨，按 `characters/index-043.json` 的源摘要、版本与时间轴拆分。此命令会重写待签名的 Windows 角色目录。普通应用构建无需执行。标准包和便携 2K 各有独立文件名和校验文件。原始透明 MOV 沿用同一角色发行页已有的 `-hd.petpart`。网页舞台不额外下载。
- `windows/sign043.py` 仅供发布维护者使用。独立的 RSA-3072 私钥在 Windows 用户范围内使用 DPAPI 保护，不进入源码、安装包、资料备份或验收记录。仓库只分发公钥、目录和签名。私钥不在当前主机时，交给原发布人离线签署并用现有公钥复核。不能重新初始化替换信任根。角色目录在构建前签名，安装器的应用目录在产物固定后用 `python -B windows/sign043.py --app <EXE>` 生成。签名覆盖原始 LF 字节。EXE 本身没有 Authenticode 签名。
- 安装时只清理已知旧资源清单中哈希仍相符的文件。角色库的修改由当前用户目录内的文件锁串行执行。校验、解码和暂存均成功后再切换版本指针。备份和自定义角色留在资料目录，缓存清理仅匹配本项目管理的分片与安装器。

### 安装版回归

安装版的嵌入式 Python 用于 UI 测试，带 psutil、Pillow、numpy 与 pywin32 的开发 Python 用于采样和独立帧检查。FFmpeg 和 ffprobe 需在开发环境 PATH 内。回退测试要求 `dist` 下有校验相符的两个原始安装器。只在隔离档案执行卸载。具体测量口径、前置条件与脱敏结果见[真机验收记录](QA-WINDOWS-0.4.3.md)。

```powershell
$install = Join-Path $env:LOCALAPPDATA 'Programs\CartethyiaPet'
$py = Join-Path $install 'runtime\python.exe'
$parts = Resolve-Path .\dist\043-windows
$out = Join-Path $PWD '.build\retest-043'
New-Item -ItemType Directory -Path $out -Force | Out-Null
$roles = Join-Path $out 'roles'
python -B windows/qa_upgrade043.py "$out\lifecycle" --isolated-only
& $py -B windows/qa_assets043.py $install $parts $roles
& $py -B windows/qa_release043.py $install $parts $out
& $py -B windows/qa_matrix043.py $install $roles "$out\matrix.json"
python -B windows/qa_film_decode.py $install $roles "$out\decoder.json"
& $py -B windows/qa_screens043.py $install "$out\screens" $parts
& $py -B windows/qa_services043.py $install "$out\services.json"
& $py -B windows/qa_jobs043.py $install $parts "$out\jobs.json"
& $py -B windows/qa_approval043.py $install "$out\approval.json"
& $py -B windows/qa_concurrent043.py $install $roles "$out\concurrent.json"
& $py -B windows/qa_retire043.py $install "$parts\lily-2.0.0.petpack" "$out\retire.json"
& $py -B windows/qa_events043.py $install $roles "$out\events.json"
python -B windows/qa_media043.py $install $parts "$out\hd.json"
python -B tests/transfer-fixture043.py "$out\windows-parity.petbackup"
```

回归脚本请在包含验收提交的源码目录运行。准备 `$parts` 时需放入七份标准包、七份便携 2K、七份原片附件。旧包清理测试另需 0.4.2 使用的原版 `lily-2.0.0.petpack`。自动更新测试还会读取验收提交中的 `characters/windows.json` 与其签名。工作事件回归使用本机 Responses 测试服务、临时 Codex 主目录和空工作区。审批测试会审阅临时插件的七个命令定义，只针对这次测试进程生效，随后拒绝测试工具调用。无需模型账户。

### 连续运行

从实际安装的主窗口和事件服务获取进程号。下例把两个占位变量替换成相应 PID。采样过程中不能重装、重启或替换文件。另开一个隔离用户档案测量单角色待机，两条时间线独立记录。

```powershell
python -B windows/qa_soak.py $guiPid "$out\hour" --seconds 3600 --installer .\dist\Codex-Pet-Plus-0.4.3-Windows-x64-Setup.exe --broker-pid $brokerPid --cli-probes
python -B windows/qa_idle.py $install "$out\visible-hour.json" 3600
```

以下为历史版本的构建与接口说明。

## Windows 0.4.2

Windows 0.4.2 直接使用 `characters/index-042.json` 里的七份发行角色包。安装脚本只展开卡提希娅 2.1.0。六张离线卡片的说明取自 Mac 发行脚本使用的 `characters/film/editions/catalog.json`，封面来自 `characters/catalog/*.webp`。旧 `characters/catalog/roles.json` 只有五位，不可作为本版离线目录。历史目录 `characters/index.json` 仍供早期客户端使用。Windows 高清目录 `characters/windows-film-042.json` 记录各角色附加压缩包的版本、大小、下载地址和 SHA-256。

### 构建

在 x64 Windows 上使用 Python 3.13、Git、Inno Setup 6 和系统自带的 .NET Framework x64 C# 编译器。构建程序下载并校验固定版本的嵌入式 Python、PySide6 和字体。可以将已下载的角色包放到单独的缓存目录并设置 `PET_PLUS_BUILD_CACHE`。命中缓存仍需通过 SHA-256。

```powershell
python -X utf8 -B windows/build.py
Get-FileHash .\dist\Codex-Pet-Plus-0.4.2-Windows-x64-Setup.exe -Algorithm SHA256
```

构建会生成安装器和同名 `.exe.sha256`。安装目录的 `windows-build.json` 提供源码提交和构建时的改动标记。请在测试程序退出后再重建同一个 `.build/windows-app-0.4.2` 暂存目录，Windows 会锁住仍在执行的 EXE。

### 复核最终安装目录

[本次真机报告](QA-WINDOWS-0.4.2.md)包含每个场景的实测结果。可用系统 Python 和已安装的嵌入式 Python 分别运行采样与原生 Qt 测试。模型连接测试使用合成提问，兼容 API 可用本机测试服务。

```powershell
$app = Join-Path $env:LOCALAPPDATA 'Programs\CartethyiaPet'
$rt = Join-Path $app 'runtime\python.exe'
$qa = Join-Path $PWD '.build\qa-042'
$assets = Join-Path $qa 'downloads'
$roles = Join-Path $qa 'isolated-roles'
New-Item -ItemType Directory -Force $qa | Out-Null
# 将七份公开 .petpack 和与之配套的 portable-2k ZIP 放入 $assets
python -X utf8 -B windows/qa_film_assets.py --assets $assets --home $roles --output "$qa/assets.json"
& $rt -X utf8 -B windows/qa_stream042.py $app $roles "$qa/stream.json"
& $rt -X utf8 -B windows/qa_screens042.py $app "$qa/screens" "$assets/lily-2.0.0.petpack"
python -X utf8 -B windows/qa_film_decode.py $app $roles "$qa/decoder.json"
& $rt -X utf8 -B windows/qa_film_windows.py $app $roles "$qa/recordings"
python -X utf8 -B windows/qa_film_compare.py "$qa/recordings" "$qa/comparisons"
```

`qa_upgrade042.py --isolated-only` 需要 `dist` 中的已发行 0.3.0、待验收的 0.4.2 安装程序，以及指向上述角色下载目录的 `PET_PLUS_QA_ASSETS`。复测工作中切换到莉莉时，为测试进程设置 `PET_PLUS_HOME` 指向上述隔离角色目录。日常桌宠沿用自己的资料位置。系统缩放复测另需测试用的 pywinauto，先确认屏幕解锁，测试结束读取原缩放验证已恢复。测试依赖和录屏工具不进入安装器。

### 实现与依赖

- `FilmDecode.cs` 调用 Windows Media Foundation，将 H.264 解成 NV12，再按 BT.709 有限范围合成预乘 BGRA。媒体时间戳按 24 fps 校验。解码在按需启动的进程内运行。显示缓存保存在临时文件中，Windows 在最后一个句柄关闭时删除文件。安装包不分发 FFmpeg 或 Apple 编解码器。FFmpeg 仅供开发机录制和独立颜色对照使用。
- `film_timeline.py` 与 `film.py` 分开处理动作选择和解码。实际送达绘制窗口的帧决定遮罩、水平位移与舞台进度。加载时先显示该角色的空手海报。窗口收起后释放解码工作，主动打开浏览器舞台时可继续为舞台提供帧。
- 经典角色使用 Qt 的 QJSEngine 执行应用随附的 `phrases.js` 和 `motion.js`，以 QPainter 绘制角色包中的纹理。角色包的 JSON 作为数据传入。Qt QML 与其余 Qt 组件均动态链接，沿用已有的 PySide6 / Qt LGPL 许可及源码入口。用户导入的角色包不能提供脚本。
- `film_assets.py` 验证高清外层压缩包以及每条轨道的名称、尺寸、帧数、视频哈希和透明 MOV 母片哈希。高清预览使用 2048 × 4096 的双区源。导出功能直接复制角色包内的透明 MOV。
- `movie_library.py`、`roles.py` 和 `webstage.py` 分别负责角色库、旧莉莉恢复和已授权本地舞台。GUI 和事件服务仍使用当前用户的命名管道，账户用量及聊天调用不向发布用日志写入用户内容。

### 复验

以已安装的 `runtime/python.exe` 运行 PySide6 界面测试，以带有 psutil、Pillow、NumPy、pywin32 的开发机 Python 运行安装和测量脚本。使用独立的 LOCALAPPDATA、CODEX_HOME 和 PET_PLUS_HOME 进行破坏性测试。不得在日常档案上试卸载。`qa_upgrade042.py --isolated-only` 试验前会备份同用户开始菜单和卸载登记，试验后复原。下载缓存可由 `PET_PLUS_QA_ASSETS` 指定。

`qa_film_assets.py` 核对两种资源，`qa_film_decode.py` 在原生解码器上完整解码。`qa_film_windows.py` 按 Mac 实录的请求时序录制指定角色窗口，`qa_film_compare.py` 按动作进入时刻并排取样。`qa_stream042.py` 使用隔离的回环流式服务。`qa_family.py`、`qa_goal_turn.py`、`qa_transitions030.py`、`qa_soak.py` 和 `qa_idle.py` 分开核验真实 Codex、受控事件、安装实例和静置性能。实测结果与实体显示器的限制见 [Windows 0.4.2 验收记录](QA-WINDOWS-0.4.2.md)。

Windows 0.3.0 使用 PySide6、Win32 分层窗口、当前用户命名管道与 Inno Setup。角色素材来自卡提和莉莉各自的 1.0.0 Release。macOS 使用原有 AppKit 和 Swift 构建脚本。

## 在开发机生成安装包

使用原生 x64 Windows、Python 3.13、curl.exe、Windows 自带 .NET Framework 4.x 的 C# 编译器，以及 Inno Setup 6。构建脚本从 PATH 或当前用户 Programs/Inno Setup 6 寻找 ISCC.exe。在仓库根目录运行以下命令。

```powershell
python windows/build.py
Get-FileHash .\dist\Codex-Pet-Plus-0.3.0-Windows-x64-Setup.exe -Algorithm SHA256
```

构建脚本校验 CPython 3.13.9 x64 embeddable、PySide6 Essentials 6.9.3 和 shiboken6 6.9.3 的归档摘要。两个角色包的固定下载地址和 SHA-256 位于 `characters/index.json`。构建时验证整包、内部清单及角色元数据，再将原始文件放入安装目录的 `src/pets/<id>`。霞鹜文楷 v1.530 与 OFL 许可随安装包分发。地名词典来自固定版本的 jieba。源码和素材署名见 NOTICE 与 windows/THIRD-PARTY.txt。

## 工作与聊天

本机 Codex CLI 的 `HooksListResponse` 架构列出 14 种事件。Windows 插件注册其中七种，分别为 `UserPromptSubmit`、`PreToolUse`、`PostToolUse`、`PermissionRequest`、`Stop`、`Interrupt`、`SubagentStop`。同一架构还列出模型请求前后、压缩前后、会话开始和结束、子代理启动七种事件。一次回合可能只发送其中一部分，验收报告记录了每个真实回合实际收到的事件。

- Windows 角色窗口和独立气泡运行于登录用户的图形会话。鼠标在分层 HWND 上按 alpha 命中。Qt 提供逻辑坐标和每显示器缩放，Win32 注册全局快捷键。重复启动通过用户管道请求已有进程将设置置前。每个档案使用独立的进程锁。
- 安装器通过 Codex CLI 增删 pet-plus@cartethyia-windows-local。服务在更改前备份当前配置并核对来源。Windows hook 调用使用当前环境的 PowerShell 命令形式，发送器仅投递规范化事件。接收端和本地档案目录的 DACL 限定为当前用户。审批决定留给 Codex 的会话客户端。
- GUI 启动同一安装位置的 event_broker.py。它只读跟踪 SQLite 与 JSONL，接收 hook，核实角色与继承边界后通过当前用户命名管道传给 GUI 的 Work reducer。换桌宠角色时保留原 ledger 和回合身份。GUI 与服务分别采样。
- 角色库复用 src/characters.py 的清单校验、不可变版本目录和原子指针。在 Windows 上用文件字节范围锁协调并发导入。按档案与角色分开存储历史和附件，切换角色取消旧请求并丢弃迟到的分片。设置位于 windows/settings.py，预览与首次向导位于 windows/library.py。
- 聊天调用官方 Codex app-server 或兼容 Chat Completions 的 API。凭据来源为 Windows 凭据管理器或环境变量。桌宠 Codex 会话采用独立工作目录并从工作统计中排除。旧本地聊天默认等待用户重新选择来源。
- 已提交的 Windows 安装脚本按内容哈希检查运行库，升级时可跳过相同文件。升级与卸载识别本项目安装路径和 MCP 服务命令，关闭关联的 stdio 助手。升级失败回滚时，安装器会尝试重新启动已有桌宠。

## 复验入口

`windows/qa_turns.py` 使用本机真实 Codex app-server 发起回合。`qa_transition.py` 在已安装代码上记录实际绘制切换，用测试线程 ID 排除同时运行的其他 Codex 工作。测试专用的 `--review-project-hooks` 核对安装内容后，仅在该验收进程中采用本项目七项定义的当前哈希。

`qa_widgets.py` 使用已安装的 Qt 组件，测试轨迹、菜单、设置、文字与图片回复及中断。`qa_hit.py` 检查实际窗口命中、底层按钮和 DACL。`qa_desktop.py` 需要已解锁桌面，在专用测试档案上投递系统鼠标输入。`qa_geometry.py` 可配合 QT_SCALE_FACTOR 复验缩放。`qa_soak.py PID 输出目录` 按墙钟每 30 秒采样，默认持续 3,600 秒；它记录常驻进程的 CPU 时间、工作集及采样时存在的子进程。验收工具依各自用途使用 psutil、pywin32、pywinauto，桌宠安装包本身附带其所需依赖。

## 0.3.0 安装版复测

在仓库根目录运行。设置与对话用独立档案。真实账户测试只发送合成问题。系统缩放检查会将物理显示器临时改为 100% 和 150%，依次截取九种设置状态，结束后恢复原值。[Windows 验收记录](QA-WINDOWS-0.3.0.md)

```powershell
$appDir = Join-Path $env:LOCALAPPDATA 'Programs/CartethyiaPet'
$qtPython = Join-Path $appDir 'runtime/python.exe'
$reportDir = Join-Path $env:TEMP 'petplus-030-acceptance'
New-Item -ItemType Directory -Path $reportDir -Force | Out-Null
& $qtPython -X utf8 -B windows/qa_settings030.py $appDir "$reportDir/settings"
python -X utf8 -B windows/qa_memory.py $appDir "$reportDir/memory.json"
& $qtPython -X utf8 -B windows/qa_provider_cleanup.py $appDir "$reportDir/cleanup.json" --compare-v022
& $qtPython -X utf8 -B windows/qa_account_chat.py $appDir "$reportDir/account-chat.json" --model gpt-6-luna --whisper-model gpt-6-luna
& $qtPython -X utf8 -B windows/qa_family.py $appDir "$reportDir/real-family.json"
python -X utf8 -B windows/qa_display_scale.py $appDir "$reportDir/dpi" --settings
```

一小时复测从实际安装目录找到当前 GUI 的实例锁和事件服务子进程。传入原安装程序，采样文件会记录其 SHA-256、两个进程的创建时间、工作集和本机账户的五次响应。

```powershell
$guiProcessId = [int](Get-Content (Join-Path $env:LOCALAPPDATA 'CartethyiaPet/instance-main.lock') -TotalCount 1)
$brokerProcess = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $guiProcessId" | Where-Object { $_.CommandLine -like '*event_broker.py*' })
if ($brokerProcess.Count -ne 1) { throw '未找到唯一的安装版事件服务' }
python -X utf8 -B windows/qa_soak.py $guiProcessId "$reportDir/hour" --broker-pid $brokerProcess[0].ProcessId --installer '.\dist\Codex-Pet-Plus-0.3.0-Windows-x64-Setup.exe' --probes --probe-timeout 150
```

## 0.2.0 验收入口

安装版测试与采样结果列在版本化报告中。所有账户探测只提交合成题，兼容 API 回归使用本机回环服务。[Windows 0.2.0 实测](QA-WINDOWS-0.2.0.md)

| 入口 | 用途 |
| --- | --- |
| `windows/qa_upgrade.py 输出目录 --upgrade-user` | 先备份和检验隔离安装、升级、回退、卸载，再升级当前用户实际安装。需先在 dist 准备发行过的 0.1.0 EXE。 |
| `qa_family.py`、`qa_transitions_isolated.py`、`qa_ownership.py` | 两个真实子任务和并行主回合，四种回合到首次绘制的延迟，以及三种事件来源、通知排队、归属和费用差值。 |
| `qa_routes.py`、`qa_account_fields.py`、`qa_memory.py` | 三条线路的禁谈和点播、官方账户字段、两个进程间的十轮上下文及清空。 |
| `qa_art.py`、`qa_widgets.py`、`qa_geometry.py`、`qa_native_motion.py` | 安装目录的全部实际帧、气泡、鼠标消息、不同 DPI 与模拟双屏。 |
| `qa_idle.py`、`qa_inference.py`、`qa_soak.py PID 输出目录 --installer EXE --probes` | 分别测量独立待机窗口、完整 CPU/Vulkan 回复、指定安装 PID 连续 3,600 秒和五次真实账户响应。 |

Qt 界面测试请使用安装目录的 `runtime/python.exe -X utf8 -B`；依赖 psutil、pywin32 的采样和 Win32 输入脚本使用开发机 Python。测试脚本的 `install` 参数是含 Cartethyia.exe 的安装目录。Mac 的构建与发布命令继续见原有文档。

在仓库根目录可用以下命令重跑真实父子任务及三种聊天线路。两个脚本创建临时工作目录和合成问题，复用当前用户的官方登录以及本机已校验的模型。

```powershell
$appDir = Join-Path $env:LOCALAPPDATA 'Programs/CartethyiaPet'
$qtPython = Join-Path $appDir 'runtime/python.exe'
$outDir = New-Item -ItemType Directory -Force '.build/check-windows'
& $qtPython -X utf8 -B windows/qa_family.py $appDir "$outDir/family.json"
& $qtPython -X utf8 -B windows/qa_routes.py $appDir "$outDir/routes.json"
python -X utf8 -B windows/qa_transitions_isolated.py $appDir "$outDir/turns"
```

对一小时测试，使用主档案的实例锁取得真正绘制窗口的 PID，再传入同一安装包。五次探测各自建立隔离的官方算术回合。

```powershell
$lock = Join-Path $env:LOCALAPPDATA 'CartethyiaPet/instance-main.lock'
$guiProcessId = [int](Get-Content $lock -TotalCount 1)
python -X utf8 -B windows/qa_soak.py $guiProcessId "$outDir/soak" --installer '.\dist\Codex-Pet-Plus-0.3.0-Windows-x64-Setup.exe' --probes
```

多显示器复测使用 `windows/qa_monitors.json` 描述的 100% 主屏与左侧 150% 副屏。开发环境使用同版 PySide6 Essentials 的 platforms 插件目录设置 `QT_QPA_PLATFORM_PLUGIN_PATH`，再以 `QT_QPA_PLATFORM=offscreen:configfile=windows/qa_monitors.json` 运行 `qa_geometry.py`。单屏实测使用 Windows 原生 qwindows 后端，用 `QT_SCALE_FACTOR` 组合四种有效缩放。最终用户安装仅需原生 Windows 插件。

## 0.2.1 双端同步

两端均调用 `scripts/stage_pet.py` 校验并装配同一套角色素材，使用 `src/pricing.py`、`src/api-prices.json` 和 `src/usage.py` 计量。本版的显示模式、菜单预览和设置回归入口是 `windows/qa_patch.py`。先在隔离目录安装新构建，使用已安装的嵌入式 Python 执行此脚本，再在登录的 Windows 桌面核对真正的 Codex 窗口、全屏切换和跨屏缩放。用 `windows/qa_soak.py` 完成一小时原生验收后，将同一 EXE 和 SHA256SUMS-Windows.txt 补入 v0.2.1。

在原生 Windows 上，可以用安装目录中的嵌入式 Python 运行以下检查。报告路径可按需调整。

```powershell
$runtime = Join-Path $env:LOCALAPPDATA 'Programs/CartethyiaPet/runtime/python.exe'
& $runtime -B windows/qa_patch.py --output patch.json
& $runtime -B windows/qa_foreground.py --status
& $runtime -B windows/qa_foreground.py --bounds-only --output native-bounds.json
& $runtime -B windows/qa_foreground.py --output foreground.json
```

前台测试需要已解锁的桌面和已打开的 Codex 主窗口。它会临时切换两个窗口、打开图片菜单并移动鼠标，结束后恢复原窗口和鼠标位置。遇到锁屏时返回退出码 3。窗口边界检查可以在锁屏时独立运行，验证另一个真实进程的窗口在普通、全屏、恢复三种状态下的 DWM 边界。每半分钟的长稳采样同时记录桌面锁屏状态。分享结果时只保留测试汇总和脱敏采样。

连续采样也可跨同一进程的两段观察记录。仅当原 PID、进程创建时间和安装包校验一致，两个 JSONL 相邻记录的间隔仍在正常采样周期内，并能按原起点完成全部五次账户探测时，才采用这一小时。若在第 30 分钟前接续，且首段已有第 0 和 15 分钟的探测，可用 `windows/qa_soak_continuity.py` 读取已停止的首段及继续写入的次段，核对每条记录并按原时钟完成其余探测。日常复测直接用单次 `windows/qa_soak.py` 即可。

## 0.2.2 真机复测

本版的实际安装、覆盖、回退、动作时间线、原生鼠标、系统显示缩放、真实 Codex 回合和一小时采样的命令见 [Windows 0.2.2 验收记录](QA-WINDOWS-0.2.2.md)。[公开附件下载回验](qa/windows-0.2.2/public-downloads.json) 记录了两个平台四个文件的字节数和 SHA-256。
