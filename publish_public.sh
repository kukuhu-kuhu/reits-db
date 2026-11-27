#!/usr/bin/env bash
# publish_public.sh — 生成开源发布目录 REITs-public/（码 + 文档 + 研究卡 + 数据快照）
#
# 用法：
#   bash REITs/publish_public.sh                  # 同步到 ../REITs-public
#   bash REITs/publish_public.sh /path/to/dst     # 指定目录
#
# 不含：db/reits.db（432MB）、backup/、数据/pdf/（2.8GB）、logs/、微信推送_20261105/、模板.json
# 含：pipeline/、build_*.py、schema.sql、数据/raw 快照、研究卡、看板 HTML、机制文档
# 脱敏：内网 SSH 别名、本机绝对路径
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
DST="${1:-$(dirname "$SRC")/REITs-public}"
mkdir -p "$DST"

rsync -a --delete \
  --exclude '.git/' \
  --exclude 'README.md' \
  --exclude 'LICENSE' \
  --exclude 'LICENSE-DATA' \
  --exclude '.gitignore' \
  --exclude '模板.json' \
  --exclude 'db/reits.db*' \
  --exclude 'backup/' \
  --exclude '数据/pdf/' \
  --exclude 'logs/' \
  --exclude '微信推送_20261105/' \
  --exclude '__pycache__/' \
  --exclude '*.pyc' \
  --exclude '.DS_Store' \
  "$SRC/" "$DST/"

# 脱敏（只改发布目录，不动源目录）
python3 - "$DST" <<'PY'
import pathlib, sys
dst = pathlib.Path(sys.argv[1])
SUBS = [
    ("<your-server>", "<your-server>"),
    ("", ""),
    ("", ""),
]
n = 0
for p in dst.rglob("*"):
    if not p.is_file() or ".git" in p.parts:
        continue
    if p.suffix.lower() not in {".md", ".html", ".json", ".csv", ".py", ".sh", ".txt"}:
        continue
    t = p.read_text(encoding="utf-8", errors="ignore")
    o = t
    for a, b in SUBS:
        t = t.replace(a, b)
    if t != o:
        p.write_text(t, encoding="utf-8")
        n += 1
print(f"[sanitize] cleaned {n} files")
PY

# 被 rsync 排除但可能残留的内网描述文件
rm -f "$DST/模板.json"

echo "[ok] 同步完成 -> $DST"
du -sh "$DST"
