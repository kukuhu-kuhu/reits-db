#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_units.py — 从季报抽「报告期末基金份额总额」，写 reit_share"""
import os, re, sqlite3, glob
import fitz
from datetime import date

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
PDF = os.path.join(BASE, "数据", "pdf")

con = sqlite3.connect(DB)
codes = [r[0] for r in con.execute("SELECT fund_code FROM reit_fund WHERE status='listed' ORDER BY fund_code")]
pat = re.compile(r"报告期末基金份额总额\s*([\d,]+(?:\.\d+)?)\s*份")
ok = fail = 0
today = date.today().isoformat()
for c in codes:
    row = con.execute("""SELECT doc_id,period FROM (SELECT d.doc_id, NULL period FROM reit_doc d
        WHERE d.fund_code=? AND d.doc_type='季报' ORDER BY d.published_at DESC) LIMIT 1""", (c,)).fetchone()
    if not row:
        continue
    did = row[0]
    fn = os.path.join(PDF, f"{c}_{did}.pdf")
    if not os.path.exists(fn):
        continue
    try:
        doc = fitz.open(fn)
    except Exception:
        continue
    units = None
    for i in range(min(4, doc.page_count)):
        m = pat.search(doc[i].get_text())
        if m:
            units = float(m.group(1).replace(",", ""))
            break
    if not units:
        fail += 1
        continue
    con.execute("""INSERT OR REPLACE INTO reit_share
        (fund_code,event_date,event_type,units_mn,ratio,unlock_date,holder,note,source_url,_loaded_at)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (c, today, "期末份额", round(units / 1e6, 2), None, None, "全部", f"来自季报 {did}", None, today))
    ok += 1
con.commit()
print(f"units ok={ok} fail={fail}")
