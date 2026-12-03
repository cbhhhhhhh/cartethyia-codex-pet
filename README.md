<p align="center">
  <a href="README.md" lang="zh-CN">简体中文</a> · <a href="README.en.md" lang="en">English</a>
</p>

<p align="center"><img src="docs/v21-icon.png" width="112" height="112" alt="卡提希娅桌宠图标"></p>

<h1 align="center">Codex Pet Plus · 鸣潮桌面伙伴</h1>

<p align="center">在桌面上和《鸣潮》角色聊天，看她们用各自的动作回应 Codex 的工作进度。</p>

<p align="center">
  <img src="https://img.shields.io/github/v/release/cbhhhhhhh/cartethyia-codex-pet?style=flat-square&amp;label=release&amp;color=476b5e" alt="最新版本">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b89a58?style=flat-square" alt="代码许可证 MIT"></a>
</p>

## 📸 界面预览

<p align="center"><img src="docs/qa/0.4.0/movie-library.png" width="660" alt="卡提希娅的动作预览与角色版本切换"><br><sub>在角色库里试播动作、查看 2K 原片，或切回经典版。</sub></p>

<table width="100%">
  <tr>
    <td align="center" valign="bottom" width="50%">
      <img src="docs/qa/0.2.2/composer.png" width="310" alt="卡提头顶的输入框，可输入文字或附上图片"><br>
      <strong>头顶聊天输入框</strong><br><sub>macOS 0.2.2</sub>
    </td>
    <td align="center" valign="bottom" width="50%">
      <img src="docs/windows-qa/reply.png" width="310" alt="Windows 桌宠的回复气泡，内有角色插画、回复与朗读按钮"><br>
      <strong>带角色插画的回复</strong><br><sub>Windows 0.1.0</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="bottom" width="50%">
      <img src="docs/qa/0.2.2/work-details.png" width="310" alt="卡提抱着打字机，工作详情显示演示工具、耗时和 1/2 计划进度"><br>
      <strong>右键查看工具、耗时与计划</strong><br><sub>macOS 0.2.2</sub>
    </td>
    <td align="center" valign="bottom" width="50%">
      <img src="docs/qa/0.2.2/action-cue.png" width="310" alt="卡提提起裙边行礼，气泡里写着「请收下小骑士的敬意。」"><br>
      <strong>点播行礼时的台词</strong><br><sub>macOS 0.2.2</sub>
    </td>
  </tr>
</table>

## ✨ 功能预览

<p align="center"><img src="docs/qa/0.4.0/cartethyia.png" width="900" alt="卡提新版动作实帧"></p>

[看卡提从拉琴换到写手记的 Mac 实录](docs/qa/0.4.0/handoff.mp4) · [工作与审批](docs/qa/0.4.0/work.mp4) · [入睡和醒来](docs/qa/0.4.0/sleep.mp4) · [全部 35 段 2K 演示](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.0/Cartethyia-0.4.0-preview.mp4) · [上一版七人点播实录](docs/qa/0.3.2/window-seven.mp4)

| 功能 | 在桌面上怎么玩 |
| --- | --- |
| 桌面互动 | 慢拖，把卡提放在屏幕中间；按住她快速画圈再松手，看她飞向屏幕边缘并反弹。角色周围的透明区域可以点穿。 |
| 工作播报 | 思考、使用工具、等待审批和任务结束各有对应动作。点完成气泡可以回到关联的 Codex 会话。0.2.0 会等主回合结束再庆祝，子智能体完成时主任务仍可继续。 |
| 角色库、动作与配图 | 内置卡提与莉莉。Mac 还可独立下载五位角色。每位角色各有配图、动作、人设和聊天记录。 |
| 聊天与碎碎念 | Mac 新装默认仅工作提醒。在设置中选择 Codex 账户或兼容 API 后可以流式聊天、打断回复。人设与记忆按角色保存。 |
| 安静陪伴 | 碎碎念默认关闭。开启后可以设定间隔和安静时段，专注或静音时会暂停。不同宠物档案各自保存人设和记忆。 |
| 额度与用量 | 0.2.0 的「账户额度」显示剩余比例和重置时间。「当前任务用量」可分别查看主任务、子会话及桌宠自己的 token，积分与金额以官方接口实际返回的数据为准。 |

