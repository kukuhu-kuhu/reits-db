#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_fund_view.py — 单只基金全景页（完整性 + 溯源展示）"""
import argparse, os, sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "db", "reits.db")

ap = argparse.ArgumentParser()
ap.add_argument("--code", default="508600")
a = ap.parse_args()
code = a.code
con = sqlite3.connect(DB)
q = lambda s, *p: con.execute(s, p).fetchall()

f = q("SELECT short_name,status,list_date,issue_size_yi,category,asset_type,province,city FROM reit_fund WHERE fund_code=?", code)[0]
assets = q("SELECT asset_name,asset_type,gfa_m2,rentable_m2,valuation_yi,cap_rate,occupancy,rent_psm FROM reit_asset WHERE fund_code=?", code)
fin = q("SELECT period,revenue,ebitda,distributable,dist_per_unit,dist_yield_ann FROM reit_fin WHERE fund_code=? ORDER BY period DESC LIMIT 1", code)
ops = q("SELECT occupancy,rent_psm,collect_rate,wale_years FROM reit_ops WHERE fund_code=? ORDER BY period DESC LIMIT 1", code)
fc = q("SELECT forecast_year,dist_yield_pct,distributable_yi FROM reit_forecast WHERE fund_code=? ORDER BY forecast_year", code)
qt = q("SELECT COUNT(*),MIN(trade_date),MAX(trade_date),AVG(turnover) FROM reit_quote WHERE fund_code=?", code)[0]
first = q("SELECT close FROM reit_quote WHERE fund_code=? ORDER BY trade_date LIMIT 1", code)
last = q("SELECT close FROM reit_quote WHERE fund_code=? ORDER BY trade_date DESC LIMIT 1", code)
docs = q("SELECT doc_type,COUNT(*) FROM reit_doc WHERE fund_code=? GROUP BY 1 ORDER BY 2 DESC", code)
ft = q("SELECT COUNT(*),SUM(chars) FROM reit_fulltext WHERE fund_code=?", code)[0]
units = q("SELECT units_mn FROM reit_share WHERE fund_code=? AND event_type='期末份额'", code)

f0 = first[0][0] if first else None
l0 = last[0][0] if last else None
val_sum = sum(x[4] or 0 for x in assets)
nav_proxy = val_sum / units[0][0] * 100 if units and val_sum else None
pnav = l0 / nav_proxy if (l0 and nav_proxy) else None
pnav_s = f"{pnav:.2f}" if pnav else "—"

rows_a = "".join(
    f'<tr><td>{x[0]}</td><td>{x[1]}</td><td class="r">{x[2]:,.0f}</td><td class="r">{(x[3] or 0):,.0f}</td>'
    f'<td class="r">{x[4]:.2f}</td><td class="r">{x[5]:.2f}%</td><td class="r">{x[6]:.2f}%</td>'
    f'<td class="r">{x[7]:.0f}</td></tr>' for x in assets)

f1 = fin[0] if fin else (None,)*6
o1 = ops[0] if ops else (None,)*4
fc_html = "".join(f'<div class="kv"><span>{"2026" if y==2026 else "2027"} 预测</span>'
                  f'<b>{p:.2f}%</b><i>可供分配 {d:.2f} 亿</i></div>' for y, p, d in fc)

diff = round(f1[5] - fc[0][1], 2) if (f1[5] and fc) else None

