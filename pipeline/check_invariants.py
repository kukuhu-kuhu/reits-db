#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_invariants.py — REITs 库结构门控（对标城市更新 check_cu_invariants）

用法：python3 REITs/pipeline/check_invariants.py [--db PATH]
退出码：0 通过（可有 WARN）；1 有 ERROR
"""
import argparse
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")

CHECKS = []


def check(code, level, desc):
    def deco(fn):
        CHECKS.append((code, level, desc, fn))
        return fn
    return deco


@check("I1", "WARN", "已上市必须有上市日期")
def i1(con):
    return con.execute("SELECT fund_code,short_name FROM reit_fund "
                       "WHERE status='listed' AND (list_date IS NULL OR list_date='')").fetchall()


@check("I2", "ERROR", "offering/established/listed 必须有六位代码")
def i2(con):
    return con.execute("SELECT fund_code,short_name,status FROM reit_fund "
                       "WHERE status IN ('offering','established','listed') "
                       "AND (LENGTH(fund_code)!=6 OR fund_code LIKE 'P%')").fetchall()


@check("I3", "ERROR", "基金代码唯一（主键冲突）")
def i3(con):
    return con.execute("SELECT fund_code,COUNT(*) c FROM reit_fund GROUP BY fund_code HAVING c>1").fetchall()


@check("I4", "WARN", "已上市必须有省/市")
def i4(con):
    return con.execute("SELECT fund_code,short_name FROM reit_fund WHERE status='listed' "
                       "AND (province IS NULL OR province='' OR city IS NULL OR city='')").fetchall()


@check("I5", "ERROR", "状态必须在枚举内")
def i5(con):
    return con.execute("SELECT fund_code,status FROM reit_fund WHERE status NOT IN "
                       "('filing','review','registered','offering','established','listed','delisted')").fetchall()


@check("I6", "ERROR", "底层资产必须挂到存在的基金")
def i6(con):
    return con.execute("SELECT a.asset_id,a.fund_code FROM reit_asset a "
                       "LEFT JOIN reit_fund f ON f.fund_code=a.fund_code WHERE f.fund_code IS NULL").fetchall()


@check("I7", "ERROR", "申报中无代码必须用 P 前缀临时码")
def i7(con):
    return con.execute("SELECT fund_code,short_name FROM reit_fund WHERE status='filing' "
                       "AND fund_code NOT LIKE 'P%' AND LENGTH(fund_code)=6").fetchall()


@check("I8", "WARN", "简称重复（可能同一只未合并）")
def i8(con):
    return con.execute("SELECT short_name,COUNT(*) c FROM reit_fund GROUP BY short_name HAVING c>1").fetchall()


@check("I9", "WARN", "标记 needs_review 的行")
def i9(con):
    return con.execute("SELECT fund_code,short_name,note FROM reit_fund WHERE needs_review=1").fetchall()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    a = ap.parse_args()
    if not os.path.exists(a.db):
        print(f"DB not found: {a.db}"); raise SystemExit(1)
    con = sqlite3.connect(a.db)
    errs = 0
    print(f"== invariants on {a.db} ==")
    for code, level, desc, fn in CHECKS:
        rows = fn(con)
        n = len(rows)
        if n == 0:
            print(f"  {code} {level:5s} OK   {desc}")
        else:
            if level == "ERROR":
                errs += 1
            print(f"  {code} {level:5s} {n:>3d}  {desc}")
            for r in rows[:5]:
                print(f"        {r}")
            if n > 5:
                print(f"        ... 共 {n} 条")
    con.close()
    print("== result:", "PASS" if errs == 0 else f"FAIL ({errs} ERROR)", "==")
    raise SystemExit(0 if errs == 0 else 1)


if __name__ == "__main__":
    main()
