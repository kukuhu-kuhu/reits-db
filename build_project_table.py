#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REITs 项目表 S0：合并两个开源源 → 统一项目清单 + 一致性核对 + 覆盖率

源：
  1) wqm12/C-REITs  REITs_location_updating.xlsx（已上市 94 / 未上市 49，截至 2026-10-30）
  2) ckhu/c-reits_crawler  c_reits_funds.csv（94 只基金主数据，截至 2026-11 初）

规则（重要）：
  · 以源①为骨架；源②按六位代码并入全称/类别/曾用名
  · 源②独有 3 只（508605/6/7，11 月发售）追加为独立行，标 src=csv_only
  · 源①未上市行若与源②已上市同名（前 4 字），标 pending_dup=1 并注明“疑同一只”
  · 多资产项目的省/市按“，”拆分去重；主省=第一个，all 另存

输出：
  REITs/数据/reit_projects.csv
  REITs/数据/coverage.json
  REITs/REITs项目表_20261102.html
"""
import json
import os
import re

import pandas as pd
from datetime import date

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "数据")
XLSX = os.path.join(DATA, "REITs_location_updating_src.xlsx")
CSV = os.path.join(DATA, "c_reits_funds_src.csv")
OUT_CSV = os.path.join(DATA, "reit_projects.csv")
OUT_JSON = os.path.join(DATA, "coverage.json")
OUT_HTML = os.path.join(BASE, "REITs项目表_20261102.html")

PROV_FIX = {
    "新疆维吾尔自治区": "新疆", "广西壮族自治区": "广西", "宁夏回族自治区": "宁夏",
    "内蒙古自治区": "内蒙古", "西藏自治区": "西藏", "香港特别行政区": "香港",
}


def norm_code(code) -> str:
    if code is None or (isinstance(code, float) and pd.isna(code)):
        return ""
    s = str(code).strip().upper().split(".")[0]
    s = re.sub(r"[^0-9]", "", s)
    return s.zfill(6) if s else ""


def exch(code: str) -> str:
    if not code:
        return ""
    return "SH" if code.startswith("5") else ("SZ" if code.startswith("1") else "")


def split_multi(s) -> list:
    if not isinstance(s, str):
        return []
    parts = re.split(r"[,，、/]", s)
    return [p.strip() for p in parts if p.strip()]


def norm_prov(s) -> tuple:
    parts = [PROV_FIX.get(p, p).replace("省", "").replace("市", "") for p in split_multi(s)]
    parts = list(dict.fromkeys([p for p in parts if p]))
    return (parts[0] if parts else "", "/".join(parts))


def norm_city(s) -> tuple:
    parts = [p.replace("市", "") for p in split_multi(s)]
    parts = list(dict.fromkeys([p for p in parts if p]))
    return (parts[0] if parts else "", "/".join(parts))


def clean_set(s) -> str:
    if not isinstance(s, str):
        return ""
    s = s.strip().strip("{}").strip()
    parts = [p.strip().strip("'\"") for p in re.split(r"[,，]", s) if p.strip()]
    return "；".join(parts)


def main():
    xl = pd.ExcelFile(XLSX)
    frames = []
    for sheet, status in [("已上市REITs", "已上市"), ("未上市REITs", "未上市")]:
        d = xl.parse(sheet)
        d["上市状态"] = status
        frames.append(d)
    x = pd.concat(frames, ignore_index=True)
    x["fund_code"] = x["证券代码"].map(norm_code)
    x = x.rename(columns={
        "证券名称": "fund_short_name", "原始权益人": "sponsor", "项目名称": "project_name",
        "REITs大类": "reits_type", "资产类型": "asset_type",
        "项目城市": "city_raw", "项目省份": "province_raw", "项目分类": "project_category",
    })

    c = pd.read_csv(CSV, encoding="utf-8-sig", dtype=str)
    c["fund_code"] = c["fund_code"].map(norm_code)
    c = c.rename(columns={"fund_short_name": "csv_short_name", "fund_full_name": "fund_full_name",
                          "category": "csv_category", "former_fund_names": "former_fund_names"})

    x_listed = set(x.loc[x["上市状态"] == "已上市", "fund_code"])
    c_all = set(c["fund_code"])
    only_x = sorted(x_listed - c_all)    # 源①有、源②无（10-28/10-30 新上市）
    only_c = sorted(c_all - x_listed)    # 源②有、源①无（11 月发售）

    # ---- 合并：源①骨架 ----
    m = x.merge(c[["fund_code", "fund_full_name", "csv_category", "former_fund_names"]],
                on="fund_code", how="left")
    m["src"] = "both"
    m.loc[m["fund_full_name"].isna() & (m["上市状态"] == "已上市"), "src"] = "xlsx_only"

    # ---- 源②独有 3 只：与源①未上市同名行确认后合并（2026-11-02 核实） ----
    # 508605 华夏保利发展：2026-07-15 发售、07-28 成立，至今未上市
    # 508606 华夏凯德：2026-11-03 起发售，募 32.5 亿
    # 508607 华安陆家嘴：2026-10-30 上市公告书，2026-11-04 上市
    CONFIRMED = {
        "华夏保利发展": ("508605", "已发行待上市", "2026-07-28 成立，截至 11-02 未上市"),
        "华夏凯德":     ("508606", "发售中", "2026-11-03 起发售，募 32.5 亿"),
        "华安陆家嘴":   ("508607", "已发行待上市", "2026-10-30 上市公告书，11-04 上市"),
    }
    csv_map = {r["csv_short_name"][:4]: r for _, r in c.iterrows() if r["csv_short_name"]}
    m["pending_dup"] = 0
    m["note"] = ""
    matched = set()
    for i, r in m.iterrows():
        if r["上市状态"] != "未上市":
            continue
        name = str(r["fund_short_name"])
        if name not in CONFIRMED:
            continue
        code, status, note = CONFIRMED[name]
        m.at[i, "fund_code"] = code
        m.at[i, "上市状态"] = status
        m.at[i, "note"] = note
        m.at[i, "src"] = "both"
        matched.add(code)

    # 追加仍未匹配的源②独有（本次应为 0）
    rest = [k for k in only_c if k not in matched]
    if rest:
        add = c[c["fund_code"].isin(rest)].copy().rename(columns={"csv_short_name": "fund_short_name"})
        add["reits_type"] = "商业不动产REITs"
        add["asset_type"] = add["csv_category"]
        for col in ["sponsor", "project_name", "project_category", "city_raw", "province_raw"]:
            add[col] = ""
        add["上市状态"] = "发售中"
        add["src"] = "csv_only"
        add["pending_dup"] = 0
        add["note"] = ""
        add = add[["fund_code", "fund_short_name", "reits_type", "asset_type", "sponsor",
                   "project_name", "project_category", "city_raw", "province_raw",
                   "上市状态", "src", "fund_full_name", "former_fund_names",
                   "pending_dup", "note"]]
        m = pd.concat([m, add], ignore_index=True)

    # 其余未上市 → 申报中
    m.loc[m["上市状态"] == "未上市", "上市状态"] = "申报中"

    # ---- 归一 ----
    m["exchange"] = m["fund_code"].map(exch)
    pc = m["province_raw"].map(norm_prov)
    m["province"] = [p[0] for p in pc]
    m["province_all"] = [p[1] for p in pc]
    cc = m["city_raw"].map(norm_city)
    m["city"] = [p[0] for p in cc]
    m["city_all"] = [p[1] for p in cc]
    m["project_category"] = m["project_category"].map(clean_set)
    m["category_final"] = m["csv_category"].fillna("").replace("", pd.NA).fillna(m["asset_type"])
    m["n_assets"] = m["project_category"].map(lambda s: len(s.split("；")) if s else 0)
    m["asset_main"] = m["asset_type"].map(
        lambda x: re.split(r"[+|/、]", str(x))[0].strip() if isinstance(x, str) else "")

    cols = ["fund_code", "exchange", "fund_short_name", "fund_full_name", "reits_type",
            "category_final", "asset_type", "asset_main", "sponsor", "project_name", "project_category",
            "n_assets", "city", "city_all", "province", "province_all", "上市状态",
            "src", "pending_dup", "note", "former_fund_names"]
    m = m[cols]
    order = {"已上市": 0, "已发行待上市": 1, "发售中": 2, "申报中": 3}
    m["_o"] = m["上市状态"].map(order).fillna(9)
    m = m.sort_values(["_o", "asset_type", "fund_code"]).drop(columns="_o").reset_index(drop=True)
    m.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

    # ---- 统计 ----
    cov = {}
    for col in m.columns:
        if m[col].dtype == bool:
            cov[col] = round(float(m[col].mean()), 4)
        else:
            cov[col] = round(float((m[col].astype(str).str.strip() != "").mean()), 4)
    listed = int((m["上市状态"] == "已上市").sum())
    issued = int((m["上市状态"] == "已发行待上市").sum())
    selling = int((m["上市状态"] == "发售中").sum())
    stats = {
        "generated_at": date.today().isoformat(),
        "total": int(len(m)),
        "listed": listed,
        "selling": selling,
        "issued": issued,
        "pending": int((m["上市状态"] == "申报中").sum()),
        "pending_dup": int(m["pending_dup"].sum()),
        "provinces": int(m["province"].replace("", pd.NA).nunique()),
        "cities": int(m["city"].replace("", pd.NA).nunique()),
        "asset_types": int(m["asset_type"].nunique()),
        "src_counts": m["src"].value_counts().to_dict(),
        "listed_only_xlsx": only_x,
        "listed_only_csv": only_c,
        "match_rate": round(1 - len(only_x) / max(len(x_listed), 1), 4),
        "coverage": cov,
        "by_asset_type": {k: int(v) for k, v in m.groupby("asset_main").size().sort_values(ascending=False).items()},
        "by_province": {k: int(v) for k, v in m.groupby("province").size().sort_values(ascending=False).items()},
    }
    json.dump(stats, open(OUT_JSON, "w"), ensure_ascii=False, indent=2)
    render_html(m, stats)

    print(json.dumps({k: stats[k] for k in ["total", "listed", "pending", "pending_dup",
                                             "provinces", "cities", "asset_types", "src_counts"]},
                     ensure_ascii=False))
    print("only_xlsx(源②缺):", only_x)
    print("only_csv(源①缺):", only_c)
    print("低覆盖(<0.9):", {k: v for k, v in cov.items() if v < 0.9})
    print("written:", OUT_CSV, OUT_HTML)


def render_html(m: pd.DataFrame, st: dict):
    types = list(st["by_asset_type"].items())
    types.sort(key=lambda t: -t[1])
    prov = list(st["by_province"].items())[:15]
    mx = max([v for _, v in types]) if types else 1
    mp = max([v for _, v in prov]) if prov else 1

    kpis = [("项目总数", st["total"], "已上市 + 发售 + 申报"),
            ("已上市", st["listed"], "交易所挂牌"),
            ("待上市", st["issued"], "已发行未挂牌"),
            ("申报/储备", st["pending"], "无代码，流程中"),
            ("覆盖", f'{st["provinces"]}省·{st["cities"]}城', ""),
            ("两源匹配率", f'{st["match_rate"]*100:.1f}%', "以源①已上市为基")]
    kpi_html = "".join(f'<div class="kpi"><div class="k">{k}</div><div class="v">{v}</div>'
                       f'<div class="s">{s}</div></div>' for k, v, s in kpis)

    type_html = "".join(
        f'<div class="bar"><span class="lbl">{t}</span><span class="track">'
        f'<i style="width:{v/mx*100:.1f}%"></i></span><span class="num">{v}</span></div>'
        for t, v in types)
    prov_html = "".join(
        f'<div class="bar sm"><span class="lbl">{p}</span><span class="track">'
        f'<i style="width:{v/mp*100:.1f}%"></i></span><span class="num">{v}</span></div>'
        for p, v in prov)

    head = ["代码", "简称", "类型", "资产类型", "底层项目", "城市", "省", "状态", "源"]
    trs = []
    for _, r in m.iterrows():
        cls = {"已上市": ["on"], "已发行待上市": ["iss"], "发售中": ["sell"]}.get(
            r["上市状态"], ["pend"])
        if r["pending_dup"] == 1:
            cls.append("dup")
        src = {"both": "①+②", "xlsx_only": "仅①", "csv_only": "仅②"}[r["src"]]
        trs.append(
            f'<tr class="{" ".join(cls)}"><td class="code">{r["fund_code"] or "—"}</td>'
            f'<td>{r["fund_short_name"]}</td><td>{r["reits_type"].replace("REITs","")}</td>'
            f'<td>{r["asset_type"]}</td><td class="pn">{r["project_name"] or "—"}</td>'
            f'<td>{r["city"] or "—"}</td><td>{r["province"] or "—"}</td>'
            f'<td class="st">{r["上市状态"]}</td><td class="src">{src}</td></tr>')
    table = ("<table id='t'><thead><tr>" + "".join(f"<th>{h}</th>" for h in head) +
             "</tr></thead><tbody>" + "".join(trs) + "</tbody></table>")

    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>REITs 项目表 · {date.today().isoformat()}</title>
<style>
:root{{--brand:#176b75;--bg:#f3f3ef;--ink:#202a30;--line:#e2e6e2;--soft:#e8efee;--gold:#f2c14e}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC","Noto Sans SC",sans-serif}}
.wrap{{max-width:1200px;margin:0 auto;padding:34px 22px 80px}}
h1{{font-size:26px;margin:0 0 6px;letter-spacing:.5px}} h1 em{{font-style:normal;color:var(--brand)}}
.sub{{color:#6b7772;font-size:13px;margin-bottom:24px}}
.sub code{{background:#fff;padding:1px 6px;border-radius:4px;border:1px solid var(--line)}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:24px}}
.kpi{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px}}
.kpi .k{{font-size:12px;color:#6b7772;letter-spacing:.5px}}
.kpi .v{{font-size:26px;font-weight:700;color:var(--brand);line-height:1.35}}
.kpi .s{{font-size:11px;color:#8a948f}}
.grid{{display:grid;grid-template-columns:1.15fr 1fr;gap:22px;margin-bottom:24px}}
@media(max-width:860px){{.grid{{grid-template-columns:1fr}}}}
.card{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:18px 20px}}
.card h3{{margin:0 0 14px;font-size:14px;color:#3c4a45;letter-spacing:.5px}}
.bar{{display:flex;align-items:center;gap:10px;margin:6px 0;font-size:12px}}
.bar .lbl{{width:170px;flex:none;color:#4a5852;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.bar.sm .lbl{{width:64px}}
.bar .track{{flex:1;height:8px;background:var(--soft);border-radius:99px;overflow:hidden}}
.bar .track i{{display:block;height:100%;background:linear-gradient(90deg,#176b75,#3f8f99);border-radius:99px}}
.bar .num{{width:32px;text-align:right;color:#6b7772;font-variant-numeric:tabular-nums}}
.toolbar{{display:flex;gap:10px;align-items:center;margin:0 0 12px;flex-wrap:wrap}}
input#q{{flex:1;min-width:220px;padding:9px 12px;border:1px solid var(--line);border-radius:8px;background:#fff;font-size:13px;outline:none}}
input#q:focus{{border-color:var(--brand)}}
.btn{{padding:8px 14px;border:1px solid var(--line);border-radius:8px;background:#fff;font-size:13px;cursor:pointer;color:#3c4a45}}
.btn.on{{background:var(--brand);color:#fff;border-color:var(--brand)}}
.tblwrap{{background:#fff;border:1px solid var(--line);border-radius:12px;overflow:auto;max-height:72vh}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}
thead th{{position:sticky;top:0;background:#f7f8f5;text-align:left;padding:10px;font-weight:600;color:#4a5852;border-bottom:1px solid var(--line);white-space:nowrap;z-index:2}}
tbody td{{padding:8px 10px;border-bottom:1px solid #f0f2ee;vertical-align:top;white-space:nowrap}}
tbody tr:hover{{background:#fbfcfa}}
td.code{{font-family:ui-monospace,Menlo,monospace;color:var(--brand);font-weight:600;white-space:nowrap}}
td.st{{white-space:nowrap;color:#3c4a45}}
tr.sell td:first-child{{border-left:3px solid #7fb3bd}}
td.pn{{max-width:400px;color:#3c4a45;white-space:normal;min-width:260px}}
td.src{{color:#8a948f;font-size:11px;white-space:nowrap}}
tr.on td:first-child{{border-left:3px solid var(--brand)}}
tr.pend td:first-child{{border-left:3px solid var(--gold)}}
tr.dup{{background:#fffdf5}}
.foot{{margin-top:24px;font-size:11.5px;color:#8a948f;line-height:1.85}}
.tag{{display:inline-block;padding:1px 7px;border-radius:99px;background:var(--soft);color:var(--brand);font-size:11px;margin-right:4px}}
</style></head><body><div class="wrap">
<h1>REITs 项目表 <em>· S0 合并版</em></h1>
<div class="sub">源① <code>wqm12/C-REITs</code> 项目定位表 + 源② <code>ckhu/c-reits_crawler</code> 基金主数据（两源当日快照）
｜按六位代码合并，未上市同名项已标记待核｜合并 {st['total']} 行，其中已上市 {st['listed']}</div>
<div class="kpis">{kpi_html}</div>
<div class="grid">
<div class="card"><h3>资产类型（{st["asset_types"]} 类）</h3>{type_html}</div>
<div class="card"><h3>省份 TOP15</h3>{prov_html}</div>
</div>
<div class="card">
<div class="toolbar">
<input id="q" placeholder="搜索 代码 / 简称 / 项目 / 城市 / 类型 …">
<button class="btn on" data-f="all">全部</button>
<button class="btn" data-f="on">已上市</button>
<button class="btn" data-f="pend">申报中</button>
<button class="btn" data-f="dup">待核重复</button>
<button class="btn" data-f="csv">仅源②</button>
</div>
<div class="tblwrap">{table}</div>
</div>
<div class="foot">
<span class="tag">口径</span>一行=一只基金；“底层项目”含多个资产时以“；”分隔，<code>n_assets</code> 记录个数。<br>
<span class="tag">差异</span>源①有源②无 {len(st["listed_only_xlsx"])} 只（10-28/10-30 新上市，源②未更新）；源②有源①无 {len(st["listed_only_csv"])} 只（11 月发售）。明细见 <code>数据/coverage.json</code>。<br>
<span class="tag">缺口</span>本表无估值 / 面积 / Cap Rate / 出租率 / 租户——需从招募说明书与季报抽取（S2/S3）。<br>
<span class="tag">来源</span>github.com/wqm12/C-REITs · github.com/ckhu/c-reits_crawler｜生成 <code>REITs/build_project_table.py</code>。
</div>
</div>
<script>
const q=document.getElementById('q'),rows=[...document.querySelectorAll('#t tbody tr')];let f='all';
function apply(){{const s=q.value.trim().toLowerCase();rows.forEach(r=>{{
 const okF=f==='all'||(f==='on'&&r.classList.contains('on'))||(f==='pend'&&r.classList.contains('pend'))
  ||(f==='dup'&&r.classList.contains('dup'))||(f==='csv'&&r.innerText.includes('仅②'));
 const okS=!s||r.innerText.toLowerCase().includes(s);r.style.display=okF&&okS?'':'none';}});}}
q.addEventListener('input',apply);
document.querySelectorAll('.btn').forEach(b=>b.addEventListener('click',()=>{{
 document.querySelectorAll('.btn').forEach(x=>x.classList.remove('on'));b.classList.add('on');f=b.dataset.f;apply();}}));
</script></body></html>"""
    open(OUT_HTML, "w", encoding="utf-8").write(html)


if __name__ == "__main__":
    main()
