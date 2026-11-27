#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_index.py — 研究卡索引页（94 只卡片墙）"""
import os, sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "db", "reits.db")
OUT = os.path.join(BASE, "研究卡", "index.html")
con = sqlite3.connect(DB)
rows = con.execute("""
SELECT f.fund_code, f.short_name, f.category, f.status,
       (SELECT SUM(valuation_yi) FROM reit_asset a WHERE a.fund_code=f.fund_code),
       (SELECT dist_yield_ann FROM reit_fin fi WHERE fi.fund_code=f.fund_code ORDER BY period DESC LIMIT 1),
       (SELECT p_nav FROM reit_valuation v WHERE v.fund_code=f.fund_code AND v.source='annual_report_nav'),
       (SELECT close FROM reit_quote q WHERE q.fund_code=f.fund_code ORDER BY trade_date DESC LIMIT 1),
       (SELECT close FROM reit_quote q WHERE q.fund_code=f.fund_code ORDER BY trade_date LIMIT 1)
FROM reit_fund f WHERE f.status='listed' ORDER BY 4, 1""").fetchall()

def f(v, d=2, suf=""):
    return "—" if v is None else f"{v:,.{d}f}{suf}"

cards = []
for code, name, cat, st, val, dy, pn, p1, p0 in rows:
    chg = (p1 / p0 - 1) * 100 if (p1 and p0) else None
    cls = "g" if (chg or 0) >= 0 else "r"
    cards.append(f'''<a class="card" href="{code}.html">
<div class="top"><span class="code">{code}</span><span class="cat">{cat or "—"}</span></div>
<div class="name">{name}</div>
<div class="row"><span>估值</span><b>{f(val)}</b><i>亿</i></div>
<div class="row"><span>分派率</span><b>{f(dy)}</b><i>%</i></div>
<div class="row"><span>P/NAV</span><b>{f(pn)}</b></div>
<div class="chg {cls}">{f(chg,1)}%</div>
</a>''')

html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>REITs 研究卡 · 全库</title>
<style>
:root{{--b:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee;--ok:#2e7d5b;--bad:#b3564d}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC",sans-serif}}
.wrap{{max-width:1180px;margin:0 auto;padding:34px 22px 70px}}
h1{{font-size:26px;margin:0 0 4px}} h1 em{{font-style:normal;color:var(--b)}}
.sub{{color:#6b7772;font-size:13px;margin-bottom:18px}}
.tools{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px}}
input{{flex:1;min-width:200px;padding:9px 12px;border:1px solid var(--line);border-radius:8px;background:#fff;font-size:13px;outline:none}}
.btn{{padding:8px 14px;border:1px solid var(--line);border-radius:8px;background:#fff;font-size:13px;cursor:pointer;color:#3c4a45}}
.btn.on{{background:var(--b);color:#fff;border-color:var(--b)}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(196px,1fr));gap:11px}}
.card{{background:#fff;border:1px solid var(--line);border-radius:11px;padding:12px 14px;text-decoration:none;color:inherit;display:block;transition:.15s}}
.card:hover{{border-color:var(--b);box-shadow:0 2px 10px rgba(23,107,117,.08)}}
.top{{display:flex;justify-content:space-between;align-items:center}}
.code{{font-family:ui-monospace,Menlo,monospace;font-size:11px;color:var(--b);font-weight:600}}
.cat{{font-size:10px;color:#8a948f;background:#f3f6f4;border-radius:99px;padding:1px 7px}}
.name{{font-size:13.5px;font-weight:600;margin:5px 0 8px;line-height:1.35;height:36px;overflow:hidden}}
.row{{display:flex;justify-content:space-between;font-size:11.5px;color:#6b7772;margin:2px 0}}
.row b{{color:#20302a;font-variant-numeric:tabular-nums}}
.row i{{font-style:normal;color:#a0aaa5;font-size:10px;margin-left:2px}}
.chg{{margin-top:6px;font-size:11.5px;font-weight:600;text-align:right}}
.chg.g{{color:var(--ok)}} .chg.r{{color:var(--bad)}}
.foot{{font-size:11.5px;color:#8a948f;margin-top:20px;line-height:1.9}}
</style></head><body><div class="wrap">
<h1>REITs 研究卡 <em>· 全库 94 只</em></h1>
<div class="sub">每只一页：项目是什么、数据说了什么、监测指标、数据资产与溯源｜点击进入单页</div>
<div class="tools">
<input id="q" placeholder="搜索 代码 / 简称 / 业态 …">
<button class="btn on" data-f="all">全部</button>
<button class="btn" data-f="win">分派率 ≥5%</button>
<button class="btn" data-f="disc">折价（P/NAV&lt;1）</button>
</div>
<div class="grid" id="g">{''.join(cards)}</div>
<div class="foot">共 {len(cards)} 只｜数据截至 2026-11-02｜缺数据的卡片显示“—”</div>
</div>
<script>
const q=document.getElementById('q'),cards=[...document.querySelectorAll('.card')];let flt='all';
function apply(){{const s=q.value.trim().toLowerCase();cards.forEach(c=>{{
 const okF=flt==='all'||(flt==='win'&&parseFloat(c.querySelectorAll('.row b')[1].textContent)>=5)
  ||(flt==='disc'&&parseFloat(c.querySelectorAll('.row b')[2].textContent)<1);
 const okS=!s||c.innerText.toLowerCase().includes(s);c.style.display=okF&&okS?'':'none';}});}}
q.addEventListener('input',apply);
document.querySelectorAll('.btn').forEach(b=>b.addEventListener('click',()=>{{
 document.querySelectorAll('.btn').forEach(x=>x.classList.remove('on'));b.classList.add('on');flt=b.dataset.f;apply();}}));
</script></body></html>"""
open(OUT, "w", encoding="utf-8").write(html)
print("written", OUT, "cards", len(cards))
