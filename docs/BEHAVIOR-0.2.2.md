# 卡提希娅 0.2.2 的动作、聊天与工作行为

macOS 发行版使用 AppKit 和 Core Animation。跨端行为由角色包、对话协议和可运行的测试约束。Windows 移植需要使用同一组数据，并另外验收系统窗口和输入行为。[角色行为表](../art/performances/behavior.json) · [109 个动作的帧序](../art/performances/pet-plus.json) · [跨端测试向量](../tests/fixtures/behavior-0.2.2.json)

## 动作怎样接续

| 情形 | 下一步 |
| --- | --- |
| 空闲，允许漫游 | 当前动作播完才抽下一段。待机 10%，转身 5%，移动 5%，分类动作占其余 80%。生活、游戏、美食、节庆、说话五组的相对权重依次为 20、20、16、14、10。 |
| 固定位置 | 保留 10% 待机，余下 90% 进入分类动作。手动拖动和点播仍可用。 |
| 转身或受限走位 | 转身播完才改变朝向，向右时跳过标明不能镜像的分类。有替代候选时避开上一段。没有走位空间时重新抽取原地动作。 |
| 说话或触碰 | 已选中的点播动作优先。普通发言从三个说话动作里抽一个。撞壁法向速度达到 1200 时触发一次受惊反应，连续碰到同一动作不重启。拖动、点击、说话结束后，仍有工作就续播实际工作档位，否则先接一段待机。 |
| 睡觉 | 入睡、睡姿循环、醒来使用角色包里的对应片段。仅在启用梦话时生成梦话，梦话不配图、不朗读、不切换睡姿。 |
| 双位置与收起 | 两个窗口使用同一段动作、同一朝向与起始时间。隐藏时停止相应窗口的合成动画。关闭后可从菜单栏或唤醒快捷键恢复上次位置模式。 |

每张动作图集有 24 个透明单元，单元为 288 × 312 像素，按清单的 12 Hz 时间线取帧。本版有 2、3.25、5.42、6.42、10.83 和 15.5 秒六种时长。长短由清单决定。每段以同一站立基准和脚底位置构图，蹲下、跳起和带大道具的镜头保留自身姿态。基础画面有 74 个 384 × 416 的按需读取图块。41 格从原始姿势稿重新配准，其余沿用原造型并在显示尺寸重采样。内置基础图的 SHA-256 匹配时才启用高清图块。自定义图集与无时间线的旧动作包可继续读取。

## 一次发言怎样决定动作与插画

| 来源 | 何时选图 | 卡提的动作和文字 |
| --- | --- | --- |
| 普通聊天 | 按目录顺序向模型提供真实可用插画的名称和描述。默认前 20 张，设为 0 时提供全部。模型可以返回末尾的 `[图:名称]`。语境无需插画时直接说话。 | 模型可选择分类中的动作。先解析 `[动作:名称]`，再解析末尾配图。两个标记顺序可以互换。只返回有效动作时只表演。 |
| 自动碎碎念 | 开启碎碎念配图时，先从可用图池均匀抽一张，再把该图的标题与描述加入本次提示。关闭配图时只生成文字。 | 依人设生成一句短话，使用说话动作。专注、静音、安静时段、睡觉、占用和隐藏会抑制普通自动碎碎念。默认关闭，打开后的默认间隔为 45 分钟。 |
| 右键点图或明确要求再看 | 右键选择指定图片，绕过自动抽图开关。记忆保留上一张明确展示的图与点播的动作，可用“刚才那张”或“再来一次”引用。 | 右键预览只读，点击后才生成与该图相关的一句。人设禁词在选图、推理及回复阶段均生效。 |
| 特定点播动作 | 角色表为部分动作列出场景配图。只有匹配当前动作且通过禁词的候选才可能出现，开关启用后命中概率为 50%。 | 台词取角色表中对应动作的候选。动作开始约 0.66 秒后仍在表演才弹出，与上条动作台词至少相隔 6 秒。 |
| 工作状态 | 工作事件本身用当前工具、计划文字或该档位的一句配置台词。工作播报无需调用模型。 | 工作期间仍可聊天。用户打开碎碎念且通过节流时，可以伴随所选图说一句。发言完毕回到当前工作动作。 |

