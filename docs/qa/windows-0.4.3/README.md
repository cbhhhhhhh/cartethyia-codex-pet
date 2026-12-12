# Windows 0.4.3 实机对照

[验收环境、测量结果与限制](../../QA-WINDOWS-0.4.3.md) · [Mac 0.4.3 对照](../0.4.3/README.md) · [同源的七人 Mac 录像](../0.4.2/README.md)

## 真实窗口录像

| 伙伴 | 点播 | 工作 | 睡眠 | 跟随 | Mac 与 Windows |
| --- | --- | --- | --- | --- | --- |
| 卡提希娅 | [点播改选](cartethyia/handoff.mp4) | [工作与审批](cartethyia/work.mp4) | [睡眠唤醒](cartethyia/sleep.mp4) | [16 向注视](cartethyia/gaze.mp4) | [对照图](cartethyia/compare.webp) |
| 莉莉 | [点播改选](lily/handoff.mp4) | [工作与审批](lily/work.mp4) | [睡眠唤醒](lily/sleep.mp4) | [16 向注视](lily/gaze.mp4) | [对照图](lily/compare.webp) |
| 弗洛洛 | [点播改选](phrolova/handoff.mp4) | [工作与审批](phrolova/work.mp4) | [睡眠唤醒](phrolova/sleep.mp4) | [16 向注视](phrolova/gaze.mp4) | [对照图](phrolova/compare.webp) |
| 菲比 | [点播改选](phoebe/handoff.mp4) | [工作与审批](phoebe/work.mp4) | [睡眠唤醒](phoebe/sleep.mp4) | [16 向注视](phoebe/gaze.mp4) | [对照图](phoebe/compare.webp) |
| 达妮娅 | [点播改选](denia/handoff.mp4) | [工作与审批](denia/work.mp4) | [睡眠唤醒](denia/sleep.mp4) | [16 向注视](denia/gaze.mp4) | [对照图](denia/compare.webp) |
| 守岸人 | [点播改选](shorekeeper/handoff.mp4) | [工作与审批](shorekeeper/work.mp4) | [睡眠唤醒](shorekeeper/sleep.mp4) | [16 向注视](shorekeeper/gaze.mp4) | [对照图](shorekeeper/compare.webp) |
| 西格莉卡 | [点播改选](sigrika/handoff.mp4) | [工作与审批](sigrika/work.mp4) | [睡眠唤醒](sigrika/sleep.mp4) | [16 向注视](sigrika/gaze.mp4) | [对照图](sigrika/compare.webp) |

每段录像只捕获安装版在测试档案中的角色窗口。深色底用于观察透明边缘，桌面运行时没有该底色。每个视频旁有同名 JSON，给出动作变更、帧号和相对秒数。动作顺序取自对应的 Mac 实录脚本，鼠标方向由测试驱动。系统鼠标实测另见[真实输入](motion.json)与[前台窗口](foreground.json)。窗口录制以 24 fps 采样，不能据此推导解码帧数。

[28 段采样](windows.json) · [对照图取样点](landmarks.json) · [卡提与本版 Mac 录像的动作时间差](standard-handoff.json) · [逐轨核验](assets.json) · [两种画质的原生解码](decoder.json) · [有向切换与镜像遮罩](matrix.json) · [接点](timeline.json) · [行走](travel.json) · [2K 播放与 MOV 导出](hd.json)

![卡提动作、审批、睡眠、注视对照](cartethyia/compare.webp)

## 角色库和设置

| 已安装 | 未安装 | 已添加高清 |
| --- | --- | --- |
| ![角色库](screens/library.png) | ![预览](screens/preview.png) | ![附加轨道](screens/tracks.png) |

| 存储与更新 | 数据迁移 | 连接诊断 |
| --- | --- | --- |
| ![存储](screens/storage.png) | ![迁移](screens/transfer.png) | ![诊断](screens/health.png) |

[恢复缺失角色](screens/restore-library.png) · [向导](screens/welcome.png) · [右键菜单](screens/menu.png) · [离线实录](screens/offline-recording.png) · [控制项](settings.json) · [三个管理页](services.json) · [队列与续传](jobs.json) · [故障与恢复](release-checks.json) · [Windows 合成备份](windows-parity.petbackup)

## 现场和自动化记录

[安装文件](runtime-files.json) · [旧包处理](retire.json) · [隔离安装回退](lifecycle.json) · [日常升级](daily.json) · [系统缩放](dpi.json) · [透点](hit.json) · [快捷键](keys.json) · [左右与上下碰撞](walls.json) · [隐藏与解码恢复](recovery.json) · [菜单](menu.json) · [系统集成](shell.json) · [网页舞台](browser.json)

[主回合和中断](concurrency.json) · [审批与错误](approval.json) · [审批复测](approval-repeat.json) · [目标中间轮](goals.json) · [受控事件到绘制](events.json) · [分叉与归属](ownership.json) · [流式切换](stream.json) · [记忆](memory.json) · [聊天与禁谈](protected-chat.json) · [碎碎念调度](quiet.json)

[日常进程一小时](hour.json) · [10 秒样本](samples.json) · [独立待机一小时](visible-hour.json) · [解锁无遮挡样本](unobscured.json) · [Mac 与上代安装包复核](baseline-downloads.json)
