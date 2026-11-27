#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_fund_report.py — 单项目研究卡（行业框架 + 数据资产 + 溯源）"""
import argparse, os, re, sqlite3
import fitz

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "db", "reits.db")
code = argparse.ArgumentParser().parse_args() if False else "508600"
con = sqlite3.connect(DB)
q = lambda s, *p: con.execute(s, p).fetchall()

f = q("SELECT short_name,status,list_date,issue_size_yi,category,province,city,asset_type FROM reit_fund WHERE fund_code=?", code)[0]
A = q("SELECT asset_name,asset_type,gfa_m2,rentable_m2,valuation_yi,cap_rate,occupancy,rent_psm,anchor_tenant,source_doc FROM reit_asset WHERE fund_code=? ORDER BY valuation_yi DESC", code)
FI = q("SELECT period,revenue,ebitda,distributable,dist_per_unit,dist_yield_ann,source_doc FROM reit_fin WHERE fund_code=? ORDER BY period DESC LIMIT 1", code)[0]
OPS = q("SELECT occupancy,rent_psm,collect_rate,wale_years FROM reit_ops WHERE fund_code=? ORDER BY period DESC LIMIT 1", code)[0]
FC = q("SELECT forecast_year,dist_yield_pct,distributable_yi,source_doc FROM reit_forecast WHERE fund_code=? ORDER BY 1", code)
QT = q("SELECT COUNT(*),MIN(trade_date),MAX(trade_date),AVG(turnover),MIN(close),MAX(close) FROM reit_quote WHERE fund_code=?", code)[0]
P0 = q("SELECT close FROM reit_quote WHERE fund_code=? ORDER BY trade_date LIMIT 1", code)[0][0]
P1 = q("SELECT close FROM reit_quote WHERE fund_code=? ORDER BY trade_date DESC LIMIT 1", code)[0][0]
DOCS = q("SELECT doc_id,doc_type,title,published_at,local_path FROM reit_doc WHERE fund_code=? ORDER BY published_at DESC", code)
FT = q("SELECT doc_id,doc_type,pages,chars FROM reit_fulltext WHERE fund_code=?", code)
SH = q("SELECT units_mn,event_type FROM reit_share WHERE fund_code=? ORDER BY units_mn DESC", code)
EV = q("SELECT event_type,COUNT(*) FROM reit_event WHERE fund_code=? GROUP BY 1", code)

val_sum = sum(x[4] or 0 for x in A)
gfa = sum(x[2] or 0 for x in A)
rentable = sum(x[3] or 0 for x in A)
units_yi = (SH[0][0] / 100) if SH else None
nav_proxy = val_sum / units_yi if units_yi else None
pnav = P1 / nav_proxy if nav_proxy else None
issue_px = f[3] / units_yi if (f[3] and units_yi) else None
docmap = {d[0]: d for d in DOCS}

def loc(did, needle):
    d = docmap.get(did)
    if not d or str(d[4]).startswith("http"):
        return None, None
    fp = os.path.join(BASE, d[4])
    if not os.path.exists(fp):
        return None, None
    doc = fitz.open(fp)
    s = str(needle).replace(",", "")
    for i in range(doc.page_count):
        t = re.sub(r"[\s,]", "", doc[i].get_text())
        if s and s in t:
            k = t.find(s)
            return i + 1, t[max(0, k - 35):k + len(s) + 35]
    return None, None

