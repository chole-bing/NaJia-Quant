# Q8 逐字段回溯

- cfg_id: `75023b33be1d`
- template: `single_timing`
- Q8 结论: PASS
- 无法追溯的槽位: 无

| 槽位 | 值 | 用户原话 | 可追溯 | 系统默认 |
|---|---|---|---|---|
| `universe` | 510500.SH | 就做510500这只ETF | ✅ | 否 |
| `direction` | only_long | 只做多 | ✅ | 否 |
| `entry` | CLOSE>REF(HHV(CLOSE,40),1) | 收盘价突破前1天的40日最高价就买 | ✅ | 否 |
| `exit` | CLOSE<MA(CLOSE,10) | 收盘跌破10日均线卖 | ✅ | 否 |
| `sizing` | full | 满仓 | ✅ | 否 |
| `timeframe` | 1d | 日线 | ✅ | 否 |
| `filters` | [] | 没有过滤条件 | ✅ | 否 |
| `costs` | {'commission_rate': 0.0003, 'slippage_ticks': 2} | 佣金按默认，滑点2个跳 | ✅ | 否 |

> 右列出现（空）的槽位，等于系统替用户做了决定。
> 这些行必须在出 official 包之前逐条确认。
