# 架构与本机勘察

## macOS 0.7.0

本版从 0.4.3 直接升级。Swift 管理窗口、播放和交互，Python 常驻进程处理工作事件和模型请求。统计与资源任务在后台按需启动。插件在用户目录登记，应用包保持签名只读。下文按版本保留历史设计。

| 模块 | 责任与边界 |
| --- | --- |
| 角色 | `companions.json` 定义七套气质和行为偏好。`Journal.swift` 按档案与角色隔离日记及收藏。手势、待机与纪念事件经过状态检查，再向播放器请求影片。切换角色时丢弃上个角色的临时动作。 |
| 记忆 | `bond.py` 只把允许共享的资料和当前角色确认过的有效记忆加入模型上下文。提议与已确认记忆分离，时间提醒仍需显式写入待办。 |
| 工作 | `state.py` 处理本地状态。`workdesk.py` 以主机、会话和主回合作为工作记录的键，折叠可归属的子任务。`Work.swift` 管理用户可见的提醒、专注计时和离开简报。界面无需等待影片结束才更新。 |
| 远程 | 仅在用户逐台授权后，后台通过系统 SSH 发送 `remote_snapshot.py`，不安装远程插件。禁用交互认证与转发，检查主机密钥。约 30 秒一次，最多六个别名，每台最多返回 24 项。撤销授权时使旧请求失效。 |
| 统计 | `usage.py` 维护当前任务用量。`metrics.py` 按文件跟踪读取位置及累计计数，采集请求级数值。历史索引在本地 SQLite，桌宠调用另记精简计数。可用字段和去重规则见[用量说明](docs/USAGE-0.7.0.md)。 |
| 视图 | `Home.swift`、`Collection.swift`、`JournalView.swift`、`WorkView.swift` 与 `Statistics.swift` 共用侧栏、角色主题及语言选择。图标独立于当前角色。 |
| 素材 | `scripts/film/interactions.py` 从已签名版本的资源与新增整身影片构建标准、高清和网页组件。仅卡提标准版内置。旧的 0.4.3 索引保留用于迁移，0.7.0 使用独立签名索引与请求缓存。 |

## macOS 0.4.3 的资源边界

| 子系统 | 约定 |
| --- | --- |
| 应用 | `scripts/build.sh` 仅嵌入卡提标准包、六张卡片及演示、Python 运行时压缩包和公开验证材料。本地 ad hoc 签名。安装后的签名内容保持只读。 |
| 角色库 | `Characters.swift` 负责浏览和独立预览。`LibraryManager.swift` 串行调度资源任务。`ServicePanel.swift` 提供存储、迁移及诊断三个页面。日常播放继续使用 AVPlayer 与逐帧点击遮罩。 |
| 数据服务 | `maintenance.py` 是短生命周期的本地程序，修改资源时用文件锁协调多个窗口。通过标准输出报告进度，后台任务、聊天和 Hook 不等待下载。只读诊断与普通事件分离。 |
| 分发 | `distribution.py` 固定仓库、平台、资产名及版本，检查 RSA/SHA-256 目录签名，续传使用 HTTP Range。对标准角色包先校验摘要、清单、媒体规格、播放接点，再由随包的 `pet-preview-check` 试读视频。应用更新核验映像、应用标识、版本和本地签名，替换交给用户。 |
| 独立轨道 | `packparts.py` 和 `film_pack.py` 处理文件归属、帧数、蒙版及时间轴。目录在 `characters/<id>/parts/<version>/{hd,web}`。标准播放不依赖这两组文件。本地网页服务继续使用环回地址和令牌鉴权。 |
| 迁移 | 已知旧包使用固定清单验证，生成新版后先写版本目录再切换 current.json。验证未完成时保留旧目录。其他窗口仍在运行时推迟清理。归档插图必要时复制为该角色的本地附件。 |
| 用户资料 | 档案下 `characters/<id>` 的聊天、近期上下文和图片与程序资源分开。`vault.py` 按白名单选择内容，写入带逐文件校验的普通 ZIP。恢复到独立档案，待办只在主动选择时按 ID 合并。 |
| 诊断 | `broker.py` 只写最近有效事件的时间、是否来自 Hook 和最近接收审批 Hook 的时间。支持报告只包含界面可见的诊断行和应用版本。 |

