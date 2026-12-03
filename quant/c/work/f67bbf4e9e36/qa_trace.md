# Q8 逐字段回溯

- cfg_id: `f67bbf4e9e36`
- template: `single_timing`
- Q8 结论: PASS
- 无法追溯的槽位: 无

| 槽位 | 值 | 用户原话 | 可追溯 | 系统默认 |
|---|---|---|---|---|
| `universe` | 510300.SH | 沪深300ETF | ✅ | 否 |
| `direction` | only_long | 只做多 | ✅ | 否 |
| `entry` | CROSS(MA(CLOSE,20),MA(CLOSE,30)) | 双均线金叉买死叉卖 | ✅ | 是 |
| `exit` | CROSS(MA(CLOSE,30),MA(CLOSE,20)) | 双均线金叉买死叉卖 | ✅ | 是 |
| `sizing` | full | 满仓 | ✅ | 否 |
| `timeframe` | 1d | 日线 | ✅ | 否 |
| `filters` | ['CLOSE>MA(CLOSE,60)'] | 加趋势过滤 | ✅ | 是 |
| `costs` | {'commission_rate': 0.00025, 'slippage_ticks': 1} | 按默认成本 | ✅ | 否 |

> 右列出现（空）的槽位，等于系统替用户做了决定。
> 这些行必须在出 official 包之前逐条确认。
