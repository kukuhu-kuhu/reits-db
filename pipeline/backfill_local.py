#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""backfill_local.py — 把已下载的 PDF 路径回填到 reit_doc.local_path"""
import os, re, sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
PDF = os.path.join(BASE, "数据", "pdf")
con = sqlite3.connect(DB)

idx = {}
for f in os.listdir(PDF):
    if not f.endswith(".pdf"):
        continue
    m = re.match(r"(\d{6})_ar_([0-9a-f]{16})\.pdf", f) or re.match(r"(\d{6})_([0-9a-f]{16})\.pdf", f)
    if m:
        idx[(m.group(1), m.group(2))] = os.path.join("数据", "pdf", f)

rows = con.execute("SELECT doc_id, fund_code FROM reit_doc WHERE local_path LIKE 'https://pdf%'").fetchall()
upd = []
for did, code in rows:
    p = idx.get((code, did))
    if p:
        upd.append((p, did))
con.executemany("UPDATE reit_doc SET local_path=? WHERE doc_id=?", upd)
con.commit()
n = con.execute("SELECT COUNT(*) FROM reit_doc WHERE local_path NOT LIKE 'http%'").fetchone()[0]
print(f"pdf files={len(idx)} matched={len(upd)} doc.local_path filled={n}/{len(rows)}")