安装时新档的聊天选图、碎碎念配图、聊天联动动作都开启。升级时旧档明确存过的 `replyArt` 值分别迁入前两个开关。发送给模型的配图清单是标题和说明。按用户请求上传的聊天图片走单独的图片输入通道。聊天历史按回合带回动作和插画名称。[对话生成](../src/pet_response.py) · [解析与规则](../src/dialogue.py)

## 工作状态的优先与作用域

- 主回合开始进入思考，有工具在运行进入执行，出现真实审批请求进入等待。某个并行工具返回后，其他未完成的工具仍占用执行状态。最后一个工具返回触发结果检查。在同一回合中只对“执行 → 检查”合并 5 秒内的快速变化，审批、失败和新任务立即呈现。
- 单候选工作档循环播放，等待审批的多个候选在片段结束后轮换。同状态只改计划文字时保持当前动作进度。工具详情临时优先，工具结束后恢复当前计划。计划取最后一个进行步骤，再取第一个待办步骤，超过 40 个码点时加省略号。
- 主回合正常结束或失败时，结果动作播一遍，工作状态随后回到空闲。终态文字保留 10 秒，点击关联到原会话。中断直接清掉相应回合。子会话、桌宠自己的推理、重复或过期的完成事件都不能结束主任务。目标连续执行时，存在目标的线程通过本机 Codex 的 `thread/goal/get` 确认状态。目标仍活动时只收束本轮，查询未及时确认时跳过庆祝。
- 待办优先于终态，终态优先于聊天和碎碎念，之后才是额度、环境和常驻工作文字。输入框、手动打开的用量与待办面板保留用户正在进行的操作。已启用的本机语音可延长气泡显示，50 秒封顶，等待语音结束时留 1.5 秒收尾。
- Codex 以可确认的主回合结束事件和本地目标状态为依据。DSH 的活动判定、自动化来源、会话接口和素材格式属于两个宿主的差异。多个独立 Codex 对话同时运行时，气泡指明完成的是哪一个，继续显示其他活动对话。卡提使用本项目的插画、台词与舞步。[事件来源](../src/observe.py) · [归约器](../src/state.py) · [原生播放](../src/Behavior.swift)

## 核对的 dsh-pet 源码

参考版本固定至 `2842be39540fe690e98aaee8e57aa0baf07fe8e6`。下面的链接均指向这一提交。

| 关注点 | 上游实现 |
| --- | --- |
| 分档权重、候选去重、方向和结束后的下一步 | [shared/pickers.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/shared/pickers.ts) · [animation/cues.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/client/pet/animation/cues.ts) · [桌面实际播放器](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/runtime/electron-helper/sprite/playback.js) |
| 事件、拖动、休眠、单次与循环动作 | [客户端卡片及其状态机](https://github.com/PC2005-cloud/dsh-pet/tree/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/client/pet/card) · [运动实现](https://github.com/PC2005-cloud/dsh-pet/tree/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/client/pet/motion) · [桌面事件分发](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/runtime/electron-helper/events.js) |
| 对话目录、动作解析、人设、记忆和模型生成 | [chat.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/host/chat.ts) · [memes.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/host/memes.ts) · [chat-action.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/host/chat-action.ts) · [chat-memory.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/host/plugin/chat-memory.ts) · [聊天界面](https://github.com/PC2005-cloud/dsh-pet/tree/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/client/chat) |
| 碎碎念时机、先选图、梦话 | [whisper.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/host/whisper.ts) · [whisper-policy.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/host/whisper-policy.ts) · [各宠物的调度循环](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/host/plugin/loops.ts) |
| 工作来源、文字、快速切换和气泡优先级 | [work-status.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/host/work-status.ts) · [session-watch.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/host/plugin/session-watch.ts) · [work-status-bridge.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/host/plugin/work-status-bridge.ts) · [bubble-slots.ts](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/client/pet/card/bubble-slots.ts) · [语音气泡计时](https://github.com/PC2005-cloud/dsh-pet/blob/2842be39540fe690e98aaee8e57aa0baf07fe8e6/dsh-pet/src/shared/bubble-hold.ts) |
