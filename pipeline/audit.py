#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit.py — REITs 库基础体检（S1 后必跑）

覆盖 5 组 18 项：主数据 / 行情 / 公告 / 事件 / 一致性
输出 PASS / WARN / FAIL，退出码 1 表示有 FAIL。

用法：python3 REITs/pipeline/audit.py [--db PATH] [--pdf-sample 0]
"""
import argparse
import os
import sqlite3
import urllib.request
from datetime import date

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
PROVINCES = {"北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江", "上海", "江苏", "浙江",
             "安徽", "福建", "江西", "山东", "河南", "湖北", "湖南", "广东", "广西", "海南", "重庆",
             "四川", "贵州", "云南", "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆", "香港", "澳门", "台湾"}
RESULTS = []


def add(group, name, level, n, sample=""):
    RESULTS.append((group, name, level, n, sample))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    ap.add_argument("--pdf-sample", type=int, default=0)
    a = ap.parse_args()
    con = sqlite3.connect(a.db)
    today = date.today().isoformat()

    # ---------- A 主数据 ----------
    rows = con.execute("SELECT fund_code,exchange,status,province,city,list_date,reits_type,category "
                       "FROM reit_fund").fetchall()
    bad_ex = [r for r in rows if r[0][:1] == "5" and r[1] != "SH" or r[0][:1] == "1" and r[1] != "SZ"]
    add("A 主数据", "代码-交易所一致", "FAIL" if bad_ex else "PASS", len(bad_ex), bad_ex[:2])

    bad_prov = [r for r in rows if r[3] and r[3] not in PROVINCES]
    add("A 主数据", "省份在 31 省内", "FAIL" if bad_prov else "PASS", len(bad_prov),
        [(r[0], r[3]) for r in bad_prov[:3]])

    no_city = [r for r in rows if r[2] == "listed" and not r[4]]
    add("A 主数据", "已上市有城市", "WARN" if no_city else "PASS", len(no_city), no_city[:2])

    conflict = [r for r in rows if "商业不动产" in (r[6] or "") and r[7] != "商业不动产"]
    add("A 主数据", "reits_type↔category 一致", "FAIL" if conflict else "PASS", len(conflict),
        conflict[:3])

    # 临时码：P + 6 位 hash，检查冲突与长度
    tmp = [r for r in rows if r[0].startswith("P")]
    bad_tmp = [r for r in tmp if len(r[0]) != 7]
    add("A 主数据", "临时码格式 P+6", "WARN" if bad_tmp else "PASS", len(bad_tmp), bad_tmp[:2])

    # ---------- B 行情 ----------
    cal = [r[0] for r in con.execute("SELECT DISTINCT trade_date FROM reit_quote ORDER BY 1")]
    n_cal = len(cal)
    add("B 行情", "交易日历", "PASS", n_cal, f"{cal[0]} ~ {cal[-1]}" if cal else "")

    q = con.execute("SELECT fund_code,COUNT(*),MIN(trade_date),MAX(trade_date) FROM reit_quote GROUP BY fund_code").fetchall()
    # 覆盖率分母 = 该基金上市后全库交易日数（晚上市不算缺口）
    cal_set = cal
    ld = dict(con.execute("SELECT fund_code,list_date FROM reit_fund").fetchall())
    short = []
    for code, cnt, mn, mx in q:
        start = ld.get(code) or (mn or cal[0])
        denom = sum(1 for d in cal_set if d >= start)
        if denom and cnt < denom * 0.9:
            short.append((code, cnt, denom, round(cnt/denom, 2)))
    add("B 行情", "覆盖 ≥ 上市后 90%", "WARN" if short else "PASS", len(short), short[:3])

    bad_px = con.execute("SELECT COUNT(*) FROM reit_quote WHERE close<=0 OR high<=0 OR low<=0").fetchone()[0]
    add("B 行情", "价格为正", "FAIL" if bad_px else "PASS", bad_px)

    bad_ohlc = con.execute("SELECT COUNT(*) FROM reit_quote WHERE high<MAX(open,close) OR low>MIN(open,close) "
                           "OR high<low").fetchone()[0]
    add("B 行情", "OHLC 逻辑自洽", "FAIL" if bad_ohlc else "PASS", bad_ohlc)

    jump = con.execute("""SELECT fund_code,trade_date,close,pct_chg FROM reit_quote
                          WHERE ABS(pct_chg)>30""").fetchall()
    add("B 行情", "单日涨跌 ≤30%", "WARN" if jump else "PASS", len(jump), jump[:3])

    latest = con.execute("SELECT MAX(trade_date) FROM reit_quote").fetchone()[0]
    lag = [x for x in q if x[3] != latest]
    add("B 行情", "全部更新到最新交易日", "WARN" if lag else "PASS", len(lag),
        [(x[0], x[3]) for x in lag[:3]] + [f"latest={latest}"])

    ld_mismatch = con.execute("""SELECT f.fund_code,f.list_date,(SELECT MIN(q.trade_date) FROM reit_quote q
                                 WHERE q.fund_code=f.fund_code)
                                 FROM reit_fund f WHERE f.status='listed'
                                 AND f.list_date != (SELECT MIN(q.trade_date) FROM reit_quote q WHERE q.fund_code=f.fund_code)""").fetchall()
    add("B 行情", "list_date=行情首日", "WARN" if ld_mismatch else "PASS", len(ld_mismatch), ld_mismatch[:3])

    # ---------- C 公告 ----------
    dup = con.execute("""SELECT fund_code,title,COUNT(*) c FROM reit_doc
                         GROUP BY fund_code,title,published_at HAVING c>1""").fetchall()
    add("C 公告", "同日同标题不重复", "WARN" if dup else "PASS", len(dup), dup[:3])

    tomorrow = (date.today().replace(day=date.today().day)).isoformat()
    import datetime as _dt
    tomorrow = (_dt.date.today() + _dt.timedelta(days=1)).isoformat()
    out_range = con.execute("SELECT COUNT(*) FROM reit_doc WHERE published_at>? OR published_at<'2019-01-01'", (tomorrow,)).fetchone()[0]
    add("C 公告", "公告日期在合理区间", "WARN" if out_range else "PASS", out_range, today)

    orphan = con.execute("SELECT COUNT(*) FROM reit_doc d LEFT JOIN reit_fund f ON f.fund_code=d.fund_code WHERE f.fund_code IS NULL").fetchone()[0]
    add("C 公告", "公告基金外键存在", "FAIL" if orphan else "PASS", orphan)

    thin = con.execute("SELECT fund_code,COUNT(*) c FROM reit_doc GROUP BY fund_code HAVING c<10").fetchall()
    add("C 公告", "每只 ≥10 条公告", "WARN" if thin else "PASS", len(thin), thin[:3])

    no_type = con.execute("SELECT COUNT(*) FROM reit_doc WHERE doc_type IS NULL OR doc_type=''").fetchone()[0]
    add("C 公告", "doc_type 非空", "FAIL" if no_type else "PASS", no_type)

    # ---------- D 事件 ----------
    ev_dup = con.execute("""SELECT fund_code,event_date,event_type,title,COUNT(*) c FROM reit_event
                            GROUP BY 1,2,3,4 HAVING c>1""").fetchall()
    add("D 事件", "事件不重复", "WARN" if ev_dup else "PASS", len(ev_dup), ev_dup[:2])
    ev_orphan = con.execute("SELECT COUNT(*) FROM reit_event e LEFT JOIN reit_fund f ON f.fund_code=e.fund_code WHERE f.fund_code IS NULL").fetchone()[0]
    add("D 事件", "事件基金外键存在", "FAIL" if ev_orphan else "PASS", ev_orphan)

    # ---------- E 一致性 ----------
    n_fund = con.execute("SELECT COUNT(*) FROM reit_fund").fetchone()[0]
    n_listed = con.execute("SELECT COUNT(*) FROM reit_fund WHERE status='listed'").fetchone()[0]
    add("E 一致性", "基金总数=143", "PASS" if n_fund == 143 else "WARN", n_fund, f"listed={n_listed}")

    # ---------- PDF 抽样（可选） ----------
    if a.pdf_sample:
        rows = con.execute("SELECT doc_id,url,local_path FROM reit_doc ORDER BY RANDOM() LIMIT ?", (a.pdf_sample,)).fetchall()
        ok = 0
        for doc_id, url, pdf in rows:
            try:
                req = urllib.request.Request(pdf, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    if r.status == 200 and "pdf" in (r.headers.get("Content-Type") or ""):
                        ok += 1
            except Exception:
                pass
        add("C 公告", "PDF 链接抽样可访问", "PASS" if ok == len(rows) else "WARN",
            f"{ok}/{len(rows)}")

    con.close()

    # ---------- 输出 ----------
    print(f"== REITs 基础体检 · {a.db} ==")
    cur_g = ""
    for g, name, level, n, sample in RESULTS:
        if g != cur_g:
            print(f"\n[{g}]")
            cur_g = g
        tag = {"PASS": "✅", "WARN": "⚠️ ", "FAIL": "❌"}[level]
        print(f"  {tag} {name:<24s} {str(n):>6s}  {sample if sample else ''}")
    fail = sum(1 for x in RESULTS if x[2] == "FAIL")
    warn = sum(1 for x in RESULTS if x[2] == "WARN")
    print(f"\n== 合计 {len(RESULTS)} 项：PASS {len(RESULTS)-fail-warn} / WARN {warn} / FAIL {fail} ==")
    raise SystemExit(1 if fail else 0)


if __name__ == "__main__":
    main()