[包格式和签名](docs/CHARACTER-PACKS.md) · [升级及回退](docs/INSTALL-macOS.md) · [Mac 0.4.3 质检](docs/QA-0.4.3.md)

### Windows 0.4.3

Windows 复用同一份时间轴、角色 ID、事件归约器和 `.petbackup` 读写逻辑。`windows/win_catalog.py` 通过 CNG 验证独立签名的应用和角色目录。`win_jobs.py` 把角色库和设置页的任务排入同一队列，`win_store.py` 通过用户目录文件锁、暂存、试播与原子重命名保护旧版本。缓存以 SHA-256 定位，续传检查 Content-Range。原片和便携 2K 各有独立目录，浏览器与桌面共用标准 MP4。每帧上半幅为预乘色彩，下半幅为透明度。桌面由 Media Foundation、PySide6 和 Win32 分层窗口播放。

应用、角色分别检查更新。导入已有资料时使用新档案，重建机器路径，保留缺包时的原角色选择。连接诊断的审批状态来自实际 Hook。静默状态下不通过模型请求探测可用性。[构建与签名](docs/WINDOWS-DEVELOPMENT.md) · [Windows 验收](docs/QA-WINDOWS-0.4.3.md)

以下分节保留旧发行版的实现说明。

## macOS 0.4.2 的两种角色播放方式

七位伙伴的新版本使用整身透明视频，经典版保留以前的播放器。角色包里的 `motionFormat: 2` 和动作清单决定播放器。两个版本沿用同一角色 ID，共用工作事件、偏好、聊天和桌面物理。

- `FilmTimeline.swift` 管理当前实际显示的动作和最近一次请求。逐帧的 `next` 与连续播放区间使用同一套规则。一次表演自然结束会回到空手状态。持续动作先起势，仅在指定中段循环，离开时播放收势。新请求可以在人工核对过的相近姿势间提前退出。没有可用接点时继续演完，因而连续点播可能需要等几秒。
- `FilmPlayer.swift` 和 `FilmDeck.swift` 让 AVFoundation 按影片自身的 24 fps 时钟播放。下一段画面就绪才交换图层，循环播放时复用播放器。隐藏桌宠时释放解码资源，仍在使用的网页舞台例外。桌面和 Codex 附着窗口共享时间轴。点击判定读取当前帧的小型透明度掩码。
- 每位伙伴有 16 个注视方向，从正上方顺时针编号。指针停留时只循环中段，相邻方向可以沿 `gazeJoins` 记录的近似姿势直接转头。其余切换先播放本段收势。新工作、点播或拖动可以结束注视。旧包仍能显示静态朝向。
- `Performance.swift` 用接地帧和累计步幅控制窗口位移。抛掷、碰撞和停驻仍由桌面物理模块约束。菜单和角色库展示同一份动作清单。原有设置指向已下架动作时使用对应状态的默认表现，保存的旧映射继续可供经典版使用。
- Mac 桌面默认选择同源 512 轨道，可在设置中启用 2048 轨道。角色库的原片窗口与导出始终读取 2048 版本。透明母片、轻量轨道和网页视频有相同的帧数和时间基准。网页从经过授权的回环接口获取本角色的便携轨道，以实际播放时间、速度和注视方向对齐。视频内容不上传。
- 应用只内置卡提。其他六位的卡片可离线浏览。每个新版包在 `classic/` 下带有对应的经典版，切换标记与用户资料独立存储。原先随应用安装的莉莉若在更新后缺失，`pendingPackRestore` 暂存角色选择，用户明确下载或导入后恢复。手动改选会取消等待。
- 0.4.2 读取 `characters/index-042.json`。0.4.0 的 `characters/index-film.json` 和较早版本使用的 `characters/index.json` 保持独立。构建时限制卡提发布包大小并核对摘要，运行中按需获取其他角色，验证通过后才切换安装指针。

