#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
load_master.py — 把合并后的项目表 upsert 进 reit_fund，并记录变更

用法：
    python3 REITs/pipeline/load_master.py                # 从 数据/reit_projects.csv 导入
    python3 REITs/pipeline/load_master.py --dry-run      # 只看变更不入库

规则：
    · 主键 fund_code；申报中无代码 → 'P'+md5(short_name)[:6]
    · 已存在则更新可变字段，变更写 change_log（new / status / rename / field）
    · first_seen 只在首次写入；last_seen 每次刷新
"""
import argparse
import hashlib
import os
import sqlite3
from datetime import date

import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
CSV = os.path.join(BASE, "数据", "reit_projects.csv")
SCHEMA = os.path.join(BASE, "db", "schema.sql")

STATUS_MAP = {"已上市": "listed", "已发行待上市": "established", "发售中": "offering", "申报中": "filing"}
CAT_MAP = [
    ("交通", "交通"), ("能源", "能源"), ("园区", "园区"), ("产业园", "园区"),
    ("仓储", "仓储物流"), ("物流", "仓储物流"), ("保租", "保障房"), ("租赁住房", "保障房"),
    ("数据中心", "数据中心"), ("新型基础设施", "数据中心"), ("水利", "水利"),
    ("环保", "市政环保"), ("市政", "市政环保"), ("文旅", "文旅"),
    ("消费", "消费"), ("商业零售", "消费"), ("奥特莱斯", "消费"), ("专业市场", "消费"),
    ("商业不动产", "商业不动产"), ("办公", "商业不动产"), ("酒店", "商业不动产"),
]


def cat_of(reits_type: str, asset_type: str) -> str:
    """一级分类看 reits_type（监管口径），二级才看资产类型。
    2026 年商业不动产试点与消费基础设施的底层资产可能同为购物中心/奥特莱斯，
    必须按 reits_type 区分，否则口径混淆。"""
    if "商业不动产" in str(reits_type):
        return "商业不动产"
    for k, v in CAT_MAP:
        if k in str(asset_type):
            return v
    return "其他"


def tmp_code(name: str) -> str:
    return "P" + hashlib.md5(str(name).encode()).hexdigest()[:6]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=CSV)
    ap.add_argument("--db", default=DB)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    os.makedirs(os.path.dirname(a.db), exist_ok=True)
    con = sqlite3.connect(a.db)
    con.executescript(open(SCHEMA, encoding="utf-8").read())

    df = pd.read_csv(a.csv, dtype=str).fillna("")
    today = date.today().isoformat()
    cur = con.cursor()
    changes, n_new, n_upd = [], 0, 0

    for _, r in df.iterrows():
        code = r["fund_code"].strip() or tmp_code(r["fund_short_name"])
        status = STATUS_MAP.get(r["上市状态"], "filing")
        row = dict(
            fund_code=code, exchange=r["exchange"], short_name=r["fund_short_name"],
            full_name=r["fund_full_name"], former_names=r["former_fund_names"],
            reits_type=r["reits_type"], category=cat_of(r["reits_type"], r["asset_type"]),
            asset_type=r["asset_type"], manager="", sponsor=r["sponsor"],
            issue_date="", establish_date="",
            list_date=("" if status != "listed" else ""),
            issue_size_yi=None, status=status, status_date="",
            province=r["province"], city=r["city"], is_extension=0,
            source=r["src"], needs_review=(1 if str(r["note"]).strip() else 0),
            note=r["note"],
        )
        old = cur.execute("SELECT * FROM reit_fund WHERE fund_code=?", (code,)).fetchone()
        cols = [d[1] for d in cur.execute("PRAGMA table_info(reit_fund)")]
        if old is None:
            n_new += 1
            changes.append(("new", code, "fund", "", f'{r["fund_short_name"]}({status})'))
            if not a.dry_run:
                row2 = dict(row, first_seen=today, last_seen=today)
                keys = ",".join(row2.keys())
                qs = ",".join(["?"] * len(row2))
                cur.execute(f"INSERT INTO reit_fund({keys}) VALUES({qs})", list(row2.values()))
        else:
            o = dict(zip(cols, old))
            diff = {}
            for k in ["short_name", "full_name", "status", "category", "province", "city", "sponsor"]:
                nv = str(row.get(k) or "")
                ov = str(o.get(k) or "")
                if nv and nv != ov:
                    diff[k] = (ov, nv)
            if diff:
                n_upd += 1
                for k, (ov, nv) in diff.items():
                    changes.append(("field", code, k, ov, nv))
                if not a.dry_run:
                    sets = ",".join(f"{k}=?" for k in diff)
                    vals = [v[1] for v in diff.values()]
                    cur.execute(f"UPDATE reit_fund SET {sets}, last_seen=? WHERE fund_code=?",
                                vals + [today, code])
            elif not a.dry_run:
                cur.execute("UPDATE reit_fund SET last_seen=? WHERE fund_code=?", (today, code))

    if not a.dry_run:
        for c in changes:
            cur.execute("INSERT INTO change_log(change_date,task,table_name,pk,field,old_value,new_value,source)"
                        " VALUES(?,?,?,?,?,?,?,?)", (today, "load_master", "reit_fund", c[1], c[0], c[3], c[4], "master_csv"))
        cur.execute("INSERT INTO sync_log(run_at,task,status,rows_affected,fail_count,message) VALUES(?,?,?,?,?,?)",
                    (today, "load_master", "ok", len(df), 0, f"new={n_new} upd={n_upd}"))
        con.commit()

    print(f"rows={len(df)} new={n_new} updated={n_upd} changes={len(changes)} dry_run={a.dry_run}")
    for c in changes[:20]:
        print("  ", c)
    if len(changes) > 20:
        print(f"  ... 共 {len(changes)} 条")
    con.close()


if __name__ == "__main__":
    main()
