#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_fund_universal.py — 全库统一研究卡（数据驱动，缺数据自动降级）"""
import os, re, sqlite3, sys
import fitz

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "db", "reits.db")
OUTDIR = os.path.join(BASE, "研究卡")
os.makedirs(OUTDIR, exist_ok=True)

con = sqlite3.connect(DB)
q = lambda s, *p: con.execute(s, p).fetchall()
cut = con.execute("SELECT MAX(trade_date) FROM reit_quote").fetchone()[0]


def fmt(v, d=2, suf=""):
    return "—" if v is None or v == "" else f"{v:,.{d}f}{suf}"


def build(code, do_locate=False):
    f = q("SELECT short_name,status,list_date,issue_size_yi,category,asset_type,province,city FROM reit_fund WHERE fund_code=?", code)[0]
    A = q("SELECT asset_name,asset_type,gfa_m2,rentable_m2,valuation_yi,cap_rate,occupancy,rent_psm,anchor_tenant,source_doc FROM reit_asset WHERE fund_code=? ORDER BY valuation_yi DESC", code)
    FI = q("SELECT period,revenue,ebitda,distributable,dist_per_unit,dist_yield_ann,source_doc FROM reit_fin WHERE fund_code=? ORDER BY period DESC LIMIT 1", code)
    OPS = q("SELECT period,occupancy,rent_psm,collect_rate FROM reit_ops WHERE fund_code=? ORDER BY period DESC LIMIT 6", code)
    FC = q("SELECT forecast_year,dist_yield_pct,distributable_yi,source_doc FROM reit_forecast WHERE fund_code=? ORDER BY 1", code)
    QT = q("SELECT COUNT(*),MIN(trade_date),MAX(trade_date),AVG(turnover) FROM reit_quote WHERE fund_code=?", code)[0]
    P0 = q("SELECT close FROM reit_quote WHERE fund_code=? ORDER BY trade_date LIMIT 1", code)
    P1 = q("SELECT close FROM reit_quote WHERE fund_code=? ORDER BY trade_date DESC LIMIT 1", code)
    NAV = q("SELECT nav,p_nav FROM reit_valuation WHERE fund_code=? AND source='annual_report_nav'", code)
    DOCS = q("SELECT doc_id,doc_type,title,published_at,local_path FROM reit_doc WHERE fund_code=? ORDER BY published_at DESC", code)
    FT = q("SELECT COUNT(*),COALESCE(SUM(chars),0) FROM reit_fulltext WHERE fund_code=?", code)[0]
    SH = q("SELECT units_mn,event_type FROM reit_share WHERE fund_code=? ORDER BY units_mn DESC", code)
    EV = q("SELECT event_type,COUNT(*) FROM reit_event WHERE fund_code=? GROUP BY 1", code)
    HIST = q("SELECT a.asset_name,h.year,h.occupancy,h.rent_psm FROM reit_asset_hist h JOIN reit_asset a ON a.asset_id=h.asset_id WHERE h.fund_code=? ORDER BY a.asset_name,h.year", code)

    f0 = P0[0][0] if P0 else None
    f1v = P1[0][0] if P1 else None
    val_sum = sum(x[4] or 0 for x in A) or None
    gfa = sum(x[2] or 0 for x in A) or None
    rentable = sum(x[3] or 0 for x in A) or None
    units_yi = (SH[0][0] / 100) if SH else None
    nav_proxy = (val_sum / units_yi) if (val_sum and units_yi) else None
    pnav = (f1v / nav_proxy) if (f1v and nav_proxy) else None
    nav_real = NAV[0][0] if NAV else None
    pnav_real = (f1v / nav_real) if (f1v and nav_real) else None

    fi = FI[0] if FI else (None,) * 7
    ops = OPS[0] if OPS else (None,) * 4

    # 趋势（季报序列，倒序转正序）
    trend = list(reversed(OPS))
    t_occ = [x[1] for x in trend if x[1] is not None]
    t_rent = [x[2] for x in trend if x[2] is not None]

    hist_block = ""
    if HIST:
        _by = {}
        for _n, _y, _o, _r in HIST:
            _by.setdefault(_n, {})[_y] = _o
        _rows = ""
        for _n, _d in _by.items():
            _ys = sorted(_d)
            _bars = "".join('<span class="tb"><i style="width:%d%%"></i></span>' % min((_d[_y] or 0), 100) for _y in _ys)
            _vals = " / ".join(("%.1f" % _d[_y]) if _d[_y] is not None else "—" for _y in _ys)
            _rows += '<div class="tr"><span class="tn">%s</span>%s<span class="tv">%s</span></div>' % (_n, _bars, _vals)
        if _rows:
            hist_block = ('<div class="card"><h3>三年出租率（招募书表1-3）</h3>' + _rows
                          + '<div class="foot">数据来自招募说明书原文；条形为各年末出租率。</div></div>')

    # 判断（规则）
    judges = []
    conc = [(a[0], a[8]) for a in A if a[8]]
    if conc:
        judges.append(("risk", "租户集中度", "；".join(f"{n} 第一大租户为 {t}" for n, t in conc[:2])))
    if len(t_occ) >= 2:
        d = t_occ[-1] - t_occ[0]
        judges.append(("good" if d >= 0 else "risk", "出租率趋势",
                       f"最近 {len(t_occ)} 期 {t_occ[0]:.1f}% → {t_occ[-1]:.1f}%（{d:+.1f}pp）"))
    if len(t_rent) >= 2 and t_rent[0]:
        d = (t_rent[-1] / t_rent[0] - 1) * 100
        judges.append(("risk" if d < -3 else "good", "租金趋势",
                       f"最近 {len(t_rent)} 期 {t_rent[0]:.0f} → {t_rent[-1]:.0f} 元/㎡/月（{d:+.1f}%）"))
    if fi[5] is not None and FC and FC[0][1] is not None:
        d = fi[5] - FC[0][1]
        judges.append(("good" if d >= 0 else "risk", "分派率兑现",
                       f"Q3 年化 {fi[5]:.2f}% vs 预测 {FC[0][1]:.2f}%（{d:+.2f}pp）"))
    if f0 and f1v:
        d = (f1v / f0 - 1) * 100
        judges.append(("bad" if d < 0 else "good", "上市表现", f"首日 {f0} → 现价 {f1v}（{d:+.1f}%）"))

    # 资产行
    a_rows = "".join(
        f'<tr><td>{a[0]}</td><td>{a[1] or "—"}</td><td class="r">{fmt(a[2],0)}</td><td class="r">{fmt(a[3],0)}</td>'
        f'<td class="r">{fmt(a[4])}</td><td class="r">{fmt(a[5],2,"%")}</td><td class="r">{fmt(a[6],2,"%")}</td>'
        f'<td class="r">{fmt(a[7],0)}</td><td>{a[8] or "—"}</td></tr>' for a in A)

    # 判断块
    j_html = "".join(
        f'<div class="judge {c}"><b>{t}</b><br><span>{d}</span></div>' for c, t, d in judges[:4])

    # 指标表
    IND = [("资产", "评估值", fmt(val_sum) + " 亿", "—"), ("资产", "建面", fmt(gfa, 0) + " ㎡", "—"),
           ("运营", "出租率", fmt(ops[1], 2, "%"), "≥90%"),
           ("运营", "租金", fmt(ops[2], 0), "—"),
           ("运营", "收缴率", fmt(ops[3], 2, "%"), "≥95%"),
           ("分派", "年化分派率", fmt(fi[5], 2, "%"), "产权类 3–6%"),
           ("分派", "预测分派率", fmt(FC[0][1], 2, "%") if FC else "—", "—"),
           ("估值", "P/NAV", fmt(pnav_real or pnav), "0.8–1.2"),
           ("市场", "日均换手", fmt(QT[3], 3, "%"), "0.3–0.8%"),
           ("市场", "上市以来", f"{(f1v/f0-1)*100:+.1f}%" if (f0 and f1v) else "—", "—")]
    ind_rows = "".join(
        f'<tr><td><span class="dim">{d}</span></td><td>{k}</td><td class="r v">{v}</td><td class="ref">{r}</td></tr>'
        for d, k, v, r in IND)

    # 溯源（批量版默认不定位，精修时开启）
    loc_rows = ""
    if do_locate:
        docmap = {d[0]: d for d in DOCS}
        items = []
        for a in A:
            items.append((f"{a[0]}·估值", fmt(a[4]) + " 亿", a[9], str(a[4])))
        items.append(("Q3 分派率", fmt(fi[5], 2, "%"), fi[6], str(fi[5])))
        for name, val, did, needle in items:
            pg = None
            d = docmap.get(did)
            if d and not str(d[4]).startswith("http"):
                fp = os.path.join(BASE, d[4])
                if os.path.exists(fp):
                    try:
                        doc = fitz.open(fp)
                        if doc.page_count < 120:
                            s = str(needle).replace(",", "")
                            for i in range(doc.page_count):
                                if s in re.sub(r"[\s,]", "", doc[i].get_text()):
                                    pg = i + 1; break
                    except Exception:
                        pass
            loc_rows += (f'<tr><td>{name}</td><td class="r">{val}</td><td>{d[1] if d else "—"}</td>'
                         f'<td class="mono">{did[:16] if did else "—"}</td><td class="r">{"p."+str(pg) if pg else "—"}</td></tr>')

    ev_html = "".join(f'<span class="chip">{k} {v}</span>' for k, v in EV)
    sh_html = "".join(f'<span class="chip">{k} {v/100:.2f} 亿份</span>' for v, k in SH)
    file_rows = "".join(f'<tr><td>{d[1]}</td><td class="t">{d[2][:34]}</td><td>{d[3]}</td></tr>' for d in DOCS[:6])
    pdfs = [d for d in DOCS if not str(d[4]).startswith("http")]

    trace_block = ""
    if loc_rows:
        trace_block = f'''<h2><i>05</i>指标级溯源（每个数都能翻到原文那页）</h2>
<div class="card"><table><thead><tr><th>指标</th><th class="r">值</th><th>来源文档</th><th>doc_id</th><th class="r">页码</th></tr></thead>
<tbody>{loc_rows}</tbody></table></div>'''

    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{f[0]} · 研究卡</title>
