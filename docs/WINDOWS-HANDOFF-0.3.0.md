# 可直接发送给 Windows Codex 的提示词

请在这台 Windows 真机上，把现有 Windows 0.2.2 升级为 Codex Pet Plus 0.3.0。仓库为 https://github.com/cbhhhhhhh/cartethyia-codex-pet 。先保留本机未提交的工作，拉取 main 和所有标签，从 v0.3.0 读取已发布 Mac 版源码、角色包和 QA，使用独立分支开发。以 Mac 正常入口的行为作为 Windows 验收标准。保留 Windows 原生窗口、系统凭据库和安装器。请直接实施、验证及发布。

1. 阅读 docs/RELEASE-0.3.0.md、docs/CHARACTER-PACKS.md、docs/QA-0.3.0.md、tests/test_characters030.py、tests/native030/main.swift 及 Windows 0.2.2 验收。对照 src/Characters.swift、Onboarding.swift、Host.swift、ModelSettings.swift、broker.py、characters.py 与两个 art/pets 角色目录，先记录逐项 parity 表。
2. 从 pack-cartethyia-v1.0.0 和 pack-lily-v1.0.0 两个独立 Release 下载角色包。这两份 1.0.0 素材也随 Mac DMG 提供。先对照 characters/index.json 核对整包 SHA-256，再逐文件核对包内清单。每角 109 种独立点播动作、10 张插画、9 种基础状态、16 向注视、角色专属动作别名、不同的气泡词和人设。逐项对齐帧序、时长、运动、摆放、拖甩碰撞、右键菜单、配图选取、睡眠、工作动作、通知及流式气泡。角色预览播放选中动作，预览时当前桌宠与真实任务状态照常工作。
3. 角色库存档、原子导入、校验、防止降级和同版本冲突、单角色更新、独立记忆和用户设定与 Mac 一致。Windows 路径、文件锁及原子替换须实测。A 回答一半切到 B，再回到 A，确认迟到的分片、附件、动作、气泡和聊天记录不串角色。工作 ledger 与主回合生命周期跨角色保留，子 agent 结束不触发主任务完成。
4. 首次引导选择角色、桌面/Codex/两处/隐藏、工作提醒/Codex 账户/API，并注册本机 Codex 插件。新装默认仅提醒。移除本地 GGUF/llama 文本和视觉部署、下载与设置。旧本地档案保留自定义人设和聊天，明确选择服务前不发送。旧文件只由用户手动清理。API 密钥走 Windows 凭据管理器或环境变量；用回环服务验证模型及流式图片请求。保留已选择的 Codex/API 设置。
5. 用真实 Windows 0.2.2 安装包先建带人设、图片、历史、快捷键与待办的档案，验证覆盖升级、卸载和回滚。再做空机安装。用最终安装器在真机图形会话测菜单、托盘、独立预览、窗口跟随、慢拖/快甩、睡眠、工作/审批/中断/真实结束、清除记忆与两角切换。复用可移植测试。保持同一 GUI 和 broker 连续存活至少 3600 秒，记录 PID、RSS/CPU 样本、端点响应及可复核的增长趋势。无法测到的硬件项如实注明。只用合成数据记录 QA。
6. 全部通过后，将 Windows x64 安装包和独立 Windows SHA-256 文件补到现有 v0.3.0 Release，以新提交完善 main。保留现有标签、Mac DMG、校验和及两个角色包 Release。同步更新中英文 README、Release 说明和 Windows 验收记录，下载已发布的安装包重新核对 SHA-256。最后报告安装包与校验链接、提交、真机测试和一小时测量结果。任何未通过的发布门槛请修好并重测。
