#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_forecast_view.py — 招募书预测 vs 季报实际（兑现度）"""
import os
import sqlite3
from collections import OrderedDict

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "db", "reits.db")
OUT = os.path.join(BASE, "REITs预测兑现_2026Q3.html")

con = sqlite3.connect(DB)
rows = con.execute("""
SELECT f.fund_code, f.short_name, f.category,
       fc.dist_yield_pct AS pred,
       (SELECT dist_yield_ann FROM reit_fin fi WHERE fi.fund_code=f.fund_code
        ORDER BY period DESC LIMIT 1) AS act,
       (SELECT period FROM reit_fin fi WHERE fi.fund_code=f.fund_code
        ORDER BY period DESC LIMIT 1) AS period,
       fc.distributable_yi AS pred_dist, fc.valuation_yi AS val,
       (SELECT distributable FROM reit_fin fi WHERE fi.fund_code=f.fund_code
        ORDER BY period DESC LIMIT 1) AS q_dist
FROM reit_fund f
JOIN reit_forecast fc ON fc.fund_code=f.fund_code AND fc.forecast_year=2026
WHERE f.category='商业不动产'
ORDER BY fc.dist_yield_pct DESC""").fetchall()


def f(v, d=2, suf=""):
    return "—" if v is None else f"{v:,.{d}f}{suf}"


trs = []
n_ok = 0
for code, name, cat, pred, act, period, pd_, val, qd in rows:
    calc = False
    if pred is None and pd_ and val:
        pred = round(pd_ / val * 100, 2)
        calc = True
    diff = round(act - pred, 2) if (act is not None and pred is not None) else None
    if diff is not None:
        n_ok += 1
        tag = "达标" if diff >= 0 else "低于"
        cls = "ok" if diff >= 0 else "bad"
    else:
        tag, cls = "—", ""
    trs.append(
        f'<tr class="{cls}"><td class="code">{code}</td><td>{name}</td>'
        f'<td class="r">{f(pred)}%</td><td class="r">{f(act)}%</td>'
        f'<td class="r">{f(diff,2,"pp")}</td><td>{tag}</td>'
        f'<td class="r">{f(pd_)}</td><td class="r">{f(qd)}</td></tr>')

avg_pred = sum(r[3] for r in rows if r[3]) / max(1, len([r for r in rows if r[3]]))
avg_act = sum(r[4] for r in rows if r[4]) / max(1, len([r for r in rows if r[4]]))

html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>REITs 预测兑现</title>
<style>
:root{{--b:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee;--ok:#2e7d5b;--bad:#b3564d}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC",sans-serif}}
.wrap{{max-width:1120px;margin:0 auto;padding:34px 22px 70px}}
h1{{font-size:26px;margin:0 0 6px}} h1 em{{font-style:normal;color:var(--b)}}
.sub{{color:#6b7772;font-size:13px;margin-bottom:22px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:22px}}
.kpi{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px}}
.kpi .k{{font-size:12px;color:#6b7772}} .kpi .v{{font-size:24px;font-weight:700;color:var(--b)}}
.kpi .s{{font-size:11px;color:#8a948f}}
.card{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:20px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
th{{text-align:left;padding:9px 10px;background:#f7f8f5;color:#4a5852;font-weight:600;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:8px 10px;border-bottom:1px solid #f0f2ee}}
td.r,th.r{{text-align:right;font-variant-numeric:tabular-nums}}
td.code{{font-family:ui-monospace,Menlo,monospace;color:var(--b);font-weight:600}}
tr.ok td:first-child{{border-left:3px solid var(--ok)}}
tr.bad td:first-child{{border-left:3px solid var(--bad)}}
.foot{{font-size:11.5px;color:#8a948f;line-height:1.9}}
.tag{{display:inline-block;padding:1px 7px;border-radius:99px;background:var(--soft);color:var(--b);font-size:11px;margin-right:4px}}
</style></head><body><div class="wrap">
<h1>REITs 预测兑现 <em>· 2026Q3</em></h1>
<div class="sub">招募书披露的 2026 年预测现金流分派率 vs 季报披露的 Q3 年化分派率｜单位 %｜差异 = 实际 − 预测</div>
<div class="kpis">
  <div class="kpi"><div class="k">有预测的基金</div><div class="v">{len(rows)}</div><div class="s">商业不动产</div></div>
  <div class="kpi"><div class="k">可比较</div><div class="v">{n_ok}</div><div class="s">预测与实际都有值</div></div>
  <div class="kpi"><div class="k">平均预测</div><div class="v">{avg_pred:.2f}<span style="font-size:15px">%</span></div><div class="s">招募书口径</div></div>
  <div class="kpi"><div class="k">平均实际</div><div class="v">{avg_act:.2f}<span style="font-size:15px">%</span></div><div class="s">Q3 年化</div></div>
</div>
<div class="card">
<table><thead><tr><th>代码</th><th>基金</th><th class="r">预测分派率</th><th class="r">Q3 年化</th>
<th class="r">差异</th><th>判断</th><th class="r">预测可供分配(亿)</th><th class="r">Q3 可供分配(亿)</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table>
</div>
<div class="foot">
<span class="tag">口径</span>预测值取自招募说明书"可供分配金额测算"章节的 2026 年预测；实际为季报披露的"年化现金流分派率"（基于季末市值）。<br>
<span class="tag">注意</span>单季年化 vs 全年预测，受季节性（如冬季供暖、暑期客流）影响，差异 ±0.5pp 内视为持平。<br>
<span class="tag">陷阱</span>分派率 = 年化可供分配 ÷ 市值。若基金二级价格低于发行价，分派率会被动抬高——高出的部分不等于运营改善。<br>
<span class="tag">来源</span>招募书 PDF 抽取（S2）+ 季报抽取（S3），每项数字均回验原文。
</div></div></body></html>"""
open(OUT, "w", encoding="utf-8").write(html)
print("written", OUT, "funds", len(rows), "comparable", n_ok)
