# Windows 0.4.2 窗口实录与对照

每个链接打开一个测试窗口的录像或逐帧事件摘要。Windows 用原生已安装的窗口绘制，只录桌宠窗口。Mac 使用 [v0.4.2 原始实录](../../qa/0.4.2/README.md)。各角色的并排图上排为 Mac，下排为 Windows。两端在同一个动作进入后约 16 帧取样，背景、屏幕像素密度和录像大小不同。

| 角色 | Mac / Windows 对照 | 点播接续 | 工作与审批 | 睡眠与唤醒 | 十六向注视 |
|---|---|---|---|---|---|
| 卡提希娅 | [并排图](comparisons/cartethyia.webp) | [录像](recordings/cartethyia/handoff.mp4) · [事件](recordings/cartethyia/handoff.json) | [录像](recordings/cartethyia/work.mp4) · [事件](recordings/cartethyia/work.json) | [录像](recordings/cartethyia/sleep.mp4) · [事件](recordings/cartethyia/sleep.json) | [录像](recordings/cartethyia/gaze.mp4) · [事件](recordings/cartethyia/gaze.json) |
| 莉莉 | [并排图](comparisons/lily.webp) | [录像](recordings/lily/handoff.mp4) · [事件](recordings/lily/handoff.json) | [录像](recordings/lily/work.mp4) · [事件](recordings/lily/work.json) | [录像](recordings/lily/sleep.mp4) · [事件](recordings/lily/sleep.json) | [录像](recordings/lily/gaze.mp4) · [事件](recordings/lily/gaze.json) |
| 弗洛洛 | [并排图](comparisons/phrolova.webp) | [录像](recordings/phrolova/handoff.mp4) · [事件](recordings/phrolova/handoff.json) | [录像](recordings/phrolova/work.mp4) · [事件](recordings/phrolova/work.json) | [录像](recordings/phrolova/sleep.mp4) · [事件](recordings/phrolova/sleep.json) | [录像](recordings/phrolova/gaze.mp4) · [事件](recordings/phrolova/gaze.json) |
| 菲比 | [并排图](comparisons/phoebe.webp) | [录像](recordings/phoebe/handoff.mp4) · [事件](recordings/phoebe/handoff.json) | [录像](recordings/phoebe/work.mp4) · [事件](recordings/phoebe/work.json) | [录像](recordings/phoebe/sleep.mp4) · [事件](recordings/phoebe/sleep.json) | [录像](recordings/phoebe/gaze.mp4) · [事件](recordings/phoebe/gaze.json) |
| 达妮娅 | [并排图](comparisons/denia.webp) | [录像](recordings/denia/handoff.mp4) · [事件](recordings/denia/handoff.json) | [录像](recordings/denia/work.mp4) · [事件](recordings/denia/work.json) | [录像](recordings/denia/sleep.mp4) · [事件](recordings/denia/sleep.json) | [录像](recordings/denia/gaze.mp4) · [事件](recordings/denia/gaze.json) |
| 守岸人 | [并排图](comparisons/shorekeeper.webp) | [录像](recordings/shorekeeper/handoff.mp4) · [事件](recordings/shorekeeper/handoff.json) | [录像](recordings/shorekeeper/work.mp4) · [事件](recordings/shorekeeper/work.json) | [录像](recordings/shorekeeper/sleep.mp4) · [事件](recordings/shorekeeper/sleep.json) | [录像](recordings/shorekeeper/gaze.mp4) · [事件](recordings/shorekeeper/gaze.json) |
| 西格莉卡 | [并排图](comparisons/sigrika.webp) | [录像](recordings/sigrika/handoff.mp4) · [事件](recordings/sigrika/handoff.json) | [录像](recordings/sigrika/work.mp4) · [事件](recordings/sigrika/work.json) | [录像](recordings/sigrika/sleep.mp4) · [事件](recordings/sigrika/sleep.json) | [录像](recordings/sigrika/gaze.mp4) · [事件](recordings/sigrika/gaze.json) |

[28 段实测时间](recordings/windows.json) · [两端取样位置](comparisons/landmarks.json) · [七套素材逐项校验](assets.json) · [两种清晰度的原生解码](decoder.json) · [帧序与步幅](timeline.json)

### Windows 原生界面

[Mac / Windows 首次向导](comparisons/ui-welcome.webp) · [动作预览](comparisons/ui-movie-library.webp) · [角色下载](comparisons/ui-download-library.webp) · [旧角色恢复](comparisons/ui-restore-library.webp)

[首次向导](screens/welcome.png) · [卡提拉琴](screens/cart-violin.png) · [莉莉闻百合](screens/movie-library.png) · [未下载莉莉](screens/lily-offline.png) · [恢复旧角色](screens/restore-library.png) · [精简菜单](screens/menu.png)

设置的八个页面依次为 [桌面](screens/settings-1.png)、[运动](screens/settings-2.png)、[聊天](screens/settings-3.png)、[模型](screens/settings-4.png)、[环境](screens/settings-5.png)、[声音与提醒](screens/settings-6.png)、[动作](screens/settings-7.png)、[高级](screens/settings-8.png)。截图使用空白测试档案。

[Windows 验收报告](../../QA-WINDOWS-0.4.2.md) · [安装与回退](../../WINDOWS.md)
