#!/usr/bin/env bash
# sync_reits.sh — REITs 库一键同步（骨架）
#
# 用法：
#   bash REITs/sync_reits.sh --master     主数据：拉源 → 合并 → 入库 → 门控
#   bash REITs/sync_reits.sh --check      只跑门控
#   bash REITs/sync_reits.sh --backup     备份 db
#   bash REITs/sync_reits.sh --daily      每日（公告 + 增量行情）
#
# cron 建议（服务器/本机）：
#   30 8  * * 1-5   bash REITs/sync_reits.sh --daily   >> REITs/logs/daily.log 2>&1
#   0  9  * * 1     bash REITs/sync_reits.sh --master  >> REITs/logs/master.log 2>&1
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p logs db backup 数据

TASK="${1:---check}"
TS=$(date +%Y%m%d_%H%M)

backup() {
  if [ -f db/reits.db ]; then
    cp db/reits.db "backup/reits_${TS}.db"
    echo "[backup] backup/reits_${TS}.db"
  fi
}

case "$TASK" in
  --master)
    backup
    echo "[1/3] fetch master ..."
    python3 pipeline/fetch_master.py || echo "[warn] fetch_master 失败，沿用本地快照"
    echo "[2/3] merge -> 数据/reit_projects.csv"
    python3 build_project_table.py
    echo "[3/3] load -> db/reits.db"
    python3 pipeline/load_master.py
    python3 pipeline/check_invariants.py
    ;;
  --check)
    python3 pipeline/check_invariants.py
    ;;
  --backup)
    backup
    ;;
  --daily)
    echo "[1/3] announcements ..."
    python3 pipeline/fetch_announce.py --sleep 0.3
    echo "[2/3] quotes (incremental) ..."
    python3 pipeline/fetch_quote.py --incremental --sleep 0.3
    echo "[3/3] gates ..."
    python3 pipeline/check_invariants.py
    ;;
  *)
    echo "unknown task: $TASK"; exit 2 ;;
esac
