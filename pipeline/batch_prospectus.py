#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""batch_prospectus.py — 批量抽招募书（跳过已抽过 forecast 的基金）"""
import os, sqlite3, subprocess, sys, time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
con = sqlite3.connect(DB)
done = {r[0] for r in con.execute("SELECT DISTINCT fund_code FROM reit_forecast")}
codes = [r[0] for r in con.execute(
    "SELECT fund_code FROM reit_fund WHERE status='listed' ORDER BY fund_code")
    if r[0] not in done]
con.close()
print(f"todo={len(codes)} skip={len(done)}", flush=True)
ok = fail = 0
for i, c in enumerate(codes, 1):
    r = subprocess.run([sys.executable, os.path.join(BASE, "pipeline", "extract_prospectus.py"),
                        "--code", c], capture_output=True, text=True)
    good = "saved assets:" in r.stdout
    ok += 1 if good else 0
    fail += 0 if good else 1
    tail = [l for l in r.stdout.splitlines() if "saved" in l or "no full" in l]
    print(f"[{i}/{len(codes)}] {c} {'OK' if good else 'FAIL'} {tail[-1] if tail else ''}", flush=True)
    time.sleep(0.5)
print(f"done ok={ok} fail={fail}")
