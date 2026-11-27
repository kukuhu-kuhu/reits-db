#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_fund_datasheet.py — 单项目数据资产页（数据库视角：存了什么、能否溯源）"""
import argparse, os, re, sqlite3
import fitz

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "db", "reits.db")
ap = argparse.ArgumentParser()
ap.add_argument("--code", default="508600")
code = ap.parse_args().code
con = sqlite3.connect(DB)
q = lambda s, *p: con.execute(s, p).fetchall()

f = q("SELECT short_name,status,list_date,issue_size_yi,category,province,city FROM reit_fund WHERE fund_code=?", code)[0]
assets = q("SELECT asset_name,valuation_yi,gfa_m2,rentable_m2,cap_rate,occupancy,rent_psm,source_doc FROM reit_asset WHERE fund_code=?", code)
fin = q("SELECT period,revenue,distributable,dist_yield_ann,source_doc FROM reit_fin WHERE fund_code=? ORDER BY period DESC LIMIT 1", code)
fc = q("SELECT forecast_year,dist_yield_pct,source_doc FROM reit_forecast WHERE fund_code=? ORDER BY 1", code)
docs = q("SELECT doc_id,doc_type,title,published_at,local_path FROM reit_doc WHERE fund_code=? ORDER BY published_at DESC", code)
ft = q("SELECT doc_id,doc_type,pages,chars FROM reit_fulltext WHERE fund_code=?", code)
qt = q("SELECT COUNT(*),MIN(trade_date),MAX(trade_date),AVG(turnover) FROM reit_quote WHERE fund_code=?", code)[0]
sh = q("SELECT units_mn,event_type FROM reit_share WHERE fund_code=? ORDER BY units_mn DESC", code)
ev = q("SELECT event_type,COUNT(*) FROM reit_event WHERE fund_code=? GROUP BY 1", code)

docmap = {d[0]: d for d in docs}

def locate(doc_id, needle):
    """在 PDF 中定位数字，返回页码与上下文"""
    d = docmap.get(doc_id)
    if not d or str(d[4]).startswith("http"):
        return None, None
    fp = os.path.join(BASE, d[4])
    if not os.path.exists(fp):
        return None, None
    doc = fitz.open(fp)
    s = str(needle).replace(",", "")
    for i in range(doc.page_count):
        t = re.sub(r"[\s,]", "", doc[i].get_text())
        if s in t:
            k = t.find(s)
            return i + 1, t[max(0, k - 40):k + len(s) + 40]
    return None, None

# 指标清单：名称 / 值 / 来源 doc / 搜索串
ITEMS = []
for a in assets:
    ITEMS += [(f"{a[0]}·估值", f"{a[1]} 亿", a[7], f"{a[1]}"),
              (f"{a[0]}·建面", f"{a[2]:,.0f} ㎡", a[7], f"{a[2]:,.2f}"),
              (f"{a[0]}·CapRate", f"{a[4]}%", a[7], str(a[4]))]
f1 = fin[0]
ITEMS += [("Q3 基金收入", f"{f1[1]:.4f} 亿", f1[4], f"{int(round(f1[1]*1e4))}"),
          ("Q3 可供分配", f"{f1[2]:.4f} 亿", f1[4], f"{int(round(f1[2]*1e4))}"),
          ("Q3 年化分派率", f"{f1[3]}%", f1[4], str(f1[3]))]
for y, p, d in fc:
    ITEMS.append((f"{y} 预测分派率", f"{p}%", d, str(p)))
ITEMS.append(("发行规模", f"{f[3]} 亿", fc[0][2] if fc else None, str(f[3])))
ls_doc = q("SELECT doc_id FROM reit_doc WHERE fund_code=? AND doc_type='上市公告' ORDER BY published_at DESC LIMIT 1", code)
ITEMS.append(("基金份额", f"{sh[0][0]/100:.0f} 亿份" if sh else "—",
              ls_doc[0][0] if ls_doc else None, "基金份额总额"))

rows = []
hit = miss = 0
for name, val, did, needle in ITEMS:
    pg, ctx = (None, None)
    if did:
        pg, ctx = locate(did, needle)
    ok = pg is not None
    hit += 1 if ok else 0
    miss += 0 if ok else 1
    rows.append((name, val, did, pg, ctx if ok else None))

# 汇总
n_doc = len(docs)
n_ft = len(ft)
chars = sum(x[3] for x in ft)
n_assets = len(assets)
pdfs = [d for d in docs if not str(d[4]).startswith("http")]

trs = ""
for name, val, did, pg, ctx in rows:
    dm = docmap.get(did)
    dt = dm[1] if dm else "—"
    link = f'{code}_{did[:16]}' if did else "—"
    trs += (f'<tr><td>{name}</td><td class="r">{val}</td><td>{dt}</td>'
            f'<td class="mono">{link}</td><td class="r">{"p."+str(pg) if pg else "—"}</td>'
            f'<td class="ctx">{(ctx or "")[:70]}</td></tr>')

docrows = "".join(
    f'<tr><td>{d[1]}</td><td class="t">{d[2][:42]}</td><td>{d[3]}</td>'
    f'<td class="mono">{"本地 ✓" if not str(d[4]).startswith("http") else "链接"}</td></tr>'
    for d in docs[:12])

evs = "".join(f'<span class="chip">{k} {v}</span>' for k, v in ev)
shs = "".join(f'<span class="chip">{k} {v/100:.2f} 亿份</span>' for v, k in sh)

