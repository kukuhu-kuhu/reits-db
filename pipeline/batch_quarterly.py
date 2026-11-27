#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""batch_quarterly.py — 批量跑季报抽取（94 只 × 最近 4 季，跳过已有）"""
import os, sqlite3, subprocess, sys, time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
con = sqlite3.connect(DB)
codes = [r[0] for r in con.execute(
    "SELECT fund_code FROM reit_fund WHERE status='listed' ORDER BY fund_code")]
con.close()
print(f"funds={len(codes)}", flush=True)
ok = 0
for i, c in enumerate(codes, 1):
    r = subprocess.run([sys.executable, os.path.join(BASE, "pipeline", "extract_quarterly.py"),
                        "--code", c, "--periods", "4"], capture_output=True, text=True)
    got = r.stdout.count("bad=")
    ok += got
    print(f"[{i}/{len(codes)}] {c} periods={got}", flush=True)
    time.sleep(0.3)
print(f"done funds={len(codes)} periods_extracted={ok}")