[制作与复核](scripts/film/README.md) · [角色包格式](docs/CHARACTER-PACKS.md) · [Mac 验收](docs/QA-0.4.2.md)

## macOS 0.3.2 动作播放

角色包在 `motion/rig.json` 中登记部位锚点、道具、动作名和以秒为单位的时长。制作时用 `art/motion/scores/` 里的动作名对应手势和道具，表中缺少或重复一个名字都会使构建失败。五份无损图集分别保存身体、眼睑、道具和左右整臂。角色包的数据定义见[角色包说明](docs/CHARACTER-PACKS.md)。

`src/web/phrases.js` 描述手势，`src/web/motion.js` 根据当前时间计算关节、运弓、脚步、头部和发梢的姿态。每个实例独立保存当前动作。收到下一次点播时先采样当前可见姿态与速度，再把头、身体、双臂和在手道具接到新动作。自然结束时双手回到空手姿势。换道具时按手臂分别处理，连续打断能接住上一段尚未做完的收势。

每侧手臂由一张连续原画派生出 197 个姿势，肩至指尖共用同一轮廓。每个姿势直接采样原画，腕部与掌形保持原比例。求解器沿肩与握点的连线连续定向，每 1.5° 换一个整臂姿势格。围巾、衣领和披肩取自同一幅躯干原画，琴身位于托琴手和持弓手之间。脚掌按每只鞋的实际轮廓单独登记，正面待机时膝踝对齐，落地时鞋尖朝前。深蹲时大腿向前弯曲，画面上由裙摆遮住缩短的部分。系鞋带时抬脚一侧的鞋在裙摆前，双手够到鞋带两端。

Mac 在收到动作时通过 JavaScriptCore 一次计算 60 Hz 的轨迹。`MotionSurface` 把轨迹交给 Core Animation，显示器按自己的刷新率绘制。桌面和 Codex 窗内两处可同时使用同一条轨迹，角色库预览有独立实例。点击命中依当前姿态和原图透明区域计算。网页舞台从带本机令牌的接口读取六个动作文件，在 Canvas 上运行相同的手势与关节代码。保留图集播放器供较早的第三方角色包使用。

## macOS 0.3.0

`src/characters.py` resolves bundled, independently updated and loose local characters. Pack imports verify a bounded data-only archive, dimensions, frame indices and file hashes before committing the version pointer. The app stores defaults and art in the pack; per-profile user overrides, dialogue, images and memory live under Application Support. Switching inside the library rotates a session token, cancels model generation and reloads the visible character. The work reducer and token ledger continue monitoring the same real Codex turns. The local browser and native windows use the same authenticated character gallery.

`src/Characters.swift` provides the character library and a separate sprite renderer for previews. `src/Onboarding.swift` registers the local plugin through Codex's CLI and controls initial placement and explicit provider choice. The signed DMG contains the Mac app, both complete packs and a checksum-pinned CPython archive. The protected interpreter processes local events. Chat and whispers use the selected Codex account or compatible API. [Data format](docs/CHARACTER-PACKS.md)

## macOS 0.2.2

角色数据集中在 `behavior.json` 和带逐帧时间线的 `pet-plus.json`。AppKit 只显示跨平台工作归约器提供的事件，在本地安排展示延迟、人物动作、气泡优先级及与 Codex 窗口相对的位置。两个窗口共用同一个合成时间线和聊天档案。高清基础图按需加载，旧宠物或基础图哈希不同的自定义宠物沿用自身图集。[事件、图像与调度契约](docs/BEHAVIOR-0.2.2.md) · [Windows 对齐要求](docs/WINDOWS-HANDOFF-0.2.2.md)

