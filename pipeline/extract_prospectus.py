#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_prospectus.py — 从招募说明书抽取底层资产明细（S2）

流程：定位章节 → 取关键页文本 → LLM 结构化 → 数字回验 → 入 reit_asset

用法：
    python3 REITs/pipeline/extract_prospectus.py --code 508600            # 单只
    python3 REITs/pipeline/extract_prospectus.py --code 508600 --dry-run  # 只看 JSON
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import urllib.request
from datetime import date

import fitz

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
PDF_DIR = os.path.join(BASE, "数据", "pdf")

PROMPT = """你是房地产 REITs 研究员。从下面的招募说明书片段中抽取底层不动产项目信息。

要求：
1. 只输出 JSON，不要任何解释文字。
2. 每个项目一个对象，严格按 schema。
3. 数字只写原文出现的值，保留原精度；原文没有的写 null，禁止推测。
4. 金额统一换算为「亿元」，面积统一为「平方米」，百分比写数值（如 5.31 表示 5.31%）。
5. 一页里若有多个项目，分别列出。
6. occupancy 取最近一年「年末/期末」出租率；酒店类取「平均入住率 OCC」；有多个口径时取最新年度期末值，并在 lease_note 注明口径与年份。
7. rent_psm 为租金单价（元/平方米/月）；酒店等不适用时写 null。
8. cap_rate 取评估报告给出的 Cap Rate 预测值（如 2026 年）。
9. dist_yield_2026/2027 为招募书披露的「净现金流分派率/现金流分派率」（%），原文常写成"净现金流分派率/IRR 2026 年 X%，2027 年 Y%"，没有就 null，禁止用可供分配÷估值倒算。
10. issue_size_yi 为预计募集规模（亿元），issue_units_yi 为预计募集份额（亿份），取自"基本情况"表。

schema:
{"assets":[{"asset_name":"","asset_type":"","city":"","district":"","address":"",
"gfa_m2":null,"rentable_m2":null,"land_m2":null,"valuation_yi":null,"valuation_date":"",
"cap_rate":null,"discount_rate":null,"occupancy":null,"rent_psm":null,"collect_rate":null,
"anchor_tenant":"","anchor_share":null,"lease_note":""}],
"fund_level":{"distributable_2026_yi":null,"distributable_2027_yi":null,"valuation_total_yi":null,
"dist_yield_2026":null,"dist_yield_2027":null,"issue_size_yi":null,"issue_units_yi":null}}

片段：
---
{text}
---"""


def load_key():
    k = os.environ.get("DEEPSEEK_API_KEY")
    if k:
        return k
    p = os.path.expanduser("~/.dsh/.credentials.yaml")
    if not os.path.exists(p):
        return None
    m = re.search(r"DEEPSEEK_API_KEY:\s*['\"]?([A-Za-z0-9_\-]+)", open(p).read())
    return m.group(1) if m else None


def llm(text, key):
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": PROMPT.replace("{text}", text)}],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=body,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=180))
    return r["choices"][0]["message"]["content"], r.get("usage", {})


def find_pages(doc):
    """定位「不动产项目概况」章节实际页（PDF 索引）。
    先查目录行，失败则正文前 300 页扫关键词（跳过目录区）。"""
    hits = {}
    pats = {"overview": "不动产项目概况", "operation": "不动产项目经营情况",
            "valuation": "资产评估及现金流预测"}
    for k, kw in pats.items():
        # 目录
        for i in range(min(40, doc.page_count)):
            t = doc[i].get_text()
            if kw in t and ".." in t:
                m = re.search(re.escape(kw) + r"[^0-9]*(\d{1,4})", t)
                if m:
                    hits[k] = int(m.group(1)); break
        # 正文兜底
        if k not in hits:
            for i in range(8, min(400, doc.page_count)):
                if kw in doc[i].get_text():
                    hits[k] = i; break
    return hits


def grab(doc, hits):
    """抓三段：项目概况区 + 经营指标表 + 估值表，去重合并"""
    pages = set()
    base = hits.get("overview", 28)
    for i in range(max(0, base - 2), min(doc.page_count, base + 12)):
        pages.add(i)
    # 扫前 90 页，定位经营表与估值表实际页
    for i in range(0, min(90, doc.page_count)):
        t = doc[i].get_text()
        if "出租率" in t and ("年末" in t or "期末" in t or "平均" in t):
            pages.update([i - 1, i, i + 1])
        if any(k in t for k in ["估值规模", "资产评估值", "评估价值", "市场价值", "资产评估结果"]) and "亿" in t:
            pages.update([i, i + 1])
    pages = sorted(p for p in pages if 0 <= p < doc.page_count)
    text = "\n".join(doc[i].get_text() for i in pages)
    return text[:26000], pages[0], pages[-1]