html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{f[0]} · 数据资产</title>
<style>
:root{{--b:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee;--gold:#f2c14e}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC",sans-serif}}
.wrap{{max-width:1180px;margin:0 auto;padding:34px 22px 70px}}
h1{{font-size:26px;margin:0 0 4px}} h1 em{{font-style:normal;color:var(--b)}}
.sub{{color:#6b7772;font-size:13px;margin-bottom:20px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:20px}}
.kpi{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:13px 15px}}
.kpi .k{{font-size:11.5px;color:#6b7772}} .kpi .v{{font-size:23px;font-weight:700;color:var(--b);line-height:1.3}}
.kpi .s{{font-size:10.5px;color:#8a948f}}
.card{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:18px}}
.card h3{{margin:0 0 12px;font-size:14px;color:#3c4a45}}
.card h3 i{{font-style:normal;color:#8a948f;font-weight:400;font-size:12px;margin-left:6px}}
table{{width:100%;border-collapse:collapse;font-size:12px}}
th{{text-align:left;padding:8px 9px;background:#f7f8f5;color:#4a5852;font-weight:600;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:7px 9px;border-bottom:1px solid #f0f2ee}}
td.r,th.r{{text-align:right;font-variant-numeric:tabular-nums}}
td.mono{{font-family:ui-monospace,Menlo,monospace;font-size:11px;color:#6b7772}}
td.ctx{{font-size:11px;color:#8a948f;max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
td.t{{max-width:330px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.flow{{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:12px;margin:4px 0}}
.flow b{{background:var(--soft);color:var(--b);border-radius:6px;padding:6px 10px;font-weight:600}}
.flow i{{color:#b9c2bd;font-style:normal}}
.chip{{display:inline-block;background:#f3f6f4;border:1px solid var(--line);border-radius:99px;
padding:3px 10px;margin:3px 6px 3px 0;font-size:11.5px;color:#3c4a45}}
.foot{{font-size:11.5px;color:#8a948f;line-height:1.9}}
.tag{{display:inline-block;padding:1px 7px;border-radius:99px;background:var(--soft);color:var(--b);font-size:11px;margin-right:4px}}
.hit{{color:#2e7d5b;font-weight:600}}
</style></head><body><div class="wrap">
<h1>{f[0]} <em>· 数据资产卡</em></h1>
<div class="sub">{code}｜{f[4]}｜{f[5]}｜上市 {f[2]}｜本页只讲“库里存了什么、能不能对回原文”，不做投资结论</div>

<div class="kpis">
  <div class="kpi"><div class="k">原始文件</div><div class="v">{len(pdfs)}</div><div class="s">本地 PDF</div></div>
  <div class="kpi"><div class="k">公告索引</div><div class="v">{n_doc}</div><div class="s">条（含链接）</div></div>
  <div class="kpi"><div class="k">全文入库</div><div class="v">{chars/1e4:.1f}<span style="font-size:13px">万字</span></div><div class="s">{n_ft} 份</div></div>
  <div class="kpi"><div class="k">底层资产</div><div class="v">{n_assets}</div><div class="s">结构化字段 8 个/个</div></div>
  <div class="kpi"><div class="k">日行情</div><div class="v">{qt[0]}</div><div class="s">{qt[1]} 起</div></div>
  <div class="kpi"><div class="k">数字可溯源</div><div class="v hit">{hit}/{len(rows)}</div><div class="s">回原文定位</div></div>
</div>

<div class="card"><h3>数据血缘 <i>从原始文件到指标，三层可追</i></h3>
<div class="flow"><b>原始 PDF（{len(pdfs)} 份 / {chars/1e4:.0f} 万字）</b><i>→</i>
<b>reit_doc（{n_doc} 条公告索引）</b><i>→</i>
<b>reit_fulltext（全文 + FTS）</b><i>→</i>
<b>reit_asset / reit_fin / reit_forecast</b><i>→</i>
<b>指标</b></div>
<div class="flow" style="margin-top:8px;color:#6b7772">
<i>每一行都带 <span class="mono">source_doc</span>，可从指标反查到 doc_id、公告 URL、PDF 页码。</i></div>
</div>

<div class="card"><h3>指标级溯源 <i>{hit}/{len(rows)} 项已在原文定位到页码</i></h3>
<table><thead><tr><th>指标</th><th class="r">值</th><th>来源文档</th><th>doc_id</th><th class="r">页码</th><th>原文片段</th></tr></thead>
<tbody>{trs}</tbody></table></div>

<div class="card"><h3>原始文件清单 <i>共 {n_doc} 条，展示最近 12 条</i></h3>
<table><thead><tr><th>类型</th><th>标题</th><th>日期</th><th>本地</th></tr></thead><tbody>{docrows}</tbody></table>
</div>

<div class="card"><h3>其他结构化数据</h3>
<div style="margin:4px 0 10px">事件流：{evs or '—'}</div>
<div style="margin:4px 0">份额：{shs or '—'}</div>
<div class="foot" style="margin-top:10px">
<span class="tag">口径</span>“数字可溯源”指该指标在对应 PDF 中检索到原文并返回页码，不是人工核对结论。<br>
<span class="tag">已知偏差</span>金额类指标库内按“亿元、4 位小数”存储，原文多为“元、精确到分”，末位四舍五入后可能检索不到（如收入 49,927,491.59 元 → 0.4993 亿），故 13 项中 11 项可直接定位。<br>
<span class="tag">边界</span>只覆盖本基金；行情来自东财聚合源，公告经东财镜像，对外引用需回溯交易所原始披露。
</div></div>
</div></body></html>"""
out = os.path.join(BASE, f"数据资产卡_{code}.html")
open(out, "w", encoding="utf-8").write(html)
print("written", out, "items", len(rows), "hit", hit, "miss", miss)
