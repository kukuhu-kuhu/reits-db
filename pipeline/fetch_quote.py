#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_quote.py — 拉 REITs 日行情（东财 push2his），同时用首日回填上市日期

用法：
    python3 REITs/pipeline/fetch_quote.py                 # 全部 listed
    python3 REITs/pipeline/fetch_quote.py --code 508000   # 单只
    python3 REITs/pipeline/fetch_quote.py --incremental   # 只补最后 30 天

幂等：主键 (fund_code, trade_date)
"""
import argparse
import json
import os
import sqlite3
import time
import urllib.parse
import urllib.request
from datetime import date

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def secid(code, exch):
    return f"{'1' if exch == 'SH' else '0'}.{code}"


def fetch(code, exch, beg="0"):
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?" + urllib.parse.urlencode({
        "secid": secid(code, exch), "klt": "101", "fqt": "1",
        "beg": beg, "end": "20500101",
        "fields1": "f1,f2,f3,f4,f5,f6", "fields2": "f51,f52,f53,f54,f55,f56,f57"}))
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"})
    d = json.load(urllib.request.urlopen(req, timeout=20))["data"]
    if not d or not d.get("klines"):
        return None, []
    rows = []
    for ln in d["klines"]:
        p = ln.split(",")
        if len(p) < 7:
            continue
        rows.append((code, p[0], float(p[1]), float(p[3]), float(p[4]), float(p[2]),
                     float(p[5]), float(p[6])))
    return d.get("name"), rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default="")
    ap.add_argument("--incremental", action="store_true")
    ap.add_argument("--sleep", type=float, default=0.4)
    a = ap.parse_args()

    con = sqlite3.connect(DB)
    q = "SELECT fund_code, exchange FROM reit_fund WHERE status='listed'"
    if a.code:
        q += f" AND fund_code='{a.code}'"
    funds = con.execute(q + " ORDER BY fund_code").fetchall()

    beg = "0"
    if a.incremental:
        last = con.execute("SELECT MAX(trade_date) FROM reit_quote").fetchone()[0]
        if last:
            beg = last.replace("-", "")

    ok, fail, total = 0, [], 0
    for i, (code, exch) in enumerate(funds, 1):
        try:
            _, rows = fetch(code, exch, beg)
            if not rows:
                fail.append((code, "empty")); continue
            con.executemany("INSERT OR REPLACE INTO reit_quote"
                            "(fund_code,trade_date,open,close,high,low,volume,amount,source,_loaded_at)"
                            " VALUES(?,?,?,?,?,?,?,?,?,?)",
                            [(r[0], r[1], r[2], r[5], r[3], r[4], r[6], r[7], "eastmoney",
                              date.today().isoformat()) for r in rows])
            # 首日回填上市日期
            first = rows[0][1]
            con.execute("UPDATE reit_fund SET list_date=? WHERE fund_code=? AND (list_date IS NULL OR list_date='')",
                        (first, code))
            total += len(rows); ok += 1
        except Exception as e:
            fail.append((code, str(e)[:60]))
        if i % 20 == 0:
            print(f"  ... {i}/{len(funds)} rows={total}")
        time.sleep(a.sleep)

    con.execute("INSERT INTO sync_log(run_at,task,status,rows_affected,fail_count,message) VALUES(?,?,?,?,?,?)",
                (date.today().isoformat(), "fetch_quote", "ok" if not fail else "partial",
                 total, len(fail), f"funds_ok={ok} fail={len(fail)}"))
    con.commit()
    con.close()
    print(f"done funds={ok}/{len(funds)} rows={total} fail={len(fail)}")
    for f in fail[:10]:
        print("  fail", f)


if __name__ == "__main__":
    main()
