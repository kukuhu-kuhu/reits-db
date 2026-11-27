#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_assets_view.py — 生成商业不动产 REITs 资产明细页（S2 首批）"""
import os
import sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "db", "reits.db")
OUT = os.path.join(BASE, "REITs资产明细_20261103.html")

con = sqlite3.connect(DB)
funds = con.execute("""
SELECT f.fund_code,f.short_name,f.status,f.list_date,
       COUNT(a.asset_id) n, ROUND(SUM(a.valuation_yi),2) val,
       ROUND(SUM(a.valuation_yi*a.cap_rate)/NULLIF(SUM(CASE WHEN a.cap_rate>0 THEN a.valuation_yi END),0),2) wcap,
       ROUND(AVG(NULLIF(a.occupancy,0)),1) occ
FROM reit_fund f JOIN reit_asset a ON a.fund_code=f.fund_code
GROUP BY f.fund_code ORDER BY val DESC""").fetchall()

assets = con.execute("""
SELECT f.short_name,a.asset_name,a.asset_type,REPLACE(a.city,'市',''),a.gfa_m2,a.rentable_m2,
       a.valuation_yi,a.cap_rate,a.occupancy,a.rent_psm,a.anchor_tenant,a.note
FROM reit_asset a JOIN reit_fund f ON f.fund_code=a.fund_code
ORDER BY (SELECT SUM(valuation_yi) FROM reit_asset WHERE fund_code=a.fund_code) DESC, a.valuation_yi DESC""").fetchall()

tot_n = sum(x[4] for x in funds)
n_rent = sum(1 for a in assets if a[5] not in (None, 0))
tot_val = round(sum(x[5] or 0 for x in funds), 2)
avg_occ = round(sum(x[7] or 0 for x in funds if x[7]) / max(1, len([x for x in funds if x[7]])), 1)
wcap_all = round(sum((x[5] or 0) * (x[6] or 0) for x in funds) / max(tot_val, 0.01), 2)

ST = {"listed": "已上市", "established": "待上市", "offering": "发售中"}


def fmt(v, d=2, suf=""):
    if v is None or v == "":
        return "—"
    return f"{v:,.{d}f}{suf}"


rows_f = "".join(
    f'<tr><td class="code">{c}</td><td>{n}</td><td>{ST.get(s, s)}</td><td>{ld or "—"}</td>'
    f'<td class="r">{k}</td><td class="r">{fmt(v)}</td><td class="r">{fmt(w, 2, "%")}</td>'
    f'<td class="r">{fmt(o, 1, "%")}</td></tr>'
    for c, n, s, ld, k, v, w, o in funds)

rows_a = "".join(
    f'<tr><td>{fn}</td><td class="pn">{an}</td><td>{at or "—"}</td><td>{city or "—"}</td>'
    f'<td class="r">{fmt(g, 0)}</td><td class="r">{fmt(rt, 0)}</td><td class="r">{fmt(v)}</td>'
    f'<td class="r">{fmt(cp, 2, "%")}</td><td class="r">{fmt(oc, 1, "%")}</td>'
    f'<td class="r">{fmt(rp, 0)}</td><td>{anch or "—"}</td></tr>'
    for fn, an, at, city, g, rt, v, cp, oc, rp, anch, note in assets)

html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>商业不动产 REITs · 资产明细</title>
<style>
:root{{--b:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee;--gold:#f2c14e}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC",sans-serif}}
.wrap{{max-width:1240px;margin:0 auto;padding:34px 22px 80px}}
h1{{font-size:26px;margin:0 0 6px;letter-spacing:.4px}} h1 em{{font-style:normal;color:var(--b)}}
.sub{{color:#6b7772;font-size:13px;margin-bottom:24px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:24px}}
.kpi{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px}}
.kpi .k{{font-size:12px;color:#6b7772}} .kpi .v{{font-size:25px;font-weight:700;color:var(--b);line-height:1.35}}
.kpi .s{{font-size:11px;color:#8a948f}}
.card{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:22px}}
.card h3{{margin:0 0 14px;font-size:14px;color:#3c4a45;letter-spacing:.4px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
th{{text-align:left;padding:9px 10px;background:#f7f8f5;color:#4a5852;font-weight:600;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:8px 10px;border-bottom:1px solid #f0f2ee;vertical-align:top}}
tr:hover{{background:#fbfcfa}}
td.r,th.r{{text-align:right;font-variant-numeric:tabular-nums}}
td.code{{font-family:ui-monospace,Menlo,monospace;color:var(--b);font-weight:600}}
td.pn{{max-width:260px}}
.foot{{font-size:11.5px;color:#8a948f;line-height:1.9}}
.tag{{display:inline-block;padding:1px 7px;border-radius:99px;background:var(--soft);color:var(--b);font-size:11px;margin-right:4px}}
</style></head><body><div class="wrap">
<h1>REITs 底层资产明细 <em>· 全市场</em></h1>
<div class="sub">覆盖 {len(funds)} 只 / {len(assets)} 个底层资产｜数据来自招募说明书 PDF 抽取｜估值单位亿元（评估基准日）｜出租率为最近一年期末</div>
<div class="kpis">
  <div class="kpi"><div class="k">基金</div><div class="v">{len(funds)}</div><div class="s">覆盖全业态</div></div>
  <div class="kpi"><div class="k">底层资产</div><div class="v">{tot_n}</div><div class="s">个</div></div>
  <div class="kpi"><div class="k">估值合计</div><div class="v">{tot_val:,.0f}</div><div class="s">亿元</div></div>
  <div class="kpi"><div class="k">加权 Cap Rate</div><div class="v">{wcap_all}<span style="font-size:15px">%</span></div><div class="s">按估值加权</div></div>
  <div class="kpi"><div class="k">平均出租率</div><div class="v">{avg_occ}<span style="font-size:15px">%</span></div><div class="s">期末口径</div></div>
</div>
<div class="card"><h3>基金级汇总</h3>
<table><thead><tr><th>代码</th><th>基金</th><th>资产数</th><th>状态</th><th>上市日</th>
<th class="r">估值(亿元)</th><th class="r">加权CapRate</th><th class="r">出租率</th></tr></thead>
<tbody>{rows_f}</tbody></table></div>
<div class="card"><h3>资产明细（{tot_n}）</h3>
<table><thead><tr><th>基金</th><th>资产</th><th>业态</th><th>城市</th>
<th class="r">建面(㎡)</th><th class="r">可租(㎡)</th><th class="r">估值(亿)</th>
<th class="r">CapRate</th><th class="r">出租率</th><th class="r">租金(元/㎡/月)</th><th>主力租户</th></tr></thead>
<tbody>{rows_a}</tbody></table></div>
<div class="foot">
<span class="tag">来源</span>招募说明书（reit_doc.doc_type='招募书'，取页数≥50 的最新版本）；抽取后逐数回验原文，万元↔亿元换算自动识别。<br>
<span class="tag">缺口</span>可租面积 {n_rent}/{len(assets)}（多数招募书只给建筑面积）；高速/能源/水利类无"出租率"（不适用）；租户集中度仅产权类披露。<br>
<span class="tag">口径</span>出租率为最近一年期末值；Cap Rate 为评估报告 2026 年预测值；估值合计不等于基金市值（市值见行情表）。
</div>
</div></body></html>"""
open(OUT, "w", encoding="utf-8").write(html)
print("written", OUT, "funds", len(funds), "assets", len(assets))
