#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_lockup.py — 从上市公告抽「份额总额 / 上市交易份额 / 限售份额」→ reit_share"""
import os, re, sqlite3, urllib.request
import fitz

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
PDF = os.path.join(BASE, "数据", "pdf")
P_TOTAL = re.compile(r"基金份额总额\s*[为:：]\s*([\d,]+(?:\.\d+)?)\s*(万|亿)?\s*份")
P_TRADE = re.compile(r"上市交易(?:份额为|无限售安排的份额为)\s*([\d,]+(?:\.\d+)?)\s*(万|亿)?\s*份")
P_LOCK = re.compile(r"(?:限售份额为|有限售安排的份额为)\s*([\d,]+(?:\.\d+)?)\s*(万|亿)?\s*份")


def to_num(v, unit):
    x = float(v.replace(",", ""))
    if unit == "亿":
        x *= 1e8
    elif unit == "万":
        x *= 1e4
    return x

con = sqlite3.connect(DB)
codes = [r[0] for r in con.execute("SELECT fund_code FROM reit_fund WHERE status='listed' ORDER BY fund_code")]
ok = fail = 0
for c in codes:
    row = con.execute("""SELECT doc_id, COALESCE(pdf_url, local_path), published_at FROM reit_doc
        WHERE fund_code=? AND doc_type='上市公告' ORDER BY published_at DESC LIMIT 1""", (c,)).fetchone()
    if not row:
        fail += 1
        continue
    did, url, pub = row
    fn = os.path.join(PDF, f"{c}_ls_{did}.pdf")
    if not os.path.exists(fn):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                                       "Referer": "https://fund.eastmoney.com/"})
            open(fn, "wb").write(urllib.request.urlopen(req, timeout=180).read())
        except Exception:
            fail += 1
            continue
    try:
        doc = fitz.open(fn)
    except Exception:
        fail += 1
        continue
    total = trade = lock = None
    for i in range(min(12, doc.page_count)):
        t = doc[i].get_text()
        if total is None:
            m = P_TOTAL.search(t)
            if m: total = to_num(m.group(1), m.group(2))
        if trade is None:
            m = P_TRADE.search(t)
            if m: trade = to_num(m.group(1), m.group(2))
        if lock is None:
            m = P_LOCK.search(t)
            if m: lock = to_num(m.group(1), m.group(2))
        if total and lock:
            break
    if not (total and lock):
        fail += 1
        continue
    con.execute("""INSERT OR REPLACE INTO reit_share
        (fund_code,event_date,event_type,units_mn,ratio,unlock_date,holder,note,source_url,_loaded_at)
        VALUES(?,?,?,?,?,?,?,?,?,date('now'))""",
        (c, pub or "", "战配限售", round(lock / 1e6, 2),
         round(trade / total * 100, 2) if trade else None, None, "战略配售",
         f"总份额{total/1e8:.2f}亿 交易{trade/1e8:.2f}亿 限售{lock/1e8:.2f}亿" if trade else "",
         url))
    ok += 1
con.commit()
print(f"lockup ok={ok} fail={fail}")
print("rows", con.execute("SELECT COUNT(*) FROM reit_share WHERE event_type='战配限售'").fetchone()[0])
