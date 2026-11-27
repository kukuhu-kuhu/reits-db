#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_announce.py — 拉 REITs 公告列表（东财 F10），写 reit_doc + reit_event

来源：https://api.fund.eastmoney.com/f10/JJGG?fundCode=<code>&pageIndex=N&pageSize=50&type=0
PDF 直链：https://pdf.dfcfw.com/pdf/H2_<ID>_1.pdf（实测 200 / application/pdf）

用法：
    python3 REITs/pipeline/fetch_announce.py              # 全部有代码的基金
    python3 REITs/pipeline/fetch_announce.py --code 508000
    python3 REITs/pipeline/fetch_announce.py --max-pages 3
"""
import argparse
import hashlib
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

DOC_RULES = [
    ("招募书", ["招募说明书", "招募书"]),
    ("季报", ["季度报告"]),
    ("年报", ["年度报告"]),
    ("上市公告", ["上市交易公告书", "上市公告"]),
    ("分红", ["分红", "收益分配", "现金分派"]),
    ("扩募", ["扩募", "扩募说明书"]),
    ("发售", ["发售", "询价", "认购"]),
    ("评估", ["评估报告", "估值报告"]),
]


def doc_type(title):
    # 提示性公告/摘要 不是正文文件
    if "提示性公告" in title or "摘要" in title:
        return "其他"
    for t, kws in DOC_RULES:
        if any(k in title for k in kws):
            return t
    return "其他"


def fetch(code, page, size=50):
    url = ("https://api.fund.eastmoney.com/f10/JJGG?" + urllib.parse.urlencode({
        "fundCode": code, "pageIndex": page, "pageSize": size, "type": 0}))
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Referer": "http://fundf10.eastmoney.com/"})
    return json.load(urllib.request.urlopen(req, timeout=20))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default="")
    ap.add_argument("--max-pages", type=int, default=6)
    ap.add_argument("--sleep", type=float, default=0.3)
    a = ap.parse_args()

    con = sqlite3.connect(DB)
    q = "SELECT fund_code FROM reit_fund WHERE LENGTH(fund_code)=6"
    if a.code:
        q += f" AND fund_code='{a.code}'"
    codes = [r[0] for r in con.execute(q + " ORDER BY fund_code")]

    n_doc, n_evt, fail = 0, 0, []
    today = date.today().isoformat()
    for i, code in enumerate(codes, 1):
        page, got, total = 1, 0, None
        while page <= a.max_pages:
            try:
                d = fetch(code, page)
            except Exception as e:
                fail.append((code, page, str(e)[:50])); break
            total = d.get("TotalCount") or 0
            data = d.get("Data") or []
            if not data:
                break
            for it in data:
                aid = it.get("ID") or ""
                title = it.get("TITLE") or ""
                pub = (it.get("PUBLISHDATEDesc") or "")[:10]
                url = f"https://fund.eastmoney.com/gonggao/{code},{aid}.html"
                doc_id = hashlib.md5(url.encode()).hexdigest()[:16]
                dt = doc_type(title)
                pdf = f"https://pdf.dfcfw.com/pdf/H2_{aid}_1.pdf"
                con.execute("INSERT OR REPLACE INTO reit_doc"
                            "(doc_id,fund_code,doc_type,title,url,local_path,published_at,pages,parsed,source,_loaded_at)"
                            " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                            (doc_id, code, dt, title, url, pdf, pub, None, 0, "eastmoney", today))
                n_doc += 1
                # 关键类型写事件
                ev_map = {"上市公告": "上市", "分红": "分红", "扩募": "扩募",
                          "招募书": "招募书", "发售": "发售"}
                if dt in ev_map:
                    eid = hashlib.md5(f"{code}|{pub}|{dt}|{title}".encode()).hexdigest()[:16]
                    con.execute("INSERT OR IGNORE INTO reit_event"
                                "(event_id,fund_code,event_date,event_type,title,detail,amount_yi,source_url,_loaded_at)"
                                " VALUES(?,?,?,?,?,?,?,?,?)",
                                (eid, code, pub, ev_map[dt], title, "", None, url, today))
                    n_evt += 1
            got += len(data)
            if total and got >= total:
                break
            page += 1
            time.sleep(a.sleep)
        if i % 10 == 0:
            print(f"  ... {i}/{len(codes)} docs={n_doc} evts={n_evt}")

    con.execute("INSERT INTO sync_log(run_at,task,status,rows_affected,fail_count,message) VALUES(?,?,?,?,?,?)",
                (today, "fetch_announce", "ok" if not fail else "partial", n_doc, len(fail),
                 f"funds={len(codes)} evts={n_evt} fail={len(fail)}"))
    con.commit()
    con.close()
    print(f"done funds={len(codes)} docs={n_doc} events={n_evt} fail={len(fail)}")
    for f in fail[:8]:
        print("  fail", f)


if __name__ == "__main__":
    main()