## 0.2.0 的事件归属与计量

本地 hook 经带令牌的 Unix datagram 发送最小事件。Codex 插件没有订阅桌面客户端所有会话的接口。独立启动的 app-server 能看见它自己发起的回合，其他 Codex 客户端由本机只读 JSONL 观察器补全。观察器在文件末尾接续，首先验证 `session_meta` 的身份、父会话和继承边界。真实分叉会用新的时间戳重写继承记录，因此须按 `subagent_history_start_ordinal` 跳过前缀。

`src/state.py` 的 reducer 使用 `(thread, turn)` 作为主键。计划完成、Stop 尝试、单个工具失败分别按进度、检查、工具结果处理。主回合的终止记录才能产生完成或失败通知。子回合独立记账，活跃主任务优先显示。排队的气泡带回合身份与到期时间，新回合会撤销上轮尚未展示的完成气泡。

`src/usage.py` 在每个档案保存最小的 `usage.json`。将相邻的官方累计样本相减，可以去除重复更新和同一会话的历史消耗。父子关系必须有会话和回合的证据。没有可靠起点时只展示已观测用量。读取账户额度使用 `account/rateLimits/read`，按会话读取积分和金额使用 `account/usage/read`。微单位除以一百万。缺少本回合起止估值时只展示官方给出的整条会话累计。账户百分比与单次任务无法直接换算。

## 角色动作、配图与模型

