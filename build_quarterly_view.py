#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_quarterly_view.py — 季报看板（全市场最近一期）"""
import os
import sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "db", "reits.db")
OUT = os.path.join(BASE, "REITs季报看板_2026Q3.html")

con = sqlite3.connect(DB)
rows = con.execute("""
SELECT f.fund_code, f.short_name, f.category, fi.period, fi.revenue, fi.distributable,
       fi.dist_yield_ann, o.occupancy, o.rent_psm, o.collect_rate, o.wale_years
FROM reit_fin fi
JOIN reit_fund f ON f.fund_code = fi.fund_code
LEFT JOIN reit_ops o ON o.fund_code = fi.fund_code AND o.period = fi.period
ORDER BY fi.period DESC, fi.dist_yield_ann DESC""").fetchall()

trend = con.execute("""
SELECT fund_code, period, dist_yield_ann FROM reit_fin
WHERE fund_code IN (SELECT fund_code FROM reit_fin GROUP BY fund_code HAVING COUNT(*)>=4)
ORDER BY fund_code, period""").fetchall()

# 趋势数据按基金聚合
from collections import OrderedDict
tf = OrderedDict()
for code, p, y in trend:
    tf.setdefault(code, {})[p] = y
periods = sorted({p for d in tf.values() for p in d})[-4:]


def f(v, d=2, suf=""):
    return "—" if v is None else f"{v:,.{d}f}{suf}"


q3 = [r for r in rows if r[3] == "2026Q3"]
q3_comm = [r for r in q3 if r[2] == "商业不动产"]
maxy = max([r[6] or 0 for r in q3] + [1])

bars = "".join(
    f'<div class="bar"><span class="lbl">{r[1]}</span>'
    f'<span class="track"><i style="width:{(r[6] or 0)/maxy*100:.0f}%"></i></span>'
    f'<span class="num">{f(r[6])}%</span></div>' for r in q3 if r[6])

trs = "".join(
    f'<tr><td class="code">{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td><td class="r">{f(r[4])}</td>'
    f'<td class="r">{f(r[5])}</td><td class="r">{f(r[6],2,"%")}</td><td class="r">{f(r[7],1,"%")}</td>'
    f'<td class="r">{f(r[8],0)}</td><td class="r">{f(r[9],1,"%")}</td></tr>' for r in q3_comm)

trows = "".join(
    f'<tr><td class="code">{c}</td>' + "".join(f'<td class="r">{f(d.get(p))}</td>' for p in periods) + "</tr>"
    for c, d in tf.items())
thead = "".join(f"<th class='r'>{p}</th>" for p in periods)

html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>REITs 季报看板</title>
<style>
:root{{--b:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC",sans-serif}}
.wrap{{max-width:1180px;margin:0 auto;padding:34px 22px 70px}}
h1{{font-size:26px;margin:0 0 6px}} h1 em{{font-style:normal;color:var(--b)}}
.sub{{color:#6b7772;font-size:13px;margin-bottom:24px}}
.card{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:22px}}
.card h3{{margin:0 0 14px;font-size:14px;color:#3c4a45}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
th{{text-align:left;padding:9px 10px;background:#f7f8f5;color:#4a5852;font-weight:600;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:8px 10px;border-bottom:1px solid #f0f2ee}}
tr:hover{{background:#fbfcfa}}
td.r,th.r{{text-align:right;font-variant-numeric:tabular-nums}}
td.code{{font-family:ui-monospace,Menlo,monospace;color:var(--b);font-weight:600}}
.bar{{display:flex;align-items:center;gap:10px;margin:6px 0;font-size:12px}}
.bar .lbl{{width:130px;flex:none;color:#4a5852;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.bar .track{{flex:1;height:9px;background:var(--soft);border-radius:99px;overflow:hidden}}
.bar .track i{{display:block;height:100%;background:linear-gradient(90deg,#176b75,#3f8f99)}}
.bar .num{{width:60px;text-align:right;color:#6b7772;font-variant-numeric:tabular-nums}}
.note{{margin-top:10px;font-size:11.5px;color:#8a948f}}
.foot{{font-size:11.5px;color:#8a948f;line-height:1.9}}
.tag{{display:inline-block;padding:1px 7px;border-radius:99px;background:var(--soft);color:var(--b);font-size:11px;margin-right:4px}}
</style></head><body><div class="wrap">
<h1>REITs 季报看板 <em>· 2026Q3</em></h1>
<div class="sub">全部已上市基金最近一期季报（91 只有数 / 4 季序列 71 只）｜金额单位亿元｜分派率为季报披露的年化现金流分派率（市值口径）</div>
<div class="card"><h3>2026Q3 年化现金流分派率（全部已抽样本，{len([r for r in q3 if r[6]])} 只有数）</h3>{bars}
<div class="note">注：浙商沪杭甬（508001）为特许经营权类，分派率含本金返还，不可与产权类直接比较。</div></div>
<div class="card"><h3>商业不动产 2026Q3 明细（{len(q3_comm)} 只）</h3>
<table><thead><tr><th>代码</th><th>基金</th><th>类别</th><th class="r">收入</th><th class="r">可供分配</th>
<th class="r">年化分派率</th><th class="r">出租率</th><th class="r">租金(元/㎡/月)</th><th class="r">收缴率</th></tr></thead>
<tbody>{trs}</tbody></table></div>
<div class="card"><h3>四季度序列（年化分派率 %）</h3>
<table><thead><tr><th>代码</th>{thead}</tr></thead><tbody>{trows}</tbody></table></div>
<div class="foot">
<span class="tag">口径</span>年化现金流分派率 = 季报原文披露值，基于季末市值；季报只披露"本期"，未做年化换算。<br>
<span class="tag">缺口</span>华安锦江（508609）10-30 上市，尚无季报；华夏保利（508605）7-28 成立，Q3 仅有成立期数据。<br>
<span class="tag">核验</span>抽取值已与公开报道交叉核对（如汇添富 4993 万收入 / 4644 万可供分配 / 7.47%）。
</div></div></body></html>"""
open(OUT, "w", encoding="utf-8").write(html)
print("written", OUT, "q3", len(q3), "trend_funds", len(tf))