html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{f[0]} · 单项目全景</title>
<style>
:root{{--b:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee;--ok:#2e7d5b;--bad:#b3564d}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC",sans-serif}}
.wrap{{max-width:1120px;margin:0 auto;padding:34px 22px 70px}}
h1{{font-size:26px;margin:0 0 4px}} h1 em{{font-style:normal;color:var(--b)}}
.sub{{color:#6b7772;font-size:13px;margin-bottom:22px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:22px}}
.kpi{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px}}
.kpi .k{{font-size:12px;color:#6b7772}} .kpi .v{{font-size:23px;font-weight:700;color:var(--b);line-height:1.35}}
.kpi .s{{font-size:11px;color:#8a948f}}
.card{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:20px}}
.card h3{{margin:0 0 14px;font-size:14px;color:#3c4a45}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
th{{text-align:left;padding:9px 10px;background:#f7f8f5;color:#4a5852;font-weight:600;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:8px 10px;border-bottom:1px solid #f0f2ee}}
td.r,th.r{{text-align:right;font-variant-numeric:tabular-nums}}
.kv{{display:flex;align-items:baseline;gap:8px;margin:6px 0;font-size:13px}}
.kv span{{color:#6b7772;width:90px}} .kv b{{color:var(--b);font-size:16px}} .kv i{{font-style:normal;color:#8a948f;font-size:11px}}
.trace{{font-family:ui-monospace,Menlo,monospace;font-size:12px;line-height:2;color:#4a5852;
background:#fafbf8;border:1px dashed var(--line);border-radius:8px;padding:12px 14px}}
.trace b{{color:var(--b)}}
.foot{{font-size:11.5px;color:#8a948f;line-height:1.9}}
.tag{{display:inline-block;padding:1px 7px;border-radius:99px;background:var(--soft);color:var(--b);font-size:11px;margin-right:4px}}
.g2{{display:grid;grid-template-columns:1fr 1fr;gap:20px}}@media(max-width:800px){{.g2{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">
<h1>{f[0]} <em>· 单项目全景</em></h1>
<div class="sub">{code} ｜ {f[4]} ｜ {f[6] if f[6]==f[7] else f[6]+f[7]} ｜ 上市 {f[2]} ｜ 数据截至 2026-11-02</div>
<div class="kpis">
  <div class="kpi"><div class="k">发行规模</div><div class="v">{f[3] or '—'}<span style="font-size:14px"> 亿</span></div><div class="s">10 亿份</div></div>
  <div class="kpi"><div class="k">底层估值</div><div class="v">{val_sum:.2f}<span style="font-size:14px"> 亿</span></div><div class="s">{len(assets)} 个资产</div></div>
  <div class="kpi"><div class="k">Q3 年化分派率</div><div class="v">{f1[5] or '—'}<span style="font-size:14px">%</span></div><div class="s">季报披露</div></div>
  <div class="kpi"><div class="k">现价 / P评估值</div><div class="v">{l0 or '—'}</div><div class="s">P/NAV* {pnav_s}</div></div>
  <div class="kpi"><div class="k">区间涨跌</div><div class="v">{(l0/f0-1)*100 if f0 and l0 else 0:+.1f}<span style="font-size:14px">%</span></div><div class="s">首日 {f0} → 现价</div></div>
</div>
<div class="card"><h3>底层资产（招募书口径，2025-12-31 评估基准）</h3>
<table><thead><tr><th>资产</th><th>业态</th><th class="r">建面(㎡)</th><th class="r">可租(㎡)</th>
<th class="r">估值(亿)</th><th class="r">Cap Rate</th><th class="r">出租率</th><th class="r">租金(元/㎡/月)</th></tr></thead>
<tbody>{rows_a}</tbody></table></div>
<div class="g2">
<div class="card"><h3>2026Q3 运营与财务</h3>
<table><tbody>
<tr><td>基金收入</td><td class="r">{f1[1]:.4f} 亿</td></tr>
<tr><td>EBITDA</td><td class="r">{f1[2]:.4f} 亿</td></tr>
<tr><td>可供分配</td><td class="r">{f1[3]:.4f} 亿</td></tr>
<tr><td>单位可供分配</td><td class="r">{f1[4]:.4f} 元</td></tr>
<tr><td>年末出租率</td><td class="r">{o1[0]:.2f}%</td></tr>
<tr><td>租金单价</td><td class="r">{o1[1]:.0f} 元/㎡/月</td></tr>
<tr><td>租金收缴率</td><td class="r">{o1[2]:.2f}%</td></tr>
</tbody></table></div>
<div class="card"><h3>预测兑现</h3>
{fc_html}
<div class="kv" style="margin-top:14px"><span>Q3 年化</span><b>{f1[5]:.2f}%</b>
<i>较 2026 预测 {diff:+.2f}pp</i></div>
<div class="kv"><span>市场表现</span><b>{qt[0]} 个交易日</b><i>日均换手 {qt[3]:.3f}%</i></div>
</div></div>
<div class="card"><h3>溯源链（任一数字可回原文）</h3>
<div class="trace">
reit_asset <b>17.72 亿</b>（鼎保大厦）<br>
&nbsp;&nbsp;→ source_doc = <b>56a2b0d3…</b><br>
&nbsp;&nbsp;→ reit_doc.url = fund.eastmoney.com/gonggao/{code},AN2026…<br>
&nbsp;&nbsp;→ 数据/pdf/{code}_56a2b0d3….pdf（1310 页）<br>
&nbsp;&nbsp;→ 第 <b>32</b> 页原文：估值规模 17.72 亿元 / 19.17 亿元<br>
&nbsp;&nbsp;→ reit_fulltext（{ft[1]/1e4:.1f} 万字）可全文检索
</div>
<div class="foot" style="margin-top:12px">
<span class="tag">公告</span>本基金入库 {sum(x[1] for x in docs)} 条（{'、'.join(f'{k}{v}' for k,v in docs)}）<br>
<span class="tag">全文</span>{ft[0]} 份 / {ft[1]/1e4:.1f} 万字<br>
<span class="tag">缺口</span>2026-06 上市不足一年，无年报 NAV；WALE 商业不动产季报不披露。
</div></div>
<div class="foot">
<span class="tag">口径</span>P/NAV* = 现价 ÷（底层评估值 ÷ 份额），非中债 NAV；分派率为季报年化值；出租率为 Q3 期末。
</div>
</div></body></html>"""
out = os.path.join(BASE, f"单项目全景_{code}.html")
open(out, "w", encoding="utf-8").write(html)
print("written", out, "assets", len(assets), "docs", sum(x[1] for x in docs))