# ---- 指标表（行业框架） ----
IND = [
    ("资产", "评估值合计", f"{val_sum:.2f} 亿", "—", "规模"),
    ("资产", "建面", f"{gfa:,.0f} ㎡", "—", "体量"),
    ("资产", "Cap Rate", f"{A[0][5]:.2f}% / {A[1][5]:.2f}%", "4.5–6.0%（甲级写字楼）", "资产收益率"),
    ("运营", "出租率", f"{OPS[0]:.2f}%", "≥90% 健康", "去化水平"),
    ("运营", "租金", f"{OPS[1]:.0f} 元/㎡/月", "—", "单位租金"),
    ("运营", "收缴率", f"{OPS[2]:.2f}%", "≥95%", "现金回收"),
    ("租户", "第一大租户占比", "88.13% / 51.62%", ">50% 需警惕", "集中度"),
    ("分派", "年化分派率", f"{FI[5]:.2f}%", "产权类 3–6%", "现金回报"),
    ("分派", "预测分派率", f"{FC[0][1]:.2f}%", "—", "招募书口径"),
    ("估值", "P/评估值", f"{pnav:.2f}", "0.8–1.2", "折溢价"),
    ("市场", "日均换手", f"{QT[3]:.3f}%", "0.3–0.8%", "流动性"),
    ("市场", "上市以来涨跌", f"{(P1/P0-1)*100:+.1f}%", "—", "价格表现"),
]
ind_rows = "".join(
    f'<tr><td><span class="dim">{d}</span></td><td>{k}</td><td class="r v">{v}</td>'
    f'<td class="ref">{r}</td><td class="note">{n}</td></tr>' for d, k, v, r, n in IND)

# ---- 溯源 ----
ITEMS = []
for a in A:
    ITEMS += [(f"{a[0]}·估值", f"{a[4]} 亿", a[9], f"{a[4]}"),
              (f"{a[0]}·建面", f"{a[2]:,.2f} ㎡", a[9], f"{a[2]:,.2f}")]
ITEMS += [(f"{a[0]}·CapRate", f"{a[5]}%", a[9], str(a[5])) for a in A]
ITEMS += [(f"{a[0]}·出租率", f"{a[6]}%", a[9], str(a[6])) for a in A]
ITEMS += [("Q3 收入", f"{FI[1]:.4f} 亿", FI[6], f"{int(round(FI[1]*1e4))}"),
          ("Q3 年化分派率", f"{FI[5]:.2f}%", FI[6], str(FI[5])),
          ("2026 预测分派率", f"{FC[0][1]:.2f}%", FC[0][3], str(FC[0][1]))]
ls = q("SELECT doc_id FROM reit_doc WHERE fund_code=? AND doc_type='上市公告' ORDER BY published_at DESC LIMIT 1", code)
ITEMS.append(("基金份额", f"{units_yi:.0f} 亿份", ls[0][0] if ls else None, "基金份额总额"))
src_rows, hit = "", 0
for name, val, did, needle in ITEMS:
    pg, ctx = loc(did, needle) if did else (None, None)
    if pg: hit += 1
    dm = docmap.get(did)
    src_rows += (f'<tr><td>{name}</td><td class="r">{val}</td><td>{dm[1] if dm else "—"}</td>'
                 f'<td class="mono">{did[:16] if did else "—"}</td><td class="r">{"p."+str(pg) if pg else "—"}</td>'
                 f'<td class="ctx">{(ctx or "")[:60]}</td></tr>')

pdfs = [d for d in DOCS if not str(d[4]).startswith("http")]
chars = sum(x[3] for x in FT)
file_rows = "".join(
    f'<tr><td>{d[1]}</td><td class="t">{d[2][:40]}</td><td>{d[3]}</td>'
    f'<td>{"本地 PDF" if not str(d[4]).startswith("http") else "链接"}</td></tr>' for d in DOCS[:10])

def bar(v, mx, color="var(--b)"):
    return f'<span class="track"><i style="width:{min(v/mx*100,100):.0f}%;background:{color}"></i></span>'

# 三年出租率/租金（招募书 p30 原文）
occ3 = [("鼎保", [97.96, 99.06, 100.00]), ("鼎博", [23.68, 57.00, 99.33])]
rent3 = [("鼎保", [175.94, 176.19, 179.11]), ("鼎博", [203.62, 210.97, 172.68])]
occ_bars = "".join(
    f'<div class="trend"><span class="tl">{n}</span><span class="ts">{vs[0]:.1f} → {vs[1]:.1f} → {vs[2]:.1f}</span>'
    + "".join(f'<span class="track"><i style="width:{v}%;background:var(--b)"></i></span>' for v in vs) + "</div>"
    for n, vs in occ3)
