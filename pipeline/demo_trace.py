#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_trace.py — 溯源链演示：取一条资产，回溯到 PDF 原文并验证数字"""
import os, re, sqlite3
import fitz

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
con = sqlite3.connect(DB)

rows = con.execute("""SELECT a.fund_code,a.asset_name,a.valuation_yi,a.source_doc,
                             d.url,d.local_path,d.published_at
                      FROM reit_asset a JOIN reit_doc d ON d.doc_id=a.source_doc
                      WHERE a.valuation_yi IS NOT NULL LIMIT 3""").fetchall()
for code, name, val, did, url, local, pub in rows:
    print(f"\n=== {code} {name} 估值 {val} 亿 ===")
    print(f"  doc_id   {did}")
    print(f"  公告      {pub}")
    print(f"  URL      {url}")
    print(f"  本地     {local if not str(local).startswith('http') else '（未下载）'}")
    if str(local).startswith("http") or not os.path.exists(os.path.join(BASE, local)):
        print("  -> 本地无 PDF，需重新下载"); continue
    doc = fitz.open(os.path.join(BASE, local))
    target = f"{val:,.2f}".replace(",", "")
    hit = None
    for i in range(doc.page_count):
        t = re.sub(r"[\s,，]", "", doc[i].get_text())
        if target in t or str(val) in t:
            hit = (i + 1, t[max(0, t.find(str(val)) - 60):t.find(str(val)) + 60])
            break
    if hit:
        print(f"  -> ✅ 在 PDF 第 {hit[0]} 页命中：…{hit[1]}…")
    else:
        print("  -> ⚠️ 未在 PDF 文本中直接命中（可能跨行/表格拆列）")
