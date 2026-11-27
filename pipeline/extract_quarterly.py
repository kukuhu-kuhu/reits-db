#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_quarterly.py — 从季报抽取财务与运营指标（S3）

用法：
    python3 REITs/pipeline/extract_quarterly.py --code 508600
    python3 REITs/pipeline/extract_quarterly.py --code 508001 --periods 4
流程：选季报 → 下载 → 定位财务/运营页 → LLM 结构化 → 回验 → 入 reit_fin/reit_ops
"""
import argparse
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

PROMPT = """你是 REITs 研究员。从下面的公募 REITs 季报片段中抽取财务与运营指标。

要求：
1. 只输出 JSON，不要解释。
2. 金额一律输出「元」，保留原文全部小数（不要四舍五入、不要换算成亿元）；百分比写数值（5.27 表示 5.27%）。
3. 只取「本期/报告期」列，不要取「本年累计」或「上年同期」。
4. 找不到的写 null，禁止推测。
5. 租金保留原值与单位，不要自行换算。

schema:
{"period":"2026Q3","revenue_yuan":null,"net_profit_yuan":null,"ocf_yuan":null,
"ebitda_yuan":null,"distributable_yuan":null,"dist_per_unit":null,"dist_yield_ann":null,
"ops":{"occupancy":null,"rent_raw":null,"rent_unit":"","collect_rate":null,
"wale_days":null,"gfa_rentable":null}}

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
    body = json.dumps({"model": "deepseek-chat", "temperature": 0,
                       "response_format": {"type": "json_object"},
                       "messages": [{"role": "user", "content": PROMPT.replace("{text}", text)}]}).encode()
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=body,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=180))
    return r["choices"][0]["message"]["content"], r.get("usage", {})


def period_of(title):
    m = re.search(r"(\d{4})\s*年度?\s*第\s*([1-4])\s*季度", title)
    if m:
        return f"{m.group(1)}Q{m.group(2)}"
    m = re.search(r"(\d{4})\s*年\s*第?\s*([1-4])\s*季度", title)
    return f"{m.group(1)}Q{m.group(2)}" if m else ""


def grab(doc):
    pages = set()
    for i in range(min(30, doc.page_count)):
        t = doc[i].get_text()
        if "本期收入" in t or "年化现金流分派率" in t:
            pages.update([i, i + 1])
        if "期末出租率" in t or "租金单价" in t:
            pages.update([i, i + 1])
    pages = sorted(p for p in pages if 0 <= p < doc.page_count)
    return "\n".join(doc[i].get_text() for i in pages)[:22000]


def _f(v):
    try:
        return float(str(v).replace(",", "").split()[0])
    except (TypeError, ValueError):
        return None


def _yi(v):
    try:
        return round(float(v) / 1e8, 4)
    except (TypeError, ValueError):
        return None


def rent_to_month(raw, unit):
    if raw is None:
        return None
    try:
        raw = float(str(raw).replace(",", "").split()[0])
    except (TypeError, ValueError):
        return None
    u = unit or ""
    if "天" in u:
        return round(raw * 365 / 12, 2)
    if "月" in u:
        return round(raw, 2)
    return None


def verify(text, obj):
    flat = re.sub(r"[\s,，]", "", text)
    bad = []

    def hit(v):
        if v is None:
            return True
        try:
            f = float(str(v).replace(",", "").split()[0])
        except (TypeError, ValueError):
            return True
        s = str(f)
        if s.endswith(".0"):
            s = s[:-2]
        cands = [s, s[:9], s[:8], s[:7]]
        return any(c in flat or c.rstrip("0").rstrip(".") in flat for c in cands)

    for k in ["revenue_yuan", "net_profit_yuan", "ocf_yuan", "ebitda_yuan", "distributable_yuan", "dist_yield_ann"]:
        if not hit(obj.get(k)):
            bad.append((k, obj.get(k)))
    for k in ["occupancy", "rent_raw", "collect_rate", "wale_days"]:
        if not hit(obj.get("ops", {}).get(k)):
            bad.append((f"ops.{k}", obj.get("ops", {}).get(k)))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", required=True)
    ap.add_argument("--periods", type=int, default=1, help="取最近 N 期")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    con = sqlite3.connect(DB)
    rows = con.execute("""SELECT doc_id,local_path,title,published_at FROM reit_doc
        WHERE fund_code=? AND doc_type='季报' ORDER BY published_at DESC LIMIT ?""",
                       (a.code, a.periods)).fetchall()
    if not rows:
        print("no quarterly report"); return
    key = load_key()
    today = date.today().isoformat()
    existing = {r[0] for r in con.execute("SELECT period FROM reit_fin WHERE fund_code=?", (a.code,))}

    for did, url, title, pub in rows:
        period = period_of(title)
        fn = os.path.join(PDF_DIR, f"{a.code}_{did}.pdf")
        if not os.path.exists(fn):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                                           "Referer": "https://fund.eastmoney.com/"})
                open(fn, "wb").write(urllib.request.urlopen(req, timeout=120).read())
            except Exception as e:
                print("dl fail", did, e); continue
        if period in existing and not a.dry_run:
            continue
        doc = fitz.open(fn)
        if doc.page_count < 10:
            print(f"  skip {period} pages={doc.page_count}（更正/摘要类）")
            continue
        text = grab(doc)
        content, usage = llm(text, key)
        obj = json.loads(content)
        obj["period"] = obj.get("period") or period
        bad = verify(text, obj)
        ops = obj.get("ops") or {}
        rent = rent_to_month(ops.get("rent_raw"), ops.get("rent_unit"))
        wd = _f(ops.get("wale_days"))
        wale = round(wd / 365, 2) if wd else None
        print(f"{a.code} {period} pmax={doc.page_count} tokens={usage.get('total_tokens')} bad={bad}")
        print("   ", json.dumps(obj, ensure_ascii=False)[:300])
        if a.dry_run:
            continue
        con.execute("""INSERT OR REPLACE INTO reit_fin
            (fund_code,period,revenue,ebitda,noi,distributable,dist_per_unit,dist_yield_ann,
             annualized,basis,unit,source_doc,_loaded_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (a.code, obj["period"], _yi(obj.get("revenue_yuan")), _yi(obj.get("ebitda_yuan")), None,
                     _yi(obj.get("distributable_yuan")), _f(obj.get("dist_per_unit")), _f(obj.get("dist_yield_ann")),
                     1, "市值", "亿元", did, today))
        con.execute("""INSERT OR REPLACE INTO reit_ops
            (fund_code,period,asset_id,occupancy,collect_rate,rent_psm,wale_years,
             tenant_top5,sales_yoy,footfall,membership,source_doc,_loaded_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (a.code, obj["period"], "FUND", ops.get("occupancy"), ops.get("collect_rate"),
                     rent, wale, None, None, None, None, did, today))
    con.commit()
    con.close()


if __name__ == "__main__":
    main()