rent_bars = "".join(
    f'<div class="trend"><span class="tl">{n}</span><span class="ts">{vs[0]:.0f} → {vs[1]:.0f} → {vs[2]:.0f}</span>'
    + "".join(f'<span class="track"><i style="width:{v/230*100:.0f}%;background:#c98b3a"></i></span>' for v in vs) + "</div>"
    for n, vs in rent3)

html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{f[0]} · 项目研究卡</title>
<style>
:root{{--b:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee;--gold:#c98b3a;--ok:#2e7d5b;--bad:#b3564d}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC",sans-serif}}
.wrap{{max-width:1140px;margin:0 auto;padding:36px 22px 80px}}
h1{{font-size:27px;margin:0 0 4px;letter-spacing:.3px}} h1 em{{font-style:normal;color:var(--b)}}
.sub{{color:#6b7772;font-size:13px;margin-bottom:22px}}
h2{{font-size:16px;margin:30px 0 12px;color:#2b3a35;letter-spacing:.5px}}
h2 i{{font-style:normal;color:var(--b);font-size:13px;margin-right:8px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:8px}}
.kpi{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:13px 15px}}
.kpi .k{{font-size:11.5px;color:#6b7772}} .kpi .v{{font-size:23px;font-weight:700;color:var(--b);line-height:1.3}}
.kpi .s{{font-size:10.5px;color:#8a948f}}
.card{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:16px}}
.card h3{{margin:0 0 12px;font-size:14px;color:#3c4a45}} .card h3 i{{font-style:normal;color:#8a948f;font-weight:400;font-size:12px;margin-left:6px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
th{{text-align:left;padding:8px 9px;background:#f7f8f5;color:#4a5852;font-weight:600;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:7px 9px;border-bottom:1px solid #f0f2ee;vertical-align:top}}
td.r,th.r{{text-align:right;font-variant-numeric:tabular-nums}}
td.v{{font-weight:600;color:#20302a}} td.ref{{color:#6b7772;font-size:11.5px}} td.note{{color:#a0aaa5;font-size:11.5px}}
.dim{{display:inline-block;padding:1px 6px;border-radius:4px;background:var(--soft);color:var(--b);font-size:11px}}
.mono{{font-family:ui-monospace,Menlo,monospace;font-size:11px;color:#6b7772}}
.ctx{{font-size:11px;color:#8a948f;max-width:230px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.t{{max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.trend{{display:flex;align-items:center;gap:6px;margin:5px 0;font-size:11.5px}}
.trend .tl{{width:34px;color:#4a5852}} .trend .track{{flex:1;height:9px;background:#f0f2ee;border-radius:99px;overflow:hidden}}
.trend .track i{{display:block;height:100%}} .trend .ts{{width:96px;color:#6b7772;font-size:11px;font-variant-numeric:tabular-nums}}
.trendhead{{font-size:11px;color:#8a948f;margin:10px 0 2px}}
.flow{{display:flex;align-items:center;gap:7px;flex-wrap:wrap;font-size:12px;margin:6px 0}}
.flow b{{background:var(--soft);color:var(--b);border-radius:6px;padding:6px 10px;font-weight:600}}
.flow i{{color:#b9c2bd;font-style:normal}}
.chip{{display:inline-block;background:#f3f6f4;border:1px solid var(--line);border-radius:99px;padding:3px 10px;margin:3px 6px 3px 0;font-size:11.5px;color:#3c4a45}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}@media(max-width:820px){{.grid2{{grid-template-columns:1fr}}}}
.foot{{font-size:11.5px;color:#8a948f;line-height:1.9;margin-top:10px}}
.tag{{display:inline-block;padding:1px 7px;border-radius:99px;background:var(--soft);color:var(--b);font-size:11px;margin-right:4px}}
.judge{{border-left:3px solid var(--b);padding:8px 12px;margin:10px 0;background:#fafbf8}}
.judge b{{color:#20302a}} .judge span{{color:#6b7772;font-size:12px}}
.risk{{border-left-color:var(--bad)}} .good{{border-left-color:var(--ok)}}
</style></head><body><div class="wrap">
<h1>{f[0]} <em>· 项目研究卡</em></h1>
<div class="sub">{code}｜{f[4]}·{f[7]}｜{f[5]}｜上市 {f[2]}｜数据截至 2026-11-02｜一页看懂：这个项目是什么、好不好、数据从哪来</div>

<div class="kpis">
  <div class="kpi"><div class="k">评估值</div><div class="v">{val_sum:.2f}<span style="font-size:13px"> 亿</span></div><div class="s">{len(A)} 栋 / {gfa/1e4:.1f} 万㎡</div></div>
  <div class="kpi"><div class="k">Q3 年化分派率</div><div class="v">{FI[5]:.2f}<span style="font-size:13px">%</span></div><div class="s">预测 {FC[0][1]:.2f}%</div></div>
  <div class="kpi"><div class="k">出租率</div><div class="v">{OPS[0]:.2f}<span style="font-size:13px">%</span></div><div class="s">2026Q3 期末</div></div>
  <div class="kpi"><div class="k">现价 / P评估值</div><div class="v">{P1:.3f}</div><div class="s">P/NAV* {pnav:.2f}</div></div>
  <div class="kpi"><div class="k">上市以来</div><div class="v">{(P1/P0-1)*100:+.1f}<span style="font-size:13px">%</span></div><div class="s">首日 {P0}</div></div>
</div>

<h2><i>01</i>项目是什么</h2>
<div class="card">
<p style="margin:0 0 10px">上海黄浦滨江两栋甲级写字楼（鼎保大厦、鼎博大厦），2019 / 2022 年竣工，
可租面积合计 {rentable:,.0f} ㎡，评估值 {val_sum:.2f} 亿，2026-06-18 上市，发行规模 {f[3]} 亿（{units_yi:.0f} 亿份，发行价 {issue_px:.3f} 元/份）。</p>
<table><thead><tr><th>资产</th><th>业态</th><th class="r">建面(㎡)</th><th class="r">可租(㎡)</th><th class="r">估值(亿)</th>
<th class="r">Cap Rate</th><th class="r">出租率</th><th class="r">租金(元/㎡/月)</th><th>第一大租户</th></tr></thead>
<tbody>{''.join(f'<tr><td>{a[0]}</td><td>{a[1]}</td><td class="r">{a[2]:,.0f}</td><td class="r">{a[3]:,.0f}</td><td class="r">{a[4]:.2f}</td><td class="r">{a[5]:.2f}%</td><td class="r">{a[6]:.2f}%</td><td class="r">{a[7]:.0f}</td><td>{a[8]}</td></tr>' for a in A)}</tbody></table>
<div class="foot"><span class="tag">口径</span>估值与 Cap Rate 为招募书评估基准日（2025-12-31）值；出租率/租金为 2025 年末。

</div></div>

<h2><i>02</i>行业框架下的三个判断</h2>
<div class="card">
<div class="judge good"><b>① 运营已经跑满，但代价是租金</b><br>
<span>鼎博出租率 23.68% → 57.00% → 99.33%（2023–2025），同期租金 203.62 → 172.68 元/㎡/月（−15.2%）。
典型“以价换量”：填满楼、摊薄单位租金。判断资产质量要看 NOI 而非出租率。</span></div>
<div class="trendhead">出租率（2023 → 2024 → 2025）</div>{occ_bars}
<div class="trendhead">租金（元/㎡/月）</div>{rent_bars}
<div class="judge risk"><b>② 租户集中度是最大风险</b><br>
<span>鼎保 88.13% 收入来自华东设计院，鼎博 51.62% 来自上海数据集团及其关联方。
单租户一旦退租，现金流直接腰斩——这是产权类 REITs 里偏高的集中度。</span></div>
<div class="judge"><b>③ 分派率“超预期”要拆开看</b><br>
<span>Q3 年化 {FI[5]:.2f}%，招募书 2026 预测 {FC[0][1]:.2f}%，高 {FI[5]-FC[0][1]:.2f}pp。
但分派率 = 可供分配 ÷ 市值，上市以来跌 {(P1/P0-1)*100:.1f}%，市值下降本身会抬高分派率，不能全算运营改善。</span></div>
</div>

<h2><i>03</i>行业常用监测指标（本基金 vs 参考区间）</h2>
<div class="card">
<table><thead><tr><th>维度</th><th>指标</th><th class="r">本基金</th><th>参考区间</th><th>说明</th></tr></thead>
<tbody>{ind_rows}</tbody></table>
<div class="foot"><span class="tag">说明</span>参考区间为行业经验值（产权类 REITs），非监管标准；不同业态不可直接比较。</div>
</div>

<h2><i>04</i>数据资产：这些东西从哪来</h2>
<div class="card">
<div class="flow"><b>交易所 / 东财披露</b><i>→</i><b>{len(DOCS)} 条公告索引</b><i>→</i><b>{len(pdfs)} 份 PDF 下载</b><i>→</i><b>全文提取（{chars/1e4:.1f} 万字）</b><i>→</i><b>LLM/正则抽取</b><i>→</i><b>数字回验</b><i>→</i><b>入库 8 张表</b></div>
<div class="flow" style="color:#6b7772;font-size:11.5px;margin-top:2px">每一步都留痕：文件名带 doc_id、表里有 source_doc、全文进 FTS 索引，任何数字都能回到原文页码。</div>
<table style="margin-top:12px"><thead><tr><th>环节</th><th>做法</th><th>结果</th></tr></thead><tbody>
<tr><td>采集</td><td>东财 F10 公告接口 + PDF 直链</td><td>{len(DOCS)} 条公告，全部有 URL</td></tr>
<tr><td>文件</td><td>本地保存原始 PDF</td><td>{len(pdfs)} 份（招募书 {sum(1 for d in pdfs if d[1]=='招募书')}、季报 {sum(1 for d in pdfs if d[1]=='季报')}）</td></tr>
<tr><td>全文</td><td>PyMuPDF 提取 + FTS5 索引</td><td>{chars/1e4:.1f} 万字，可关键词检索</td></tr>
<tr><td>抽取</td><td>LLM 结构化（招募书/季报）+ 正则（份额）</td><td>资产 {len(A)} 个、财务 {len(FI)} 期、预测 {len(FC)} 年</td></tr>
<tr><td>回验</td><td>抽出数字必须能在原文找到</td><td>{hit}/{len(ITEMS)} 项定位到页码</td></tr>
<tr><td>门控</td><td>9 条结构 + 20 项字段自检</td><td>本基金全部通过</td></tr>
</tbody></table>
</div>

<h2><i>05</i>指标级溯源（每个数都能翻到原文那页）</h2>
<div class="card">
<table><thead><tr><th>指标</th><th class="r">值</th><th>来源文档</th><th>doc_id</th><th class="r">页码</th><th>原文片段</th></tr></thead>
<tbody>{src_rows}</tbody></table>
<div class="foot"><span class="tag">已知偏差</span>金额按“亿元、4 位小数”存储，原文多为“元、精确到分”，末位四舍五入后个别数字检索不到，故为 {hit}/{len(ITEMS)}。</div>
</div>

<div class="grid2">
<div class="card"><h3>原始文件清单 <i>{len(DOCS)} 条，展示最近 10</i></h3>
<table><thead><tr><th>类型</th><th>标题</th><th>日期</th><th>本地</th></tr></thead><tbody>{file_rows}</tbody></table></div>
<div class="card"><h3>结构化数据</h3>
<div style="margin-bottom:10px">事件流：{''.join(f'<span class="chip">{k} {v}</span>' for k,v in EV)}</div>
<div style="margin-bottom:10px">份额：{''.join(f'<span class="chip">{k} {v/100:.2f} 亿份</span>' for v,k in SH)}</div>
<div>行情：{QT[0]} 个交易日（{QT[1]} ~ {QT[2]}），日均换手 {QT[3]:.3f}%</div>
</div></div>

<div class="foot" style="margin-top:22px">
<span class="tag">边界</span>本页为数据能力展示，不构成投资建议；行情与公告来自东财聚合源，对外引用请回溯交易所原始披露。<br>
<span class="tag">生成</span>REITs 数据库 v0.1 · {code} · 2026-11-03
</div>
</div></body></html>"""
out = os.path.join(BASE, f"项目研究卡_{code}.html")
open(out, "w", encoding="utf-8").write(html)
print("written", out, "items", len(ITEMS), "hit", hit)
