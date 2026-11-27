#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_trace.py — 溯源审计：数据能否回到原始文件"""
import os, sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "reits.db")
PDF = os.path.join(BASE, "数据", "pdf")
con = sqlite3.connect(DB)
q = lambda s: con.execute(s).fetchone()[0]

print("=== A. 公告层 reit_doc ===")
print("总数", q("SELECT COUNT(*) FROM reit_doc"))
print("有 url", q("SELECT COUNT(*) FROM reit_doc WHERE url IS NOT NULL AND url!=''"))
print("有 PDF 直链", q("SELECT COUNT(*) FROM reit_doc WHERE local_path LIKE 'https://pdf%'"))
print("有本地文件路径", q("SELECT COUNT(*) FROM reit_doc WHERE local_path NOT LIKE 'http%' AND local_path IS NOT NULL"))

print("\n=== B. 本地 PDF 实体 ===")
files = [f for f in os.listdir(PDF) if f.endswith(".pdf")]
print("PDF 文件数", len(files))
print("占用", round(sum(os.path.getsize(os.path.join(PDF, f)) for f in files) / 1e6), "MB")

print("\n=== C. 业务表 → 溯源外键 ===")
for t, col in [("reit_asset", "source_doc"), ("reit_fin", "source_doc"),
               ("reit_ops", "source_doc"), ("reit_forecast", "source_doc"),
               ("reit_event", "source_url"), ("reit_doc", "doc_id")]:
    n = q(f"SELECT COUNT(*) FROM {t}")
    has = q(f"SELECT COUNT(*) FROM {t} WHERE {col} IS NOT NULL AND {col}!=''")
    print(f"{t:<14} 行 {n:>5}  有{col} {has:>5}  ({has/max(n,1)*100:.0f}%)")

print("\n=== D. 外键能否落到 reit_doc ===")
print("asset.source_doc 命中", q("SELECT COUNT(*) FROM reit_asset a JOIN reit_doc d ON d.doc_id=a.source_doc"))
print("fin.source_doc 命中", q("SELECT COUNT(*) FROM reit_fin f JOIN reit_doc d ON d.doc_id=f.source_doc"))
print("forecast.source_doc 命中", q("SELECT COUNT(*) FROM reit_forecast f JOIN reit_doc d ON d.doc_id=f.source_doc"))

print("\n=== E. 原始快照目录 ===")
raw = os.path.join(BASE, "数据", "raw")
print("raw 目录存在:", os.path.isdir(raw))
if os.path.isdir(raw):
    print("raw 文件数", len(os.listdir(raw)))
