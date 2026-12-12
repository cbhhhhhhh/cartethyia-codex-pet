<p align="center">
  <a href="README.md" lang="zh-CN">简体中文</a> · <a href="README.en.md" lang="en">English</a>
</p>

<p align="center"><img src="art/PetPlus.png" width="112" height="112" alt="Codex Pet Plus"></p>

<h1 align="center">Codex Pet Plus · 鸣潮桌面伙伴</h1>

<p align="center">让卡提希娅住进桌面。写代码时，她会帮你留意 Codex 的进度。等结果时，点一段小提琴吧。</p>

<p align="center"><a href="https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.7.0"><img alt="Mac 0.7.0" src="https://img.shields.io/badge/macOS-0.7.0-47746c?style=flat-square"></a> <a href="https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.4.3"><img alt="Windows 0.4.3" src="https://img.shields.io/badge/Windows-0.4.3-48679a?style=flat-square"></a> <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/code-MIT-b28353?style=flat-square"></a></p>

<p align="center"><a href="https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases">所有版本</a> · <a href="docs/INSTALL-macOS.md">Mac 安装指南</a> · <a href="docs/WINDOWS.md">Windows 手册</a> · <a href="CHANGELOG.md">版本记录</a></p>

## 📸 界面预览

<p align="center"><img src="docs/qa/0.7.0/home.png" width="836" alt="卡提希娅的首页"></p>

<table>
<tr><td width="50%"><img src="docs/qa/0.7.0/work.png" alt="Work center"><br><b>工作中心</b> · 先看哪件事在等你回复</td>
<td width="50%"><img src="docs/qa/0.7.0/usage.png" alt="Usage"><br><b>用量统计</b> · 从每日总量看到单次请求</td></tr>
<tr><td><img src="docs/qa/0.7.0/memories.png" alt="Journal"><br><b>陪伴日记</b> · 想记住什么，由你确认</td>
<td><img src="docs/qa/0.7.0/shorekeeper.png" alt="Shorekeeper"><br><b>守岸人</b> · 换一位伙伴，也换一种配色</td></tr>
</table>

以上为 Mac 应用实拍，任务、聊天与用量均为示例数据。另见 [动作图鉴](docs/qa/0.7.0/shows.png) · [插画收藏](docs/qa/0.7.0/art.png) · [专注](docs/qa/0.7.0/focus.png) · [存储与更新](docs/qa/0.7.0/storage.png) · [Windows 回复气泡](docs/windows-qa/reply.png)

## ✨ 功能预览

<p align="center"><img width="812" src="docs/qa/0.7.0/gestures.jpg" alt="七位角色的摸头反应"></p>

### macOS 0.7.0

- **七位桌面伙伴**　卡提随应用安装。莉莉、弗洛洛、菲比、达妮娅、守岸人和西格莉卡按需下载。每个新版角色包都有 59 段影片，含 20 项点播和 16 向注视。试试在头顶来回轻划两下，或把她放在屏幕边缘。
- **陪伴日记**　可以调节主动程度、收藏动作和插画、把对话保存为记忆。记忆建议默认关闭，开启后逐条确认。五个相处阶段记录共同经历，离线不扣分，动作始终开放。
- **工作与专注**　角标提示待回复、审批和异常。工作中心按主回合展示进度，子任务不会独立报喜。计时器可以关联待办，会议模式暂时隐藏桌宠，回来后查看离开简报。远程 Codex 快照需逐台授权。
- **独立用量统计**　点回合气泡里的用量条，查看新增输入、缓存命中、输出和记录到的请求。在「设置 → 用量统计」切换每日趋势、任务、供应商和模型。费用按 API 等价单价估算，未定价单独标出。账户额度、实际账单另计。
- **本地互动**　预设台词无需模型。开启模型聊天或模型碎碎念后，会将所选上下文发给 Codex 或兼容 API。Mac 可切换简体中文和英文界面，角色台词、动作名及部分诊断保留中文。