**Mac 0.4.0 · 卡提动画重制**　试着在卡提拉琴时点播写手记。她会先收琴，再拿起纸笔。工作和睡觉可以持续，不必反复起身。角色库可以查看、保存 2048 × 2048、24 帧/秒的透明原片。桌面默认播放同源 512 版本，可在「设置 → 动作」启用 2K。想用原来的动作，可在角色库切回经典版。七人共用精简菜单，另外六位角色沿用各自的动画。

[本版说明](docs/RELEASE-0.4.0.md) · [Mac 验收](docs/QA-0.4.0.md) · [动画制作](scripts/film/README.md)

**macOS 0.3.2**　七位角色的 698 段点播可以从空手起势、收好道具回到待机，或在半途接另一段。每只手臂从肩口到指尖使用连续原画，衣领自然盖住肩口，站姿双脚朝前，抬脚时由另一条腿支撑。卡提拉琴保留 7.05 秒的节奏。[版本说明](docs/RELEASE-0.3.2.md) · [Mac 验收与动作演示](docs/QA-0.3.2.md)

**macOS 0.3.1**　卡提与莉莉重新编排了起势、停留和收势。桌面、预览和本地网页舞台按相同的逐帧时间表播放，动作接续时保持线稿清晰。[版本说明](docs/RELEASE-0.3.1.md) · [Mac 验收记录](docs/QA-0.3.1.md)

**macOS / Windows 0.3.0**　两种安装包都内置两位角色。角色库里可以让莉莉先演示「轻转玻璃滴管」，再决定是否切换。切回卡提时，她仍记得你们之前聊过的事。[版本说明](docs/RELEASE-0.3.0.md) · [Mac 验收记录](docs/QA-0.3.0.md) · [Windows 验收记录](docs/QA-WINDOWS-0.3.0.md)

**macOS / Windows 0.2.2**　在 Codex 窗内可以慢拖停住、画圈甩出和撞壁。109 段动作现在有六种时长，最长的小提琴演奏为 15.5 秒。聊天按语境选图，碎碎念先抽图再说话，工作气泡显示当前步骤。设置支持粘贴多行人设和关闭显示。Windows x64 安装包已通过真机验收。[本版说明](docs/RELEASE-0.2.2.md) · [Mac 验收记录](docs/QA-0.2.2.md)

<p align="center">
  <img src="docs/qa/0.2.2/art-comparison.webp" width="710" alt="待机、行礼、小提琴、工作四组，同尺寸对比。上排 0.2.1，下排 0.2.2。"><br>
  <sub>同尺寸角色对比。上排为 0.2.1，下排为 0.2.2。</sub>
</p>

## 🔌 Codex 插件功能

本地插件 **pet-plus** 通过 Codex hooks 接收回合、工具和审批事件，桌宠据此切换动作。可在 Codex「设置 → Hooks」审阅插件的命令。插件还提供三个可在 Codex 对话中调用的本地 MCP 工具。

| 工具 | 用途 |
| --- | --- |
| `pet_status` | 读取主档案中桌宠最近观察到的工作状态。 |
| `pet_remind` | 新建到时提醒，接收提醒文字和带时区的到期时间，可关联当前 Codex 会话。 |
| `pet_complete` | 使用创建提醒时返回的 ID，把指定待办标为完成。 |

> 试着在 Codex 里说：「用 pet-plus 在 20 分钟后提醒我检查测试结果，并关联到这个对话。」

## 💻 系统要求

| 平台 | 当前发行版 | 系统与架构 | 已验证环境 |
| --- | --- | --- | --- |
| macOS | **0.4.0** | macOS 27.2 或更新版本，Apple Silicon（M 系列芯片） | Apple M4，macOS 27.2.1 |
| Windows | **0.3.0** | Windows 10 1809（17763）及以上、Windows 11，x64 | Windows 11 专业版，版本 22631，x64 |

