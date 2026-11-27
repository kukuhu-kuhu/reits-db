#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_yield_dist.py — 全市场分派率分布（按业态）"""
import os
import sqlite3
import statistics as st

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "db", "reits.db")
OUT = os.path.join(BASE, "REITs分派率分布_2026Q3.html")

con = sqlite3.connect(DB)
rows = con.execute("""
SELECT f.category, f.short_name, f.fund_code, fi.dist_yield_ann, fi.period
FROM reit_fin fi JOIN reit_fund f ON f.fund_code=fi.fund_code
WHERE fi.dist_yield_ann IS NOT NULL AND fi.dist_yield_ann > 0
  AND fi.period = (SELECT MAX(period) FROM reit_fin x WHERE x.fund_code=fi.fund_code)
""").fetchall()

by = {}
for cat, name, code, y, p in rows:
    by.setdefault(cat or "其他", []).append((name, code, y, p))

stats = []
for cat, lst in by.items():
    ys = sorted(x[2] for x in lst)
    stats.append((cat, len(ys), st.median(ys),
                  ys[int(len(ys) * .25)], ys[int(len(ys) * .75)], min(ys), max(ys)))
stats.sort(key=lambda x: -x[2])
mx = max(s[6] for s in stats) if stats else 1

bars = ""
for cat, n, med, q1, q3, lo, hi in stats:
    bars += (f'<div class="row"><span class="lbl">{cat}<i>{n}只</i></span>'
             f'<span class="track"><i style="left:{q1/mx*100:.0f}%;width:{(q3-q1)/mx*100:.0f}%"></i>'
             f'<b style="left:{med/mx*100:.0f}%"></b></span>'
             f'<span class="num">{med:.2f}%</span></div>')

trs = "".join(
    f'<tr><td>{cat}</td><td class="r">{n}</td><td class="r">{med:.2f}%</td>'
    f'<td class="r">{q1:.2f}–{q3:.2f}%</td><td class="r">{lo:.2f}–{hi:.2f}%</td></tr>'
    for cat, n, med, q1, q3, lo, hi in stats)

allv = sorted(x[3] for x in rows)
med_all = st.median(allv)

detail = "".join(
    f'<tr><td class="code">{code}</td><td>{name}</td><td>{cat}</td>'
    f'<td class="r">{y:.2f}%</td><td>{p}</td></tr>'
    for cat, lst in sorted(by.items()) for name, code, y, p in sorted(lst, key=lambda x: -x[2]))

html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>REITs 分派率分布</title>
<style>
:root{{--b:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC",sans-serif}}
.wrap{{max-width:1120px;margin:0 auto;padding:34px 22px 70px}}
h1{{font-size:26px;margin:0 0 6px}} h1 em{{font-style:normal;color:var(--b)}}
.sub{{color:#6b7772;font-size:13px;margin-bottom:22px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:22px}}
.kpi{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px}}
.kpi .k{{font-size:12px;color:#6b7772}} .kpi .v{{font-size:24px;font-weight:700;color:var(--b)}}
.kpi .s{{font-size:11px;color:#8a948f}}
.card{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:20px}}
.card h3{{margin:0 0 14px;font-size:14px;color:#3c4a45}}
.row{{display:flex;align-items:center;gap:12px;margin:9px 0;font-size:12px}}
.row .lbl{{width:120px;flex:none;color:#4a5852}} .row .lbl i{{font-style:normal;color:#a0aaa5;margin-left:6px;font-size:11px}}
.row .track{{flex:1;height:14px;background:var(--soft);border-radius:3px;position:relative}}
.row .track i{{position:absolute;top:0;height:100%;background:#9fc6cc;border-radius:3px}}
.row .track b{{position:absolute;top:-2px;width:2px;height:18px;background:var(--b)}}
.row .num{{width:58px;text-align:right;font-weight:600;color:var(--b)}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
th{{text-align:left;padding:9px 10px;background:#f7f8f5;color:#4a5852;font-weight:600;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:8px 10px;border-bottom:1px solid #f0f2ee}}
td.r,th.r{{text-align:right;font-variant-numeric:tabular-nums}}
td.code{{font-family:ui-monospace,Menlo,monospace;color:var(--b);font-weight:600}}
.foot{{font-size:11.5px;color:#8a948f;line-height:1.9}}
.tag{{display:inline-block;padding:1px 7px;border-radius:99px;background:var(--soft);color:var(--b);font-size:11px;margin-right:4px}}
</style></head><body><div class="wrap">
<h1>REITs 分派率分布 <em>· 按业态</em></h1>
<div class="sub">样本 {len(rows)} 只（各有数基金的最新一期季报）｜条形为中位数，浅色区间为 25–75 分位</div>
<div class="kpis">
  <div class="kpi"><div class="k">样本</div><div class="v">{len(rows)}</div><div class="s">只有分派率</div></div>
  <div class="kpi"><div class="k">全市场中位数</div><div class="v">{med_all:.2f}<span style="font-size:15px">%</span></div><div class="s">年化</div></div>
  <div class="kpi"><div class="k">业态数</div><div class="v">{len(stats)}</div><div class="s">按一级分类</div></div>
  <div class="kpi"><div class="k">区间</div><div class="v">{allv[0]:.1f}–{allv[-1]:.1f}<span style="font-size:15px">%</span></div><div class="s">最低–最高</div></div>
</div>
<div class="card"><h3>各业态分派率（中位数 + 四分位区间）</h3>{bars}</div>
<div class="card"><h3>业态汇总</h3>
<table><thead><tr><th>业态</th><th class="r">样本</th><th class="r">中位数</th><th class="r">P25–P75</th><th class="r">区间</th></tr></thead>
<tbody>{trs}</tbody></table></div>
<div class="card"><h3>个券明细（{len(rows)}）</h3>
<table><thead><tr><th>代码</th><th>基金</th><th>业态</th><th class="r">分派率</th><th>期间</th></tr></thead>
<tbody>{detail}</tbody></table></div>
<div class="foot">
<span class="tag">口径</span>年化现金流分派率，季报披露值，基于季末市值；特许经营权类含本金返还，不可与产权类直接比较。<br>
<span class="tag">注意</span>破发会抬高名义分派率，本表未做"按发行价"调整（缺份额表）。<br>
<span class="tag">样本</span>数据中心（2）、水利（1）、市政环保（3）样本过少，中位数仅供参考。<br>
<span class="tag">分界</span>交通/能源属特许经营权类，分派率含本金返还（资产到期归零），与产权类（保租房/消费/仓储/园区）不可直接比较。
</div></div></body></html>"""
open(OUT, "w", encoding="utf-8").write(html)
print("written", OUT, "samples", len(rows), "cats", len(stats), "median", round(med_all, 2))
