#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_history.py — LLM 抽招募书「表1-3 经营情况」三年数据"""
import argparse, json, os, re, sqlite3, urllib.request
from datetime import date
import fitz

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
PAT = re.compile(r"[\d.]+")

PROMPT = """从下面的公募REITs招募说明书片段中，抽取每个不动产项目最近三年的经营指标。

要求：
1. 只输出 JSON，不要解释。
2. 每个项目一个对象，"years" 按年份从早到晚。
3. 出租率、收缴率写百分数数值（100.00 表示 100%）；租金写元/平方米/月。
4. 原文没有的写 null，禁止推算或跨项目借用。
5. 只取表格里明确标注年份的列，不要把“本期末”当成某一年。

schema:
{"assets":[{"asset_name":"","years":[{"year":2023,"occupancy":null,"rent_psm":null,"collect_rate":null},
{"year":2024,"occupancy":null,"rent_psm":null,"collect_rate":null},
{"year":2025,"occupancy":null,"rent_psm":null,"collect_rate":null}]}]}

片段：
---
{text}
---"""


def key():
    k = os.environ.get("DEEPSEEK_API_KEY")
    if k:
        return k
    p = os.path.expanduser("~/.dsh/.credentials.yaml")
    if not os.path.exists(p):
        return None
    m = re.search(r"DEEPSEEK_API_KEY:\s*['\"]?([A-Za-z0-9_\-]+)", open(p).read())
    return m.group(1) if m else None


def llm(text, k):
    body = json.dumps({"model": "deepseek-chat", "temperature": 0,
                       "response_format": {"type": "json_object"},
                       "messages": [{"role": "user", "content": PROMPT.replace("{text}", text)}]}).encode()
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=body,
                                 headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=180))
    return r["choices"][0]["message"]["content"], r.get("usage", {})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default="")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    con = sqlite3.connect(DB)
    codes = [r[0] for r in con.execute(
        "SELECT fund_code FROM reit_fund WHERE status='listed' ORDER BY fund_code")]
    if a.code:
        codes = [a.code]
    if a.limit:
        codes = codes[:a.limit]
    if not a.code:
        done = {r[0] for r in con.execute("SELECT DISTINCT fund_code FROM reit_asset_hist")}
        codes = [c for c in codes if c not in done]
    k = key()
    today = date.today().isoformat()
    ok = fail = 0
    for c in codes:
        row = con.execute("SELECT doc_id, local_path FROM reit_doc WHERE fund_code=? AND doc_type='招募书' "
                          "AND title NOT LIKE '%提示%' AND title NOT LIKE '%摘要%' ORDER BY published_at DESC LIMIT 1",
                          (c,)).fetchone()
        if not row:
            fail += 1; continue
        did, lp = row
        if str(lp).startswith("http"):
            fail += 1; continue
        fp = os.path.join(BASE, lp)
        if not os.path.exists(fp):
            fail += 1; continue
        try:
            doc = fitz.open(fp)
        except Exception:
            fail += 1; continue
        # 取概要与第二章经营章节（通常 25-60 页或其他位置）
        pages = set()
        for i in range(min(300, doc.page_count)):
            t = doc[i].get_text()
            if ("出租率" in t or "经营指标" in t or "运营指标" in t) and "%" in t:
                pages.update([i - 1, i, i + 1])
            if len(pages) >= 18:
                break
        if not pages:
            pages = set(range(24, min(60, doc.page_count)))
        text = "\n".join(doc[i].get_text() for i in sorted(p for p in pages if 0 <= p < doc.page_count))[:30000]
        if len(text) < 800:
            fail += 1; continue
        try:
            content, usage = llm(text, k)
            obj = json.loads(content)
        except Exception:
            fail += 1; continue
        n = 0
        for x in obj.get("assets", []):
            name = (x.get("asset_name") or "").strip()
            if not name:
                continue
            # 优先匹配 reit_asset 里已有的 asset_id（名称包含关系）
            _amap = dict(con.execute("SELECT asset_name, asset_id FROM reit_asset WHERE fund_code=?", (c,)).fetchall())
            aid = None
            _norm = lambda x: re.sub(r"(项目|大厦|中心|园区|广场|公寓|店)$", "", str(x))
            for _an, _ai in _amap.items():
                if name in _an or _an in name:
                    aid = _ai
                    break
            if not aid:
                for _an, _ai in _amap.items():
                    if _norm(name)[:4] and _norm(name)[:4] in _norm(_an):
                        aid = _ai
                        break
            if not aid:
                aid = __import__("hashlib").md5(f"{c}|{name}".encode()).hexdigest()[:16]
            for y in x.get("years", []):
                if not y.get("year"):
                    continue
                con.execute("""INSERT OR REPLACE INTO reit_asset_hist
                    (fund_code,asset_id,year,occupancy,rent_psm,collect_rate,source_doc,_loaded_at)
                    VALUES(?,?,?,?,?,?,?,?)""",
                    (c, aid, y["year"], y.get("occupancy"), y.get("rent_psm"),
                     y.get("collect_rate"), did, today))
                n += 1
        con.commit()
        ok += 1
        print(f"[{c}] assets={len(obj.get('assets',[]))} rows={n} tok={usage.get('total_tokens')}", flush=True)
    print(f"done ok={ok} fail={fail} rows={con.execute('SELECT COUNT(*) FROM reit_asset_hist').fetchone()[0]}")


if __name__ == "__main__":
    main()