工作提醒与插件工具需要本机 Codex 支持本地插件。仅工作提醒无需语言模型。开启聊天后，所选通道会收到当前角色的人设、近期消息与主动添加的附件。

## 📥 安装

| 系统 | 当前安装包 | 校验文件 |
| --- | --- | --- |
| Windows x64 | [下载 Windows 0.3.0 安装包](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.3.0/Codex-Pet-Plus-0.3.0-Windows-x64-Setup.exe) | [Windows SHA-256](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.3.0/SHA256SUMS-Windows.txt) |
| Mac · Apple Silicon | [下载 Mac 0.4.0 DMG](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.0/Codex-Pet-Plus-0.4.0-macOS-arm64.dmg) | [Mac SHA-256](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.0/Codex-Pet-Plus-0.4.0-macOS-arm64.dmg.sha256) |

**macOS**　打开 DMG，把 **Codex Pet Plus** 拖入「应用程序」，从那里启动。升级时先退出桌宠，替换原位置的 App。首次向导负责连接本机 Codex，并让你选择角色、摆放位置和聊天方式。本版采用本地签名。[Mac 安装与卸载](docs/INSTALL-macOS.md) · [0.4.0 验收](docs/QA-0.4.0.md)

**Windows**　双击 EXE 安装到当前账户。从 0.2.2 直接覆盖升级会保留人设、模型设置、聊天、记忆、快捷键和待办。首次设置中可选择角色和显示位置。从开始菜单再次打开 Codex Pet Plus 可进入七页设置。卸载入口在 Windows「设置 → 应用 → 安装的应用」。[Windows 使用手册](docs/WINDOWS.md) · [Windows 真机验收](docs/QA-WINDOWS-0.3.0.md) · [Windows 设置截图](docs/qa/windows-0.3.0/settings/README.md)

**[前往 GitHub Releases](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases)**

**独立角色包**　[卡提希娅 2.0.0](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/pack-cartethyia-v2.0.0) · [莉莉 1.2.1](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/pack-lily-v1.2.1) · [弗洛洛 1.1.1](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/pack-phrolova-v1.1.1) · [菲比 1.1.1](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/pack-phoebe-v1.1.1) · [达妮娅 1.1.1](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/pack-denia-v1.1.1) · [守岸人 1.1.1](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/pack-shorekeeper-v1.1.1) · [西格莉卡 1.1.1](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/pack-sigrika-v1.1.1) · [Pack format / 角色包格式](docs/CHARACTER-PACKS.md)

Mac 安装包已含卡提 2.0.0，无需另装模型或角色包。Windows 下载保留已发布版本，在新版播放器适配前请继续使用原有角色目录。[Windows 同步说明](docs/WINDOWS-HANDOFF-0.4.0.md)

## 🗂️ 项目结构

```text
art/         角色图集、应用图标、动作清单和透明动画帧
characters/  离线角色库、可下载角色包源文件、公开更新目录与校验值
  film/      卡提整段动画的时间轴、收势点和生成配方
src/         macOS 原生窗口，以及事件、聊天与提醒服务
  mcp.py     pet-plus 的三个 MCP 工具
  web/       可选的本地网页舞台和气泡插画
windows/     Windows 原生窗口、命名管道和 Inno Setup 安装器
scripts/     macOS 构建、打包、插件注册和验收脚本
examples/    桌宠配置与自定义动作包示例
tests/       回合归属、聊天、用量和桌面交互测试
docs/        使用手册、发行说明、平台验收记录与截图
```

[macOS 使用手册](docs/GUIDE-macOS.md) · [Windows 使用手册](docs/WINDOWS.md) · [架构与接口](ARCHITECTURE.md) · [版本记录](CHANGELOG.md)

## 📄 开源协议

项目原创程序代码采用 **MIT 许可证**。本项目中的七位角色来自库洛游戏《鸣潮》，角色插画、图标与衍生动画的权利归相应权利人。随包运行时、模型及第三方组件各自适用其许可证。[MIT 全文](LICENSE) · [素材与依赖署名](NOTICE) · [Windows 第三方许可](windows/THIRD-PARTY.txt)
