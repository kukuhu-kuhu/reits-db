#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""import_raw.py — 从 数据/raw/ 快照重建 db/reits.db（开源仓库自带数据的复原入口）

用法：
    python3 pipeline/import_raw.py                     # 用 数据/raw 里最新一份快照
    python3 pipeline/import_raw.py --tag 20261127      # 指定快照日期
    python3 pipeline/import_raw.py --db /tmp/x.db      # 指定输出库

流程：建表（db/schema.sql）→ 逐表导入 JSON → 行情 CSV → 打印行数
幂等：INSERT OR REPLACE（重复执行不会翻倍）
"""
import argparse
import csv
import glob
import json
import os
import re
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
SCHEMA = os.path.join(BASE, "db", "schema.sql")
RAW = os.path.join(BASE, "数据", "raw")

JSON_TABLES = ["reit_fund", "reit_doc", "reit_asset", "reit_asset_hist", "reit_fin", "reit_ops",
               "reit_forecast", "reit_share", "reit_valuation", "reit_event", "reit_index"]


def latest_tag():
    tags = [re.search(r"_(\d{8})\.json$", f).group(1)
            for f in glob.glob(os.path.join(RAW, "_manifest_*.json"))]
    return max(tags)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="")
    ap.add_argument("--db", default=DB)
    a = ap.parse_args()
    tag = a.tag or latest_tag()

    os.makedirs(os.path.dirname(os.path.abspath(a.db)), exist_ok=True)
    con = sqlite3.connect(a.db)
    con.executescript(open(SCHEMA, encoding="utf-8").read())

    total = 0
    for t in JSON_TABLES:
        fn = os.path.join(RAW, f"{t}_{tag}.json")
        if not os.path.exists(fn):
            print(f"  skip {t}（无 {tag} 快照）")
            continue
        rows = json.load(open(fn, encoding="utf-8"))
        if not rows:
            print(f"  {t:<18} 0")
            continue
        have = {r[1] for r in con.execute(f"PRAGMA table_info({t})")}
        cols = [c for c in rows[0].keys() if c in have]
        dropped = [c for c in rows[0].keys() if c not in have]
        if dropped:
            print(f"  [warn] {t} 目标表缺列已跳过：{dropped}")
        ph = ",".join("?" * len(cols))
        sql = f"INSERT OR REPLACE INTO {t}({','.join(cols)}) VALUES({ph})"
        con.executemany(sql, [tuple(r.get(c) for c in cols) for r in rows])
        con.commit()
        total += len(rows)
        print(f"  {t:<18} {len(rows)}")

    q = os.path.join(RAW, f"reit_quote_{tag}.csv")
    if os.path.exists(q):
        with open(q, encoding="utf-8") as f:
            r = csv.DictReader(f)
            cols = r.fieldnames
            rows = list(r)
        ph = ",".join("?" * len(cols))
        con.executemany(f"INSERT OR REPLACE INTO reit_quote({','.join(cols)}) VALUES({ph})",
                        [tuple(x[c] for c in cols) for x in rows])
        con.commit()
        total += len(rows)
        print(f"  {'reit_quote':<18} {len(rows)}")

    con.close()
    print(f"done tag={tag} rows={total} db={a.db}")


if __name__ == "__main__":
    main()
