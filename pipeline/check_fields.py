#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_fields.py — 投研必备 20 字段自检（对齐葱花投研的产品要求）"""
import sqlite3, sys, os

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "db", "reits.db")
con = sqlite3.connect(DB)
q = con.execute

n_listed = q("select count(*) from reit_fund where status='listed'").fetchone()[0]
has = lambda sql: q(sql).fetchone()[0]
tab = lambda t: q("select name from sqlite_master where type='table' and name=?", (t,)).fetchone() is not None
col = lambda t, c: any(r[1] == c for r in q(f"PRAGMA table_info({t})"))

ITEMS = [
    ("基金代码/简称", has("select count(*) from reit_fund where short_name!=''"), 143),
    ("上市日", has("select count(*) from reit_fund where list_date is not null and list_date!=''"), 94),
    ("发行规模", has("select count(*) from reit_fund where issue_size_yi is not null"), 143),
    ("最新价/成交额", has("select count(distinct fund_code) from reit_quote"), 94),
    ("换手率", has("select count(*) from reit_quote where turnover is not null"), 1),
    ("溢价率(vs NAV)", has("select count(*) from reit_quote where premium_nav is not null"), 1),
    ("P/NAV", has("select count(*) from reit_valuation"), 1),
    ("分派率(年化)", has("select count(distinct fund_code) from reit_fin where dist_yield_ann is not null"), 94),
    ("可供分配金额", has("select count(*) from reit_fin where distributable is not null"), 1),
    ("EBITDA/NOI", has("select count(*) from reit_fin where ebitda is not null"), 1),
    ("出租率", has("select count(distinct fund_code) from reit_asset where occupancy is not null"), 93),
    ("租金单价", has("select count(distinct fund_code) from reit_asset where rent_psm is not null"), 93),
    ("WALE", has("select count(distinct fund_code) from reit_asset where wale_years is not null"), 93),
    ("租户集中度", has("select count(distinct fund_code) from reit_asset where anchor_tenant!=''"), 93),
    ("Cap Rate", has("select count(distinct fund_code) from reit_asset where cap_rate is not null"), 93),
    ("评估值", has("select count(distinct fund_code) from reit_asset where valuation_yi is not null"), 93),
    ("扩募记录", has("select count(*) from reit_event where event_type='扩募'"), 1),
    ("解禁表", has("select count(*) from reit_share where event_type='战配解禁'") if tab("reit_share") else 0, 94),
    ("分红记录", max(has("select count(*) from reit_distribution") if tab("reit_distribution") else 0,
                   has("select count(*) from reit_event where event_type='分红'")), 1),
    ("中证REITs指数", has("select count(*) from reit_index") if tab("reit_index") else 0, 1),
]

print(f"{'字段':<16}{'有值':>9}{'应有':>9}  状态")
ok = warn = bad = 0
for name, have, need in ITEMS:
    if need > 1:
        pct = have / need
        tag = "✅" if pct >= 0.9 else ("⚠️" if pct > 0 else "❌")
    else:
        tag = "✅" if have > 0 else "❌"
    if tag == "✅": ok += 1
    elif tag == "⚠️": warn += 1
    else: bad += 1
    print(f"{name:<16}{have:>9}{need:>9}  {tag}")
print(f"\n合计 {len(ITEMS)} 项：✅ {ok} / ⚠️ {warn} / ❌ {bad}")
sys.exit(0 if bad == 0 else 1)
