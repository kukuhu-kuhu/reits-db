#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fetch_index.py — 中证 REITs 指数（932006）日线，免费源"""
import json, os, sqlite3, urllib.request
from datetime import date

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
URL = ("https://www.csindex.com.cn/csindex-home/perf/index-perf"
       "?indexCode={code}&startDate={s}&endDate={e}")

con = sqlite3.connect(DB)
for code in ["932006"]:
    s, e = "20210601", date.today().strftime("%Y%m%d")
    req = urllib.request.Request(URL.format(code=code, s=s, e=e),
                                 headers={"User-Agent": "Mozilla/5.0",
                                          "Referer": "https://www.csindex.com.cn/"})
    d = json.load(urllib.request.urlopen(req, timeout=60))
    rows = d.get("data") or []
    con.executemany("INSERT OR REPLACE INTO reit_index(index_code,trade_date,close,pct_chg,source,_loaded_at)"
                    " VALUES(?,?,?,?,?,date('now'))",
                    [(code, r["tradeDate"], r["close"], r.get("changePct"), "csindex") for r in rows
                     if r.get("close") is not None])
    print(code, "rows", len(rows), "first", rows[0]["tradeDate"] if rows else "-",
          "last", rows[-1]["tradeDate"] if rows else "-")
con.commit()
print("total", con.execute("SELECT COUNT(*) FROM reit_index").fetchone()[0])
