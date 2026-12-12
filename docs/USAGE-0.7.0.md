# 用量统计与隐私 / Usage and privacy

## 从气泡看到任务明细

回合结束、失败且取得数据时，点气泡里的用量条即可打开该主回合的详情。下方「打开对应会话」仍回到 Codex。错过气泡时，可点「工作中心」对应任务右侧的图表图标，或打开「设置 → 用量统计 → 任务」。关闭「结束时附用量」只隐藏气泡中的统计条。

![任务用量示例](qa/0.7.0/receipt.png)

用量页支持今天、近 7／30／90 天和最长 93 天的自定义区间。点顶部数字切换每日趋势，按应用、供应商、模型和可用的状态码筛选。选择具体供应商和模型可手动设置每百万 token 的美元单价。表格右侧的列按钮展开首字、总耗时、速度等字段。缺失值显示为「—」，部分覆盖的合计带星号。

| 指标 | 如何读取 |
| --- | --- |
| 请求 | Codex 统计累积计数发生变化且含单次用量的记录。同一次采样重复出现只算一次。桌宠按发起的 API 请求或 Codex 回合记，失败重试另计。模型调用前的参数检查不计。日志以外的 HTTP 调用无法还原。 |
| 新增输入 | 总输入扣除已报告的缓存读取。上游没有报告命中量时，不把未知当零。 |
| 缓存命中率 | 有缓存记录的请求命中 token 总量除以这些请求的总输入。不能把各次百分比直接平均。 |
| 输出和总量 | 采用上游总量。推理是输出的子集，缓存命中是输入的子集，二者都不再额外累加。 |
| 费用 | 气泡使用随程序提供的离线 API 单价快照。统计页可对某个供应商和模型单独填写单价，仅作用于该页。自定义 API 按用户提供的价格计算，避免把其他供应商的同名模型套入内置价格。无法定价的记录仍保留请求和 token。订阅额度、优惠、不同服务商账单请分别核对。 |
| 首字、响应时间、状态码 | 桌宠在模型通道提供信息时记录，速度用输出 token 除以整次调用耗时。Codex 会话通常没有这些 HTTP 细节。 |

**示例**　图中新增输入 12,882，缓存命中 34,560，输出 582。因此总输入 47,442，总量 48,024，显示为 48.0K，缓存命中率约 72.8%。截图来自隔离测试数据。

## 数据从哪里来

- 实时气泡使用本地工作事件。只有主回合结束能生成该回合的通知。子智能体用量需要明确归属才合并。继承前缀、重复回报、桌宠自己的 Codex 线程都排除在主任务之外。晚到的用量可以更新已显示的同一张卡片。
- 统计页独立读取 `CODEX_HOME` 下的 `sessions` 和 `archived_sessions`，默认根目录是 `~/.codex`。桌宠调用从升级后开始记录。统计目录为 `~/Library/Application Support/CodexPetPlus/metrics-070`。缓存包含时间、主机本地的会话与回合标识、模型和计数等，不复制提示词、工具正文或密钥。无需安装其他统计程序。
- 以 Mac 本机日期归档，跨午夜的请求归入各自日期。按任务过滤仍受日期范围限制。远程监控仅显示状态。断档、未归属的子任务、被删除的日志、超出范围的请求会使当前气泡与历史页有所差异。
- 如需清理统计缓存，请先退出桌宠，再备份并移走上述统计目录。桌宠自身统计和自定义单价也会随之移走。再次查询可从仍然存在的 Codex 文件重建索引。

## English

Click the usage strip on a finished turn, the chart button on a local work row, or open Settings → Usage. The four headline metrics switch the daily chart. Filter by time, app, provider, model or reported HTTP status. Select one provider and one model to edit rates on the dashboard.

A recorded Codex request requires a changed cumulative counter and a valid per-call observation. Companion calls count actual attempts. Uncached input excludes cache hits. Cache rate is weighted by input for requests that reported cache use. Output already includes reasoning. Child requests join a task only with explicit attribution. A child ending never closes its parent. Unknown fields use a dash and partial totals may carry an asterisk. Offline API estimates do not measure subscription charges or quota.

The local index reads Codex session files and the companion's own call counters. No separate tracking application is required. It stores counters and identifiers. Message bodies, credentials and remote SSH usage are excluded. Missing logs, date limits and unassigned child turns affect coverage.
