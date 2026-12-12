# 结构核对脚本

[structure_audit.py](../scripts/structure_audit.py) 只读本地文件，用 Python 3.9 及以上标准库。以下路径相对技能目录，行情和结果放在本次工作目录。脚本不联网、不选交易方向、不推定成交。没有规范数据时按实际证据手工核验，勿填造 K 线。

## 输入与时间

一个 CSV 对应一个标的、周期、价格口径，UTF-8 编码。先按[数据核验规范](data-and-sources.md)检查交易日、缺口、时段、复权和完整性。脚本不推算交易所日历。以下是格式示例。

```csv
symbol,period,basis,end,open,high,low,close,complete
DEMO.US,1d,USD_RTH_v1,2025-01-02,99,102,98,100,true
DEMO.US,1d,USD_RTH_v1,2025-01-03,101,104,100,103,true
DEMO.US,1d,USD_RTH_v1,2025-01-06,103,105,101,104,true
```

- 必填 symbol、period、end、high、low、close、complete。可附 open、volume。basis 是统一口径标识，复核计划时必填，包含币种、时段、复权与锚点。输入保留原始精度。
- 日、周、月用 1d、1w、1mo 等，end 为实际最后交易日，使用 YYYY-MM-DD。日内用 60m、4h 等，end 为带时区偏移的真实收盘时间，如 2025-01-02T10:30:00-05:00。先把开盘标签按交易日历转换，考虑夏令时、早收市和尾部短 K 线。
- 按时间严格递增，complete 用 true/false 或 1/0。排除末尾未完成 K 线，遇到中间未完成、时间重复、字段冲突或不合法价格时先处理原数据。历史截面用当时已收完的 K 线，不能用当前尚未收完的周线补历史确认。

## 使用与输出

```sh
python3 scripts/structure_audit.py bars.csv --windows 2 5
python3 scripts/structure_audit.py bars.csv --as-of 2025-01-03
python3 scripts/structure_audit.py bars.csv --history
python3 scripts/structure_audit.py bars.csv --plan plan.json
```

默认输出最新完整 K 线的 JSON。可用 --as-of 限制截至时间，核对实际输出 end 是否满足需要。--history 逐根输出 JSON 行，与 --plan 互斥。

- 窗口 k 的高点严格高于左右各 k 根最高价，低点严格低于左右各 k 根最低价。并列不算，缺足够历史则尚无点。参数默认 2、5，仅作尺度对照。
- 每个窗口的 high、low 各有 prior，按时间列出前一根收盘时已确认的最近至多两个点。at 是极值所在 K 线的结束标签，known_at 是第 k 根右侧 K 线的收盘。confirmed_now 是本根刚确认、可用于下一根的新点。描述收盘后结构时纳入新点，复核本根事件时只用 prior。候选点另标待确认。
- position 是收盘相对 prior 最后一项的位置。cross 对高点为前收 ≤ 前高 < 本收，对低点为前收 ≥ 前低 > 本收。last_cross 是该参考点启用后的最近一次同向穿越，后来可能已退回。null 表示没有相应记录。价格输出为十进制字符串。脚本报告原始极值，不强制高低点交替，不代选主边界。

## 可选的原方案复核

只对事前记录且完全符合以下定义的方案使用。plan.json 示例与上方格式示例配套，数值只用于演示。

```json
{
  "symbol": "DEMO.US", "period": "1d", "basis": "USD_RTH_v1",
  "as_of": "2025-01-02", "side": "long",
  "trigger": "102", "invalid": "98", "expires": "2025-01-06",
  "retest": false
}
```

基准收盘必须在两条不同边界之间，含等号。as_of 必须有对应完整 K 线，从下一根开始。expires 是最后允许触发的真实收盘，含当根。先检查失效，再看触发，最后判断到期。尚未到期可复核到当前。触发后仍检查失效到数据截止。首次取消、过期或失效后不自动重启。

- long 要求收盘严格高于 trigger，收盘严格低于 invalid 则失效。short 反向。仅触及不算越过。
- retest 缺省为 false。设为 true 时，先收盘突破，随后第一根低点触及或越过触发线的 K 线必须收回线上方，做空对称。该规则不另要求再突破。首根回测未守住就取消，未回测则继续等待至到期。突破当根不能兼作后续回踩。
- review 中 pending 为未触发，waiting_retest 为等回踩，triggered 为已触发且未失效，cancelled 为触发前取消，expired 为到期未触发，failed 为触发后失效。分别保留 break_at、triggered_at、ended_at 和 reason。
- 多线区域、动态均线、已有仓位的特殊退出规则、额外回踩转强条件或盘中先后路径按原规则另行复核。不要把复杂条件简化成上述模板再声称已验证。
