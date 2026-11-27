#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_master.py — 拉取主数据源（过渡期：GitHub 两个开源仓库）

说明：GitHub 源只作过渡与交叉校验，正式主源应为交易所披露（S1 接入）。
      抓取失败不阻断流程：保留本地快照并记 sync_log。

用法：python3 REITs/pipeline/fetch_master.py
"""
import base64
import json
import os
import sqlite3
import urllib.parse
import urllib.request
from datetime import date

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "数据")
DB = os.path.join(BASE, "db", "reits.db")

SOURCES = [
    ("wqm12/C-REITs", "REITs_location_updating.xlsx", "REITs_location_updating_src.xlsx"),
    ("ckhu/c-reits_crawler", "c_reits_funds.csv", "c_reits_funds_src.csv"),
]


def gh(repo, path):
    url = f"https://api.github.com/repos/{repo}/contents/" + urllib.parse.quote(path)
    req = urllib.request.Request(url, headers={
        "User-Agent": "koi-reits-pipeline", "Accept": "application/vnd.github+json"})
    d = json.load(urllib.request.urlopen(req, timeout=40))
    return base64.b64decode(d["content"])


def log(task, status, msg):
    try:
        con = sqlite3.connect(DB)
        con.execute("INSERT INTO sync_log(run_at,task,status,rows_affected,fail_count,message)"
                    " VALUES(?,?,?,?,?,?)", (date.today().isoformat(), task, status, 0, 0, msg))
        con.commit(); con.close()
    except Exception:
        pass


def main():
    ok, fail = 0, []
    for repo, path, out in SOURCES:
        try:
            b = gh(repo, path)
            open(os.path.join(DATA, out), "wb").write(b)
            ok += 1
            print(f"[ok] {repo}/{path} -> 数据/{out} ({len(b)} bytes)")
        except Exception as e:
            fail.append(f"{repo}:{e}")
            print(f"[fail] {repo}/{path}: {e} (沿用本地快照)")
    log("fetch_master", "ok" if not fail else "partial", f"ok={ok} fail={fail}")
    if ok == 0:
        print("[warn] 全部源失败，后续将使用本地已存快照")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