def verify(text, obj):
    """数字回验：容忍 万元↔亿元 换算、千分位与空格。返回无法解释的字段。"""
    flat = re.sub(r"[\s,，]", "", text)

    def shown(v):
        s = str(v)
        if s.endswith(".0"):
            s = s[:-2]
        return s

    def hit(v):
        cands = [shown(v)]
        try:
            f = float(v)
            cands += [shown(round(f * 10000, 2)), shown(round(f / 10000, 6))]
        except Exception:
            pass
        for c in cands:
            c2 = c.rstrip("0").rstrip(".")
            if c in flat or (c2 and c2 in flat):
                return True
        return False

    bad = []
    for a in obj.get("assets", []):
        for k in ["gfa_m2", "rentable_m2", "land_m2", "valuation_yi", "cap_rate",
                  "occupancy", "rent_psm", "discount_rate", "collect_rate"]:
            v = a.get(k)
            if v is None:
                continue
            if not hit(v):
                bad.append((f'{a.get("asset_name")}.{k}', v))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    con = sqlite3.connect(DB)
    rows = con.execute("""SELECT doc_id,local_path FROM reit_doc
        WHERE fund_code=? AND doc_type='招募书'
        AND title NOT LIKE '%提示%' AND title NOT LIKE '%摘要%'
        ORDER BY published_at DESC""", (a.code,)).fetchall()
    if not rows:
        print("no prospectus doc"); return
    path, doc_id = None, None
    for did, url in rows:
        fn = os.path.join(PDF_DIR, f"{a.code}_{did}.pdf")
        if not os.path.exists(fn):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                                           "Referer": "https://fund.eastmoney.com/"})
                open(fn, "wb").write(urllib.request.urlopen(req, timeout=180).read())
            except Exception as e:
                print("  dl fail", did, e); continue
        try:
            d = fitz.open(fn)
        except Exception:
            continue
        if d.page_count >= 50:
            path, doc_id, doc = fn, did, d
            break
        print(f"  skip {did} pages={d.page_count}")
    if not path:
        print("no full prospectus found"); return

    doc = fitz.open(path)
    hits = find_pages(doc)
    text, s, e = grab(doc, hits)
    print(f"pdf={path} pages={doc.page_count} hits={hits} grab={s+1}-{e} chars={len(text)}")

    key = load_key()
    content, usage = llm(text, key)
    print("tokens:", usage)
    obj = json.loads(content)
    bad = verify(text, obj)
    print(json.dumps(obj, ensure_ascii=False, indent=2)[:2500])
    print("verify_bad:", bad)

    if a.dry_run:
        return
    today = date.today().isoformat()
    for x in obj.get("assets", []):
        name = (x.get("asset_name") or "").strip()
        if not name:
            continue
        aid = hashlib.md5(f'{a.code}|{name}'.encode()).hexdigest()[:16]
        con.execute("""INSERT OR REPLACE INTO reit_asset
            (asset_id,fund_code,asset_name,city,province,asset_type,gfa_m2,rentable_m2,land_m2,valuation_yi,
             valuation_date,cap_rate,occupancy,rent_psm,anchor_tenant,lease_expiry,source_doc,
             first_seen,last_seen,needs_review,note)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (aid, a.code, name, x.get("city") or "", "", x.get("asset_type") or "",
             x.get("gfa_m2"), x.get("rentable_m2"), x.get("land_m2"), x.get("valuation_yi"),
             x.get("valuation_date") or "", x.get("cap_rate"), x.get("occupancy"),
             x.get("rent_psm"), x.get("anchor_tenant") or "", x.get("lease_note") or "",
             doc_id, today, today, 1 if bad else 0, json.dumps(x, ensure_ascii=False)[:500]))
    fl = obj.get("fund_level") or {}
    for yr in (2026, 2027):
        dy = fl.get(f"dist_yield_{yr}")
        db = fl.get(f"distributable_{yr}_yi")
        if dy is None and db is None:
            continue
        con.execute("INSERT OR REPLACE INTO reit_forecast"
                    "(fund_code,forecast_year,distributable_yi,dist_yield_pct,valuation_yi,source_doc,_loaded_at)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (a.code, yr, db, dy, fl.get("valuation_total_yi"), doc_id, today))
    if fl.get("issue_size_yi"):
        con.execute("UPDATE reit_fund SET issue_size_yi=? WHERE fund_code=? AND (issue_size_yi IS NULL OR issue_size_yi=0)",
                    (fl.get("issue_size_yi"), a.code))
    con.commit()
    print("saved assets:", len(obj.get("assets", [])), "forecast:", len([1 for y in (2026,2027) if fl.get(f"dist_yield_{y}") is not None or fl.get(f"distributable_{y}_yi") is not None]))
    con.close()


if __name__ == "__main__":
    main()
