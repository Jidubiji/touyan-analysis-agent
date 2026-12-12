# 多周期分析

用于 Codex 的中文 skill，结合周线背景、日线主结构与 60 分钟辅助确认，研究股票和 ETF 的波段机会。按目标选择周期，默认 1—3 个月。先中性判断结构，再讨论持有与新增仓位。方向未给时按新做多机会评估。

## 安装与更新

请保留完整技能目录，包括判断规则、图表规范和离线核对脚本。已有同名技能时，更新前先比较并备份本地改动。

把下面这句话发给你自己的 Codex。

> 请使用 skill-installer 从 https://github.com/Jidubiji/touyan-analysis-agent/tree/main/skills/multi-timeframe-analysis 安装 multi-timeframe-analysis。安装后告诉我如何调用。如果已有同名技能，先比较内容并说明更新范围。

使用默认 Codex 配置目录、且已具备系统 skill-installer 时，也可以执行以下命令。

```sh
python3 "$HOME/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py" \
  --repo Jidubiji/touyan-analysis-agent \
  --path skills/multi-timeframe-analysis
```

使用自定义 `CODEX_HOME` 时，将安装器路径中的 `$HOME/.codex` 替换为实际配置目录。安装器会在已有同名目录时停止，请先比较本地改动再更新。安装完成后可在下一轮对话调用。

## 调用示例

```text
使用 $multi-timeframe-analysis 完整分析 KO，计划持有 1—3 个月。
请展示周线、日线、60 分钟图，在价格与 MACD 上标注日期、价位、
交叉和前后动量峰谷，并说明当前状态、关键区域与转强或转弱条件。
```

也可以提供已有仓位、成本、计划持仓时间和具体问题，调整观察尺度与条件。

例如，“上次约定日收盘高于前高才触发，今天只有小时线站上。请先复核原条件，再区分持有和加仓，给出改变判断的证据。”复核时需要原方案及对应区间的数据。每次分析留存工作记录，不会在后台持续监控。

## MACD 标注内容

- 三个周期默认都带 MACD 面板，标明参数、零轴、DIF、DEA、柱体定义及最新数值。
- 用同时间轴或竖虚线连接价格与动量，区分价格极值和指标极值的实际发生时间。
- 比较相应价格波段的动量峰谷，标出与判断有关的交叉和中间变化。
- 对接近零的微小交叉、未完成 K 线、最新拐点和背离线索说明确认状态。
- 近期事件密集时，增加价格与 MACD 配对放大图。

## 数据与运行条件

行情来自安装者自己可调用的授权工具或提供的 OHLCV 文件。获取日线、小时线及指标预热历史后，核验复权、时段、交易日和跨周期聚合。缺少某个周期时，输出会说明可用范围及限制。

绘图需要安装者环境中的量化绘图库、中文字体和可用计算工具。可使用 pandas、Matplotlib、TA-Lib，或已核对口径的同类实现。MACD 默认采用收盘价和 DIF−DEA 柱体。

该技能用于行情研究与图表输出。研究结论采用可观察的条件，实际交易与持续监控需要用户明确指令。市场数据服务由安装者自行取得。

## 文件

- [SKILL.md](SKILL.md) 为技能入口。
- [判断与复核](references/decision-rules.md) 说明主结构与局部触发、替代解释、参与位置和旧方案复核。
- [脚本说明](references/structure-audit.md) 提供 [Python 核对工具](scripts/structure_audit.py) 的数据格式和适用范围。
- [MACD 研判与标注](references/macd-annotations.md) 说明对应关系、微小交叉、峰谷比较与检查方法。
- [数据与来源核验](references/data-and-sources.md) 说明行情口径、聚合与计算约定。
- [图表与交付规范](references/charts-and-delivery.md) 说明默认图组、视觉检查和完整输出。

## 验证范围

结构核对只描述当时可见的价格事实和给定条件的状态。选点窗口用于检查敏感性，脚本不提供最优参数、成交保证或收益预测。交易表现需另做含成本与样本外数据的测试。
