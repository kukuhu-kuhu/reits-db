#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""compute_premium.py — 用年报 NAV 算 P/NAV 与溢价率，回写 reit_quote.premium_nav"""
import os, sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
con = sqlite3.connect(DB)

nav = dict(con.execute("SELECT fund_code, nav FROM reit_valuation WHERE source='annual_report_nav'").fetchall())
rows = con.execute("""SELECT q.fund_code, q.trade_date, q.close FROM reit_quote q
    JOIN (SELECT fund_code, MAX(trade_date) d FROM reit_quote GROUP BY fund_code) m
    ON m.fund_code=q.fund_code AND m.d=q.trade_date WHERE q.close>0""").fetchall()
upd, pnav = [], []
for code, d, close in rows:
    n = nav.get(code)
    if not n or n <= 0:
        continue
    r = close / n
    upd.append((round((r - 1) * 100, 2), code, d))
    pnav.append((code, n, round(r, 4), round((r - 1) * 100, 2)))
con.executemany("UPDATE reit_quote SET premium_nav=? WHERE fund_code=? AND trade_date=?", upd)
con.executemany("""INSERT OR REPLACE INTO reit_valuation
    (fund_code,trade_date,nav,p_nav,p_ffo,irr,dist_yield_ttm,source,_loaded_at)
    VALUES(?, '2025-12-31', ?, ?, NULL, NULL, NULL, 'annual_report_nav', date('now'))""",
    [(c, n, r) for c, n, r, _ in pnav])
con.commit()
print(f"premium rows={len(upd)} funds={len(pnav)}")
for c, n, r, p in sorted(pnav, key=lambda x: -x[3])[:6]:
    print(f"  {c} nav={n} P/NAV={r} 溢价{p}%")
for c, n, r, p in sorted(pnav, key=lambda x: x[3])[:3]:
    print(f"  {c} nav={n} P/NAV={r} 折价{p}%")
