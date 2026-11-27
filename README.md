# 中国公募 REITs 数据库（开源版）

把中国公募 REITs 做成**可溯源、可增厚**的本地 SQLite 库：基金 → 底层资产 → 三年运营 → 季报财务 → 日行情 → 公告原文。
全部走**免费公开源**，每个数字都能回到招募说明书/季报的原文页。

> 想先看全貌？读《[把中国公募 REITs 装进一张表](article_20261127/REITs数据库介绍_20261127.html)》（自包含 HTML，8 张真实截图，离线可开）
>
> 数据截止：行情 **2026-11-27** · 季报 **2026Q3** · 公告 2026-11-28（预披露）· 基金主数据 2026-11-27
> 覆盖：**143 只基金**（100 已上市 / 42 申报 / 1 发售中）· **196 个底层资产** · 56,029 行日行情 · 10,403 条公告 · 1,251 行中证 REITs 指数 · 100 张研究卡

## 目录

| 表 | 行数 | 覆盖 | 说明 |
|---|---|---|---|
| `reit_fund` | 143 | — | 基金主数据、状态机（filing→review→registered→offering→established→listed→delisted） |
| `reit_asset` | 196 | 97 只 | 底层资产：面积/评估值/Cap Rate/出租率/租金/主力租户 |
| `reit_asset_hist` | 561 | 88 只 | 三年出租率/租金/收缴率（招募书「经营情况」表） |
| `reit_quote` | 56,029 | 100 只 | 日行情 2021-06-21~2026-11-27，含换手率 54,559 行、溢价率 |
| `reit_doc` | 10,403 | 101 只 | 公告索引（招募书/季报/年报/上市公告/分红/扩募），带 PDF 直链 |
| `reit_fin` | 322 | 91 只 | 季报财务：收入/EBITDA/可供分配/分派率 |
| `reit_ops` | 322 | 91 只 | 季报运营：出租率/租金/收缴率 |
| `reit_forecast` | 56 | 32 只 | 招募书预测可供分配与分派率（2026/2027） |
| `reit_share` | 106 | 90 只 | 期末份额 + 战配限售解禁 |
| `reit_index` | 1,251 | — | 中证 REITs（收盘）指数 932006 |

## 快速开始

```bash
git clone <this-repo> && cd <repo>
pip install pandas pymupdf            # pymupdf 仅抽取 PDF 时需要

# 用仓库自带的快照（数据/raw/）一行重建数据库
python3 pipeline/import_raw.py
# -> db/reits.db（约 11MB，71,684 行）
```

重建后可跑自带的体检与门控：

```bash
python3 pipeline/check_invariants.py   # 9 条结构门控（状态机/外键/代码唯一）
python3 pipeline/audit.py              # 20 项基础体检（行情/公告/事件/一致性）
```

### 查两条

```bash
sqlite3 db/reits.db "
SELECT f.short_name, o.occupancy, o.rent_psm, o.collect_rate
FROM reit_ops o JOIN reit_fund f USING(fund_code)
WHERE o.period='2026Q3' AND o.occupancy IS NOT NULL
ORDER BY o.occupancy DESC LIMIT 10;"
```

```bash
sqlite3 db/reits.db "
SELECT fund_code, trade_date, close, turnover
FROM reit_quote WHERE trade_date=(SELECT MAX(trade_date) FROM reit_quote)
ORDER BY amount DESC LIMIT 10;"
```

## 更新数据

完整的分层更新机制见 [`REITs数据更新机制_20261102.md`](REITs数据更新机制_20261102.md)；一键入口：

```bash
bash sync_reits.sh --master    # 主数据：拉源 → 合并 → 入库 → 门控
bash sync_reits.sh --daily     # 每日：公告 + 增量行情 + 门控
bash sync_reits.sh --check     # 只跑门控
```

| 层 | 内容 | 频率 |
|---|---|---|
| L0 主数据 | 基金、状态、省市 | 周 + 事件驱动 |
| L1 公告 | 招募书/季报/分红/扩募 | 工作日 |
| L2 行情 | 日 K、成交额、换手、溢价 | 工作日 |
| L3 定期报告 | 收入/EBITDA/可供分配/出租率 | 季报窗口 |
| L4 指数 | 中证 REITs 932006 | 按需 |

抽取走 LLM（DeepSeek）+ **原文回验**：每个数字必须能在 PDF 原文找到（容忍万元↔亿元换算与千分位），
回验不通过则字段置空并标 `needs_review`，绝不估算。

## 口径铁律

1. **产权类 ≠ 特许经营权类**：高速/能源的分派率含本金返还（10%+），不能与园区/保障房（3–6%）同表排序。
2. **分派率 = 可供分配 ÷ 市值**：破发会抬高名义分派率，不等于运营改善。
3. **抽完必回验**：数字必须能在原文找到；回验失败的字段置空，不猜。
4. **缺的显示「—」**：免费源拿不到的不估算、不借数。
5. **口径三件套**：估值写「评估基准日」、出租率写「期末/年度」、分派率写「年化/累计 + 市值口径」。

## 已知缺口

| 缺 | 现状 | 原因 |
|---|---|---|
| 解禁表 | 16/100 | 上市公告表述不统一（「为/：/无限售安排」），正则覆盖不住 |
| WALE | 0/100 | 商业不动产季报不披露，仅园区类有 |
| 三年趋势 | 88/100 | 未覆盖的多为高速/能源（业态本身无出租率） |
| P/NAV | 65 只 @2025-12-31 | 用年报「期末基金份额净值」；中债日频 NAV 需付费授权 |
| 公告 PDF | 不随仓库分发 | 版权归基金管理人；只保留索引与直链 |

## 目录结构

```
├── pipeline/            抓取 → 抽取 → 校验（fetch_* / extract_* / import_raw / check_* / audit）
├── build_*.py           看板与研究卡生成（读 db 现算，可重跑）
├── sync_reits.sh        一键同步入口
├── db/schema.sql        建表 DDL（幂等）
├── 数据/
│   ├── raw/             表级快照（JSON + 行情 CSV），可完整重建库
│   ├── reit_projects.csv  143 行项目主表
│   └── *.xlsx / *.csv   两路开源主数据源快照
├── 研究卡/              100 张单基金研究卡 + 索引页
├── *.html               季报看板 / 分派率分布 / P/NAV 校验 / 资产明细 / 项目表
└── REITs数据更新机制_*.md  分层频率、状态机、门控、接口实测
```

## 授权

- 代码：**MIT**（见 `LICENSE`）
- 数据、研究卡与文档：**CC BY 4.0**（见 `LICENSE-DATA`），转载请署名「锦鲤研究院 KOI Research Institute」

数据来自公开渠道（东方财富公告与行情镜像、中证指数、各基金招募说明书与定期报告），
原始 PDF 的著作权归各基金管理人；本项目只保留结构化抽取结果与页级线索。
**不构成投资建议**，使用前请回到交易所原始披露核对。
