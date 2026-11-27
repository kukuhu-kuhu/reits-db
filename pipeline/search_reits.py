#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""search_reits.py — 全文检索（FTS5），从原文核对数据"""
import argparse, os, re, sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")

ap = argparse.ArgumentParser()
ap.add_argument("q", help="关键词")
ap.add_argument("--fund", default="", help="限定基金代码")
ap.add_argument("--type", default="", help="限定文档类型")
ap.add_argument("--limit", type=int, default=8)
a = ap.parse_args()

con = sqlite3.connect(DB)
q = '"' + a.q.replace('"', "") + '"'
where = "reit_fts MATCH ?"
args = [q]
if a.fund:
    where += " AND fund_code=?"
    args.append(a.fund)
if a.type:
    where += " AND doc_type=?"
    args.append(a.type)
sql = f"""SELECT doc_id, fund_code, doc_type,
                 snippet(reit_fts, 0, '【', '】', '…', 28) AS snip
          FROM reit_fts WHERE {where} LIMIT {a.limit}"""
rows = con.execute(sql, args).fetchall()
print(f"命中 {len(rows)} 条（关键词：{a.q}）")
for did, code, dt, snip in rows:
    print(f"\n[{code}] {dt}  doc={did[:8]}")
    print("  ", re.sub(r"\s+", " ", snip)[:200])
