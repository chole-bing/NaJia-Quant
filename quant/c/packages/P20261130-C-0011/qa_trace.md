# Q8 逐字段回溯

- cfg_id: `214e56c9fb14`
- template: `single_timing`
- Q8 结论: PASS
- 无法追溯的槽位: 无

| 槽位 | 值 | 用户原话 | 可追溯 | 系统默认 |
|---|---|---|---|---|
| `universe` | 510300.SH | 就做510300这只ETF | ✅ | 否 |
| `direction` | only_long | 只做多 | ✅ | 否 |
| `entry` | CROSS(MA(CLOSE,8),MA(CLOSE,34)) | 8日线上穿34日线买 | ✅ | 否 |
| `exit` | CLOSE<MA(CLOSE,34) | 收盘跌破34日线卖 | ✅ | 否 |
| `sizing` | full | 满仓 | ✅ | 否 |
| `timeframe` | 1d | 看日线 | ✅ | 否 |
| `filters` | [] | 没有过滤 | ✅ | 否 |
| `costs` | {'commission_rate': 0.0003, 'slippage_ticks': 1} | 按默认成本 | ✅ | 否 |

> 右列出现（空）的槽位，等于系统替用户做了决定。
> 这些行必须在出 official 包之前逐条确认。
