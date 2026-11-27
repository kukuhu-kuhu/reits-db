#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_nav.py — 从年报抽「期末不动产基金份额净值」"""
import os, re, sqlite3, urllib.request
import fitz

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
PDF = os.path.join(BASE, "数据", "pdf")
PAT = re.compile(r"期末(?:不动产)?基金份额净值[^0-9]{0,12}([\d,]+\.\d+)")

con = sqlite3.connect(DB)
codes = [r[0] for r in con.execute("SELECT fund_code FROM reit_fund WHERE status='listed' ORDER BY fund_code")]
have = {r[0] for r in con.execute("SELECT DISTINCT fund_code FROM reit_valuation WHERE source='annual_report_nav'")}
todo = [c for c in codes if c not in have]
print(f"todo={len(todo)} have={len(have)}", flush=True)

ok = 0
fails = []
for c in todo:
    row = con.execute("""SELECT doc_id, COALESCE(pdf_url, local_path), published_at FROM reit_doc
        WHERE fund_code=? AND doc_type='年报' ORDER BY published_at DESC LIMIT 1""", (c,)).fetchone()
    if not row:
        fails.append((c, "no_annual_doc")); continue
    did, url, pub = row
    fn = os.path.join(PDF, f"{c}_ar_{did}.pdf")
    if not os.path.exists(fn):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                                       "Referer": "https://fund.eastmoney.com/"})
            open(fn, "wb").write(urllib.request.urlopen(req, timeout=120).read())
        except Exception as e:
            fails.append((c, "dl:" + str(e)[:30])); continue
    try:
        doc = fitz.open(fn)
    except Exception as e:
        fails.append((c, "open:" + str(e)[:30])); continue
    nav = None
    for i in range(min(25, doc.page_count)):
        m = PAT.search(re.sub(r"\s+", "", doc[i].get_text()))
        if m:
            nav = float(m.group(1).replace(",", "")); break
    if not nav:
        fails.append((c, f"no_match(pages={doc.page_count})")); continue
    year = (pub or "")[:4]
    td = f"{int(year)-1}-12-31" if year.isdigit() else "2025-12-31"
    con.execute("""INSERT OR REPLACE INTO reit_valuation
        (fund_code,trade_date,nav,p_nav,p_ffo,irr,dist_yield_ttm,source,_loaded_at)
        VALUES(?,?,?,?,NULL,NULL,NULL,'annual_report_nav',date('now'))""", (c, td, nav))
    ok += 1
    if ok % 5 == 0:
        con.commit()
        print(f"  ... {ok} done", flush=True)
con.commit()
print(f"nav ok={ok} fail={len(fails)}")
for x in fails[:10]:
    print("  ", x)