参照的 dsh-pet 为许多动作分别提供 WebM，例如抛球、下棋和吃月饼。播放控制器会等待下一段素材准备好再换源，同时管理循环与一次性播放。它的聊天通过宿主按 provider 和 model 选择服务。Mac 版沿用分动作制作素材和按通道选择模型的设计，使用 Cartethyia 自己的透明帧条以及本地、API、Codex 三种线路。[上游动画控制器](https://github.com/PC2005-cloud/dsh-pet/blob/fb38ce620576f5ed3735a99536d2b1a4a9eb313f/dsh-pet/src/client/pet/animation/animation.ts) · [上游模型选择](https://github.com/PC2005-cloud/dsh-pet/blob/fb38ce620576f5ed3735a99536d2b1a4a9eb313f/dsh-pet/src/host/chat.ts)

- `art/performances/` 包含 109 个独立 WebP 帧条及清单。每段有四个独立绘制的姿势，过渡和停顿在制作时烘焙。AppKit 解码成功后切换片段，Core Animation 在一个图层上切换当前帧的矩形区域，窗口隐藏时移除动画。写字和书法片段保持原方向，带 `travel` 的点播动作同时改变窗口位置。自定义角色包的清单优先于随应用分发的清单，旧版自动生成缓存排在最后。
- `src/web/gallery.json` 为十张配图提供名称、表情和描述，另可从当前档案的 `stickers/` 读取本地 PNG/JPEG。点击配图会锁定资源 ID，将允许的描述交给碎碎念模型。普通聊天、连续配图和显式回看使用不同选择条件。历史保留实际展示的图和动作。
- `src/pet_response.py` 负责统一组装人设、允许的短期上下文和动作请求。`src/dialogue.py` 负责禁谈规则、图库和动作名。明确的天气、地名、禁用词规则存在时，先过滤环境与记忆，再检查整句并在必要时重写一次。仍不合规时从本机选择符合规则的短句。系统 Natural Language 实体识别为地名规则补充检测，一般性文风仍由所选模型实现。
- `src/providers.py` 支持兼容 Chat Completions 的 SSE，以及登录 Codex 的临时、只读 app-server 回合。后者使用空工作目录、隔离线程、受限工具和独立会话标记。正常工作计量排除桌宠模型线程。外部 API 的凭据通过指定环境变量或按服务原点隔离的 macOS 钥匙串条目读取；服务连接测试仅读取模型列表。

## 桌面交互 2.1

角色窗口和卡片分别由 AppKit 管理。角色按图集像素透明度接受指针事件。鼠标悬停只改变视线。右键打开工作详情、当前任务用量或待办，单击角色打开输入框。这些内容和回复共用贴在角色窗口上的面板。卡片优先放在角色上方，到达屏幕顶边时放在下方。聊天记录和设置各自有可聚焦的常规窗口。

拖动时记录屏幕坐标。最多保存 750 毫秒的轨迹，通过路径长度、轨迹跨度、首尾距离和速度识别快速画圈或来回摇动，赋予随机左右方向和上扬初速。直线甩出使用最近 170 毫秒的速度；静止 180 毫秒后释放会保存当前位置。双击拖动使用拉距决定反方向初速。飞行期间积分重力、墙面法向反弹、地面阻力。多个本机档案通过带 token 的 Unix 数据报广播位置和碰撞冲量。

broker 保存每个档案的完整历史，再从中截取模型上下文。图片在档案中按内容摘要保存。可选网页舞台和本机脚本接口由 broker 按需启动，使用单独的临时 Bearer token、回环地址和同源限制。渲染层只能触发预定义操作。安装器先验证独立应用签名，通过临时目录替换旧应用，去除早期备份的应用注册后将正式版注册到 Launch Services。安装前的 Codex 配置快照继续用于卸载恢复。模块和接口细节见 [2.0 交互与接口](docs/DESKTOP-V2.md)。

气泡使用带定位指尖的 SwiftUI 形状、系统中文娃娃体及圆体。卡提使用十张本地透明插画，其他角色从各自图集取帧。一次回复确定情绪和动作，增量字符只更新文字。普通启动和系统重新打开事件显示设置，后台安装和附加档案使用显式参数。[2.1 画圈与气泡验收](docs/DESKTOP-V2.1.md)

## 本机边界

| 勘察对象 | 结果与工程决定 |
| --- | --- |
| ChatGPT.app、Codex CLI | 初次勘察使用桌面版 26.1117.41037、CLI 0.171.0-alpha.13。0.2.0 的真机测试使用桌面版 26.1120.50957、CLI 0.171.0-alpha.13.2，bundle ID 为 `com.openai.codex`。接口以 CLI 生成的 app-server JSON Schema 与实际请求核对。安装写入用户目录，独立桌宠使用 ad hoc 签名。 |
| `~/.codex/config.toml` | 已有官方 marketplace、多个已启用插件，以及带环境配置的 MCP。工程用 CLI 加入独立 `cartethyia-local` marketplace，保留原设置。 |
| 官方插件 manifest | `browser`、`chrome`、`unified-computer-use` 含 Stop、Interrupt、SubagentStop。`codex-app-tools` 等声明本地 MCP。插件支持 skills、命令 hooks、stdio MCP 以及客户端承载的应用内容。当前公开协议没有注册系统级、可拖动且每像素穿透的原生桌宠窗口的 API。 |
| app-server 和 IPC | 公共协议提供回合、item、审批以及 `account/rateLimits/read`；审批是发给负责会话的客户端的请求。存在权限为用户私有的 `~/.codex/ipc/ipc.sock`，未发现对第三方保证的全桌面只读广播契约。工程对自己负责的公有协议请求使用 stdio，观察已有桌面任务采用 hook 与只读日志。 |
| 用户图集 | 包声明 `spriteVersionNumber: 2`。读取真实 WebP，按每格 192×208 取前九行动画。兼容 1536×1872 和 1536×2288；v2 末两行的方向素材保留在原包，本窗口使用前九行。 |
| dsh-pet | 本机 0.4.9。只读勘察了 work-status、whisper-policy、persona、setup、chat、todo、balance 和客户端 motion/chat/settings，并对照本地配置和记忆文件的结构。工程使用独立实现，未导入 DSH 的记忆、角色设定、图像或音频。 |

可机读现场摘要见 [host-audit.json](docs/host-audit.json)。官方行为参考 [Hooks](https://learn.chatgpt.com/docs/hooks)、[应用深链接](https://learn.chatgpt.com/docs/reference/commands)、[App Server](https://developers.openai.com/codex/app-server/)。

## Hook 与事件契约

本机 `HooksListResponse.HookEventName` 有 14 种事件。模型请求前后为 PreModelRequest、PostModelRequest，工具前后为 PreToolUse、PostToolUse，授权为 PermissionRequest。其余为 PreCompact、PostCompact、SessionStart、SessionEnd、UserPromptSubmit、SubagentStart、SubagentStop、Stop、Interrupt。此版本没有 Notification hook。完整输入由 JSON 经 stdin 传入；公共字段包括 `session_id`、`hook_event_name`、`transcript_path`、`cwd`、`model`，回合及工具事件的专有字段按实际事件选择。大多数 hook 默认超时 600 秒，Interrupt 与 SessionEnd 默认 1 秒、最多 3 秒。本插件声明异步命令和 1 秒上限。发送器只提取最小字段，非阻塞投递后退出 0。它没有权限批准、拒绝或续跑任务。[官方输入、后台运行与超时说明](https://learn.chatgpt.com/docs/hooks)

```text
Codex 七项官方 hook → pet-hook → 带短期 token 的 Unix datagram ┐
本地 rollout JSONL → 只读增量解析、过滤历史及重复事件         ├→ 单一 Reducer → 管道 → AppKit 浮窗
Codex 的 update_plan、使用量快照 → 可用时显示详情             │
本地 stdio MCP → SQLite 到期待办 → 提醒及庆祝                 ┘
窗口聊天或定时闲聊 → 用户选择的 Codex 或 API → 结构化流式文字、情绪和动作
```

事件版本 `v=1`。包内保留 thread、turn、kind、call、tool、source 等字段。每次运行重建认证 token，Unix socket 及本地数据目录仅所属用户可读写。hook 忽略过大的 stdin，不保存 prompt、工具参数或输出。macOS 通过 kqueue 的 vnode 写入和目录变更事件通知尾读器，空闲期间无需反复遍历会话树。单实例最多监视 2,048 个路径，超过上限、目录尚未创建或系统缺少 kqueue 时回退到增量轮询。JSONL 尾读器从 EOF 开始，只投影相关事件；恢复旧会话时可以向前找最近的 turn ID，旧对话不会触发动画。JSONL 是兼容层，Codex 更新后可通过本机真实 CLI 测试发现字段变化。

## 状态、绘制与故障恢复

| 真实信号 | 工作状态 | 默认图集行 |
| --- | --- | --- |
| UserPromptSubmit / task_started | thinking | review |
| PreToolUse / function_call | working | running |
| PermissionRequest | waiting-for-approval | waiting |
| PostToolUse / tool output | 其他工具仍在执行则 working，余下无工具则 thinking | running / review |
| 最终答复阶段 | review | review |
| Stop | 短暂检查，后续工具可以继续推进同一回合 | review |
| SubagentStop | 主回合状态由主线程自己的事件决定 | 保持当前工作动画 |
| task_complete | success 约 0.55 秒，随后 idle | jumping → idle |
| Interrupt / turn_aborted | idle | idle |
| 回合 error | error 约 0.55 秒，随后 idle | failed → idle |

每个 thread/turn 独立归约，同时显示优先级最高的活动状态。审批优先于普通运行，终止回合有有限去重缓存，迟到的工具结果不会复活已结束回合。PermissionRequest 可以不含 call ID；有身份的请求按调用匹配，其余按官方工具名与后续结果关联。工具失败与回合失败分别处理，一个非零工具结果仍可由 Codex 继续修复。并行工具各有 call ID；已经完成的 call 去重。无权威状态时回到 idle。120 秒无新事件触发超时，审批上限 300 秒。broker 每 2 秒发本地心跳，原生窗口监视其退出与心跳超时并重启服务。

AppKit 的 LSUIElement 应用包含透明无边框 NSPanel、菜单栏入口和 Carbon 全局快捷键。绘图复用 ImageIO 剪出的帧和 alpha 掩模，光标处的透明度决定窗口是否忽略鼠标事件。使用仅鼠标移动的 AppKit 监听，未采集键盘输入；监听不可用时回退到命中测试定时器。拖动使用 AppKit 屏幕坐标，按显示器的可用工作区限制位置；重力 1400 点/s²、弹性 0.78、地面摩擦 2.5、甩出速度倍率 1。Retina 缩放由系统处理。每次甩动单独启动 60 Hz 定时器，停稳即销毁。窗口收起暂停绘图和命中测试；后台仍接收工作通知。

## 聊天与数据

窗口与 broker 通过继承的进程管道通信。Codex 与 API 返回 text、emotion、action，文字逐步解码，完整且通过人设规则的回复进入本角色的记忆。

主档案接收 hook、待办及日志。额外档案独立持有设置、记忆、窗口和日志观察器。主服务会经私有 socket 向运行中的其他档案转发已验证的 hook，包括审批事件。主伙伴退出后，额外档案继续使用只读日志。工作聊天内通过标准 deep link 跳到经过 UUID 校验的 thread。同步内置宠物只在显式授权的安装、切换或卸载时运行，调用官方 app-server 的 `mcpServer/tool/call` 和 `pets.select_pet`。使用临时本地会话承载 MCP，不启动模型回合。需要恢复的 ID 存于用户私有目录。

天气默认关闭；选择开启后使用 Open-Meteo 城市搜索和当前天气，缓存一小时。设置中的专注开关以及真实工作状态会抑制碎碎念。系统通知授权、系统朗读、额度快照、可选图像理解各自独立。用户发送的图片经校验后保存在相应档案，删除最后一条引用它的记录时同步清理。[Open-Meteo 接口](https://open-meteo.com/en/docs)

## 源码入口

- `src/state.py` 管理工作状态和空闲策略；`src/observe.py` 读取本地事件；`src/hook.m` 发送最小事件。
- `src/broker.py` 串行协调事件、聊天取消、持久化和通知；`chat.py` 管理推理进程，`weather.py` 管理城市缓存。
- `src/Host.swift` 管理原生应用、输入、物理和菜单；`Companion.swift` 管理配置、图集、聊天与设置视图。
- `src/mcp.py`、`reminders.py` 提供本地工具和提醒存储，`preference.py` 负责授权后的账户宠物选择。
- `scripts/plugin.py` 根据每台 Mac 的安装位置生成本地 marketplace、hooks、MCP 清单和 skill。GitHub Release 分发 arm64 应用和安装器。角色基础图集和预渲染动作随应用提供，同名用户角色包可覆盖默认资源。

本机通过 Apple SDK 确认存在 Focus Status API，自动读取需要应用能力和用户授权，当前独立本地签名版提供手动专注开关并在真实工作期间抑制碎碎念。[Apple 对 Focus 授权和应用能力的说明](https://developer.apple.com/documentation/UserNotifications/handling-communication-notifications-and-focus-status-updates)

## macOS 0.3.1 角色库与动作播放

卡提和莉莉的经典素材位于 `art/pets/`，其余五位位于 `characters/packs/`。新版时间表在 `characters/film/editions/`，离线封面在 `characters/catalog/`。首次下载与更新经相同的公开索引、SHA-256 与角色包导入流程，选中卡片、安装和切换角色分别处理。

动作的 20 Hz 时间表决定绘制帧的曝光和停顿。点播完整播放到同一张常态画帧。被其他动作打断时，播放器从当前已经显示的位置挑选真实收势画帧接入下一段；它保留工作状态的即时性。桌面双窗口和网页舞台按共同的开始时间、循环标志与逐帧时间表驱动。[角色包格式](docs/CHARACTER-PACKS.md)