[三个开发节点的变化](docs/RELEASE-0.7.0.md) · [统计口径](docs/USAGE-0.7.0.md) · [动画与真机验收](docs/QA-0.7.0.md)

### Windows 0.4.3

Windows 只内置标准画质卡提，网页舞台共用标准轨。每位角色可选便携 2K 桌面播放，或另存透明 MOV 原片。进入「设置 → 高级」管理存储、更新、迁移与连接诊断。请妥善保管未加密的 `.petbackup`。[七位角色的 Windows 实录与 Mac 对照](docs/qa/windows-0.4.3/README.md)

## 🔌 Codex 插件功能

本地插件 **pet-plus** 通过 Codex hooks 接收回合、工具和审批事件，桌宠据此切换动作。可在 Codex「设置 → Hooks」审阅插件的命令。插件还提供三个可在 Codex 对话中调用的本地 MCP 工具。

| 工具 | 用途 |
| --- | --- |
| `pet_status` | 读取主档案中桌宠最近观察到的工作状态。 |
| `pet_remind` | 新建到时提醒，接收提醒文字和带时区的到期时间，可关联当前 Codex 会话。 |
| `pet_complete` | 使用创建提醒时返回的 ID，把指定待办标为完成。 |

> 试着在 Codex 里说：「用 pet-plus 在 20 分钟后提醒我检查测试结果，并关联到这个对话。」

## 💻 系统要求

| 平台 | 系统要求 | 版本 |
| --- | --- | --- |
| Mac | Apple Silicon · macOS 27.2+ | **0.7.0** |
| Windows | x64 · Windows 10 1809 (17763)+ / Windows 11 | **0.4.3** |

接收工作事件需要安装支持本地插件的 Codex。Windows N 版还需 Media Feature Pack。

## 📥 安装

| 平台 | GitHub Releases 下载 | 校验文件 |
| --- | --- | --- |
| macOS | [Codex Pet Plus 0.7.0 · DMG](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.7.0/Codex-Pet-Plus-0.7.0-macOS-arm64.dmg) | [SHA-256](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.7.0/Codex-Pet-Plus-0.7.0-macOS-arm64.dmg.sha256) |
| Windows x64 | [下载 Windows 0.4.3 · 224.1 MiB](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.3/Codex-Pet-Plus-0.4.3-Windows-x64-Setup.exe) | [Windows SHA-256](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.3/Codex-Pet-Plus-0.4.3-Windows-x64-Setup.exe.sha256) |

**Mac**　核对 SHA-256，退出旧桌宠并备份资料。打开 DMG，把应用拖入「应用程序」或替换原位置的副本。从安装位置启动，再按向导连接 Codex。已有选装角色在角色库分别更新。使用本地 ad hoc 签名，未经 Apple 公证。[安装、回退与卸载](docs/INSTALL-macOS.md)

**Windows**　退出所有桌宠窗口并备份资料。核对 SHA-256 后双击 EXE，用同一账户将原目录中的 0.4.2 升级到 0.4.3。升级保留人设、模型设置、聊天、记忆、快捷键和待办。安装器未签名，Windows N 版需要 Media Feature Pack。开始菜单再次打开应用会显示设置。卸载入口位于「设置 → 应用 → 安装的应用」。[Windows 安装、回退与卸载](docs/WINDOWS.md) · [Windows 真机验收](docs/QA-WINDOWS-0.4.3.md)

## 🗂️ 项目结构

```text
art/         角色图集、应用图标、动作清单和透明动画帧
characters/  离线角色库、可下载角色包源文件、公开更新目录与校验值
  film/      卡提整段动画的时间轴、收势点和生成配方
src/         macOS 原生窗口，以及事件、聊天与提醒服务
  Journal.swift     角色日记、长期记忆和互动
  Work.swift        任务、专注和会议控制
  metrics.py        本机请求计数和用量汇总
  maintenance.py  Mac 资源安装、存储与连接诊断
  vault.py        跨设备档案备份与恢复
  distribution.py 签名目录、下载与续传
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
