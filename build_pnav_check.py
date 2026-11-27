#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_pnav_check.py — P/NAV 校验页（年报 NAV 口径核对）"""
import os, sqlite3, statistics as st

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "db", "reits.db")
OUT = os.path.join(BASE, "REITs_PNAV校验_20261103.html")

con = sqlite3.connect(DB)
rows = con.execute("""
SELECT f.fund_code, f.short_name, f.category, v.nav, q.close, v.p_nav
FROM reit_valuation v
JOIN reit_fund f ON f.fund_code=v.fund_code
JOIN reit_quote q ON q.fund_code=v.fund_code
 AND q.trade_date=(SELECT MAX(trade_date) FROM reit_quote x WHERE x.fund_code=v.fund_code)
WHERE v.source='annual_report_nav' AND v.p_nav IS NOT NULL
ORDER BY v.p_nav DESC""").fetchall()

vals = sorted(r[5] for r in rows)
med = st.median(vals)
p10, p90 = vals[int(len(vals)*.1)], vals[int(len(vals)*.9)]
extreme = [r for r in rows if abs(r[5]-1) > 0.5]

by = {}
for c, n, cat, nav, px, r in rows:
    by.setdefault(cat, []).append(r)
cat_rows = sorted([(k, len(v), st.median(v)) for k, v in by.items()], key=lambda x: -x[2])

px_date = con.execute("SELECT MAX(trade_date) FROM reit_quote").fetchone()[0]

trs = "".join(
    f'<tr><td class="code">{c}</td><td>{n}</td><td>{cat}</td><td class="r">{nav:.4f}</td>'
    f'<td class="r">{px:.3f}</td><td class="r">{r:.3f}</td>'
    f'<td class="r">{(r-1)*100:+.1f}%</td></tr>' for c, n, cat, nav, px, r in rows)
cat_html = "".join(
    f'<div class="bar"><span class="lbl">{k}</span><span class="track">'
    f'<i style="width:{min(v/1.8*100,100):.0f}%"></i></span><span class="num">{v:.2f}</span></div>'
    for k, n2, v in cat_rows if n2 >= 3)
ext_html = "".join(
    f'<tr><td class="code">{c}</td><td>{n}</td><td class="r">{r:.2f}</td>'
    f'<td class="r">{(r-1)*100:+.0f}%</td></tr>' for c, n, cat, nav, px, r in extreme)

html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>REITs P/NAV 校验</title>
<style>
:root{{--b:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC",sans-serif}}
.wrap{{max-width:1080px;margin:0 auto;padding:34px 22px 70px}}
h1{{font-size:26px;margin:0 0 6px}} h1 em{{font-style:normal;color:var(--b)}}
.sub{{color:#6b7772;font-size:13px;margin-bottom:22px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:22px}}
.kpi{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px}}
.kpi .k{{font-size:12px;color:#6b7772}} .kpi .v{{font-size:24px;font-weight:700;color:var(--b)}}
.kpi .s{{font-size:11px;color:#8a948f}}
.card{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:20px}}
.card h3{{margin:0 0 14px;font-size:14px;color:#3c4a45}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
th{{text-align:left;padding:9px 10px;background:#f7f8f5;color:#4a5852;font-weight:600;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:7px 10px;border-bottom:1px solid #f0f2ee}}
td.r,th.r{{text-align:right;font-variant-numeric:tabular-nums}}
td.code{{font-family:ui-monospace,Menlo,monospace;color:var(--b);font-weight:600}}
.bar{{display:flex;align-items:center;gap:10px;margin:7px 0;font-size:12px}}
.bar .lbl{{width:110px;flex:none}} .bar .track{{flex:1;height:9px;background:var(--soft);border-radius:99px;overflow:hidden}}
.bar .track i{{display:block;height:100%;background:linear-gradient(90deg,#176b75,#3f8f99)}}
.bar .num{{width:48px;text-align:right;font-weight:600;color:var(--b)}}
.foot{{font-size:11.5px;color:#8a948f;line-height:1.9}}
.tag{{display:inline-block;padding:1px 7px;border-radius:99px;background:var(--soft);color:var(--b);font-size:11px;margin-right:4px}}
</style></head><body><div class="wrap">
<h1>REITs P/NAV <em>· 校验</em></h1>
<div class="sub">NAV 取自 2025 年报「期末基金份额净值」（基准日 2025-12-31，已抽查 3 只核对列位无误）｜价格取 {px_date} 收盘</div>
<div class="kpis">
  <div class="kpi"><div class="k">样本</div><div class="v">{len(rows)}</div><div class="s">有 NAV 的基金</div></div>
  <div class="kpi"><div class="k">中位数</div><div class="v">{med:.2f}</div><div class="s">P/NAV</div></div>
  <div class="kpi"><div class="k">P10–P90</div><div class="v">{p10:.2f}–{p90:.2f}</div><div class="s">主体区间</div></div>
  <div class="kpi"><div class="k">极端值</div><div class="v">{len(extreme)}</div><div class="s">偏离 ±50% 以上</div></div>
</div>
<div class="card"><h3>按业态（样本≥3）</h3>{cat_html}</div>
<div class="card"><h3>极端值清单（{len(extreme)} 只，需个案核查）</h3>
<table><thead><tr><th>代码</th><th>基金</th><th class="r">P/NAV</th><th class="r">偏离</th></tr></thead>
<tbody>{ext_html}</tbody></table></div>
<div class="card"><h3>全样本（{len(rows)}）</h3>
<table><thead><tr><th>代码</th><th>基金</th><th>业态</th><th class="r">NAV</th><th class="r">收盘</th>
<th class="r">P/NAV</th><th class="r">偏离</th></tr></thead><tbody>{trs}</tbody></table></div>
<div class="foot">
<span class="tag">校验结论</span>NAV 列位已抽查 3 只（180105/508058/180102），抽取值与年报第一列一致，非抽取错误。<br>
<span class="tag">时点差</span>NAV 为 2025-12-31、价格为 {px_date}，间隔约 11 个月；期间分红会降低 NAV，使 P/NAV 被动抬高，读折溢价先看这条。<br>
<span class="tag">极端值</span>偏离 ±50% 的 {len(extreme)} 只，需核查是否发生过扩募/大额分红，不宜直接当估值结论使用。
</div></div></body></html>"""
open(OUT, "w", encoding="utf-8").write(html)
print("written", OUT, "n", len(rows), "median", round(med, 3), "extreme", len(extreme))
