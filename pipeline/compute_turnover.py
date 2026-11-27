#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""compute_turnover.py — 用份额 × 收盘价 计算日换手率，回写 reit_quote.turnover"""
import os, sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
con = sqlite3.connect(DB)
units = dict(con.execute("SELECT fund_code, units_mn FROM reit_share WHERE event_type='期末份额'").fetchall())
rows = con.execute("SELECT fund_code, trade_date, close, amount FROM reit_quote WHERE amount>0 AND close>0").fetchall()
upd = []
for code, d, close, amt in rows:
    u = units.get(code)
    if not u:
        continue
    mv = u * 1e6 * close
    if mv <= 0:
        continue
    upd.append((round(amt / mv * 100, 4), code, d))
con.executemany("UPDATE reit_quote SET turnover=? WHERE fund_code=? AND trade_date=?", upd)
con.commit()
n = con.execute("SELECT COUNT(*) FROM reit_quote WHERE turnover IS NOT NULL").fetchone()[0]
print(f"turnover rows={n} funds={len(units)}")
