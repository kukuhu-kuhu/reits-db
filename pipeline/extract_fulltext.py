#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_fulltext.py — 把本地 PDF 全文入库 + FTS5 索引"""
import os, re, sqlite3
from datetime import date
import fitz

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
con = sqlite3.connect(DB)
con.execute("PRAGMA journal_mode=WAL")

rows = con.execute("""SELECT doc_id, fund_code, doc_type, local_path FROM reit_doc
                      WHERE local_path NOT LIKE 'http%' AND local_path IS NOT NULL""").fetchall()
print("local pdfs:", len(rows))
done = {r[0] for r in con.execute("SELECT doc_id FROM reit_fulltext")}
todo = [(d, c, t, p) for d, c, t, p in rows if d not in done]
print("todo:", len(todo))

ok = empty = 0
today = date.today().isoformat()
for i, (did, code, dtype, path) in enumerate(todo, 1):
    fp = os.path.join(BASE, path)
    if not os.path.exists(fp):
        continue
    try:
        doc = fitz.open(fp)
    except Exception:
        continue
    parts = []
    for pg in doc:
        parts.append(pg.get_text())
    text = "\n".join(parts)
    text = re.sub(r"[ \t]+", " ", text)
    if len(text.strip()) < 100:
        empty += 1
        continue
    con.execute("INSERT OR REPLACE INTO reit_fulltext"
                "(doc_id,fund_code,doc_type,pages,chars,text,extracted_at) VALUES(?,?,?,?,?,?,?)",
                (did, code, dtype, doc.page_count, len(text), text, today))
    con.execute("INSERT INTO reit_fts(text,doc_id,fund_code,doc_type) VALUES(?,?,?,?)",
                (text, did, code, dtype))
    ok += 1
    if i % 30 == 0:
        con.commit()
        print(f"  ... {i}/{len(todo)} ok={ok}")
con.commit()
print(f"fulltext ok={ok} empty(扫描件)={empty} total={con.execute('SELECT COUNT(*) FROM reit_fulltext').fetchone()[0]}")
