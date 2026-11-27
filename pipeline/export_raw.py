#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""export_raw.py — 导出当前库快照到 数据/raw/（可回溯 baseline）"""
import os, sqlite3, json
from datetime import date

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
RAW = os.path.join(BASE, "数据", "raw")
os.makedirs(RAW, exist_ok=True)
tag = date.today().strftime("%Y%m%d")
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

TABLES = ["reit_fund", "reit_doc", "reit_asset", "reit_asset_hist", "reit_fin", "reit_ops",
          "reit_forecast", "reit_share", "reit_valuation", "reit_event", "reit_index"]
meta = {}
for t in TABLES:
    rows = [dict(r) for r in con.execute(f"SELECT * FROM {t}")]
    fn = os.path.join(RAW, f"{t}_{tag}.json")
    json.dump(rows, open(fn, "w"), ensure_ascii=False)
    meta[t] = len(rows)
    print(f"{t:<16} {len(rows):>6} -> {os.path.basename(fn)}")

# 行情单独走 CSV（5 万行 JSON 太大）
import csv
rows = con.execute("SELECT fund_code,trade_date,close,pct_chg,volume,amount,turnover FROM reit_quote").fetchall()
fn = os.path.join(RAW, f"reit_quote_{tag}.csv")
with open(fn, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["fund_code", "trade_date", "close", "pct_chg", "volume", "amount", "turnover"])
    w.writerows(rows)
print(f"{'reit_quote':<16} {len(rows):>6} -> {os.path.basename(fn)}")
meta["reit_quote"] = len(rows)
json.dump({"snapshot_date": tag, "counts": meta}, open(os.path.join(RAW, f"_manifest_{tag}.json"), "w"),
          ensure_ascii=False, indent=2)
