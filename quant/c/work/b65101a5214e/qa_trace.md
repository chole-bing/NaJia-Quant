# Q8 逐字段回溯

- cfg_id: `b65101a5214e`
- template: `pool_selection`
- Q8 结论: PASS
- 无法追溯的槽位: 无

| 槽位 | 值 | 用户原话 | 可追溯 | 系统默认 |
|---|---|---|---|---|
| `universe` | 510300.SH,510500.SH,159915.SZ | 在沪深300、中证500、创业板三只ETF里挑 | ✅ | 否 |
| `direction` | only_long | 只做多 | ✅ | 否 |
| `entry` | CROSS(MA(CLOSE,10),MA(CLOSE,30)) | 10日线上穿30日线就买 | ✅ | 否 |
| `exit` | CLOSE<MA(CLOSE,20) | 收盘跌破20日线卖 | ✅ | 否 |
| `sizing` | full | 池内均分（骨架 TOP_N=5 自动均分） | ✅ | 否 |
| `timeframe` | 1d | 看日线 | ✅ | 否 |
| `filters` | [] | 不加过滤 | ✅ | 否 |
| `costs` | {'commission_rate': 0.0003, 'slippage_ticks': 1} | 按默认成本 | ✅ | 否 |

> 右列出现（空）的槽位，等于系统替用户做了决定。
> 这些行必须在出 official 包之前逐条确认。