<style>
:root{{--b:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee;--ok:#2e7d5b;--bad:#b3564d}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC",sans-serif}}
.wrap{{max-width:1080px;margin:0 auto;padding:32px 22px 64px}}
h1{{font-size:25px;margin:0 0 4px}} h1 em{{font-style:normal;color:var(--b)}}
.sub{{color:#6b7772;font-size:12.5px;margin-bottom:18px}}
h2{{font-size:15px;margin:26px 0 10px;color:#2b3a35}} h2 i{{font-style:normal;color:var(--b);font-size:12px;margin-right:7px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(132px,1fr));gap:9px;margin-bottom:6px}}
.kpi{{background:#fff;border:1px solid var(--line);border-radius:11px;padding:12px 14px}}
.kpi .k{{font-size:11px;color:#6b7772}} .kpi .v{{font-size:21px;font-weight:700;color:var(--b);line-height:1.3}}
.kpi .s{{font-size:10px;color:#8a948f}}
.card{{background:#fff;border:1px solid var(--line);border-radius:11px;padding:16px 18px;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse;font-size:12px}}
th{{text-align:left;padding:7px 8px;background:#f7f8f5;color:#4a5852;font-weight:600;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:6px 8px;border-bottom:1px solid #f0f2ee}} td.r,th.r{{text-align:right;font-variant-numeric:tabular-nums}}
td.v{{font-weight:600}} td.ref{{color:#6b7772;font-size:11px}}
.dim{{display:inline-block;padding:1px 6px;border-radius:4px;background:var(--soft);color:var(--b);font-size:10.5px}}
.mono{{font-family:ui-monospace,Menlo,monospace;font-size:10.5px;color:#6b7772}}
.t{{max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.judge{{border-left:3px solid var(--b);padding:7px 11px;margin:8px 0;background:#fafbf8;font-size:12.5px}}
.judge b{{color:#20302a}} .judge span{{color:#5a6a64}}
.judge.risk{{border-left-color:var(--bad)}} .judge.good{{border-left-color:var(--ok)}}
.tr{{display:flex;align-items:center;gap:5px;margin:5px 0;font-size:11.5px}}
.tr .tn{{width:110px;color:#4a5852;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.tr .tb{{flex:1;height:9px;background:#f0f2ee;border-radius:99px;overflow:hidden;max-width:150px}}
.tr .tb i{{display:block;height:100%;background:var(--b)}}
.tr .tv{{width:110px;text-align:right;color:#6b7772;font-variant-numeric:tabular-nums}}
.chip{{display:inline-block;background:#f3f6f4;border:1px solid var(--line);border-radius:99px;padding:2px 9px;margin:3px 5px 3px 0;font-size:11px}}
.foot{{font-size:11px;color:#8a948f;line-height:1.8;margin-top:8px}}
.tag{{display:inline-block;padding:1px 7px;border-radius:99px;background:var(--soft);color:var(--b);font-size:10.5px;margin-right:4px}}
</style></head><body><div class="wrap">
<h1>{f[0]} <em>· 研究卡</em></h1>
<div class="sub">{code}｜{f[4]}·{f[5] or "—"}｜{f[6] or "—"}｜上市 {f[2] or "—"}｜数据截至 {cut}</div>
<div class="kpis">
  <div class="kpi"><div class="k">评估值</div><div class="v">{fmt(val_sum)}<span style="font-size:12px"> 亿</span></div><div class="s">{len(A)} 个资产</div></div>
  <div class="kpi"><div class="k">年化分派率</div><div class="v">{fmt(fi[5],2)}<span style="font-size:12px">%</span></div><div class="s">{fi[0] or "—"}</div></div>
  <div class="kpi"><div class="k">出租率</div><div class="v">{fmt(ops[1],2)}<span style="font-size:12px">%</span></div><div class="s">{ops[0] or "—"}</div></div>
  <div class="kpi"><div class="k">P/NAV</div><div class="v">{fmt(pnav_real or pnav)}</div><div class="s">{"年报NAV" if pnav_real else "评估值代理"}</div></div>
  <div class="kpi"><div class="k">上市以来</div><div class="v">{(f1v/f0-1)*100:+.1f}<span style="font-size:12px">%</span></div><div class="s">现价 {fmt(f1v,3)}</div></div>
</div>
<h2><i>01</i>项目是什么</h2>
<div class="card"><table><thead><tr><th>资产</th><th>业态</th><th class="r">建面(㎡)</th><th class="r">可租(㎡)</th>
<th class="r">估值(亿)</th><th class="r">CapRate</th><th class="r">出租率</th><th class="r">租金</th><th>第一大租户</th></tr></thead>
<tbody>{a_rows or '<tr><td colspan="9">暂无结构化资产</td></tr>'}</tbody></table></div>
<h2><i>02</i>数据说了什么</h2>
<div class="card">{j_html or '<div class="foot">该基金可用指标不足，暂不生成判断。</div>'}</div>
{hist_block}
<h2><i>03</i>监测指标</h2>
<div class="card"><table><thead><tr><th>维度</th><th>指标</th><th class="r">值</th><th>参考</th></tr></thead><tbody>{ind_rows}</tbody></table></div>
<h2><i>04</i>数据资产</h2>
<div class="card">
<div style="font-size:12.5px;margin-bottom:8px">公告 <b>{len(DOCS)}</b> 条｜本地 PDF <b>{len(pdfs)}</b> 份｜全文 <b>{FT[1]/1e4:.1f}</b> 万字（{FT[0]} 份）｜行情 <b>{QT[0]}</b> 个交易日</div>
<div style="margin-bottom:6px">事件：{ev_html or "—"}</div>
<div style="margin-bottom:6px">份额：{sh_html or "—"}</div>
<table><thead><tr><th>类型</th><th>标题</th><th>日期</th></tr></thead><tbody>{file_rows or '<tr><td colspan="3">—</td></tr>'}</tbody></table>
<div class="foot"><span class="tag">规则</span>本卡由数据库自动生成；缺数据的指标显示“—”，不做估算。</div>
</div>
{trace_block}
<div class="foot" style="margin-top:18px"><span class="tag">边界</span>数据能力展示，不构成投资建议；行情与公告来自东财聚合源。</div>
</div></body></html>"""
    return html, f


if __name__ == "__main__":
    codes = [r[0] for r in con.execute("SELECT fund_code FROM reit_fund WHERE status='listed' ORDER BY fund_code")]
    n = 0
    for c in codes:
        try:
            html, f = build(c, do_locate=True)
            open(os.path.join(OUTDIR, f"{c}.html"), "w", encoding="utf-8").write(html)
            n += 1
        except Exception as e:
            print("fail", c, str(e)[:60])
print("generated", n, "cards ->", OUTDIR)
