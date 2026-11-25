"""Daily online backup of smartlife.db (SQLite backup API: safe while the
devices keep writing). Keeps the newest KEEP_DAYS files in DATA/backup/db/,
each checked with PRAGMA integrity_check. Run by PCAgent once a day; restore
by stopping all services (py start_all.py stop) and copying a backup over
smartlife.db.
"""

import os
import sqlite3
from datetime import datetime

import smart_timer as st

KEEP_DAYS = int(os.getenv("DB_BACKUP_KEEP", 7))


def folder():
    d = st.DATA / "backup" / "db"
    d.mkdir(parents=True, exist_ok=True)
    return d


def backup(day=None):
    """Write today's copy (overwrites a same-day copy), verify, prune.
    -> (path, ok)."""
    day = day or datetime.now()
    path = folder() / f"smartlife-{day:%Y%m%d}.db"
    tmp = path.with_suffix(".tmp")
    src = sqlite3.connect(st.DB, timeout=10)
    dst = sqlite3.connect(tmp)
    try:
        src.backup(dst)
        ok = dst.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        dst.close()
        src.close()
    os.replace(tmp, path)
    prune()
    return path, ok


def prune():
    files = sorted(folder().glob("smartlife-*.db"))
    for f in files[:-KEEP_DAYS]:
        f.unlink()


def status():
    files = sorted(folder().glob("smartlife-*.db"))
    if not files:
        return "💾 還沒有資料庫備份。"
    last = files[-1]
    when = datetime.fromtimestamp(last.stat().st_mtime).strftime("%m/%d %H:%M")
    total = sum(f.stat().st_size for f in files) / 2**20
    return (f"💾 資料庫備份 {len(files)} 份（保留 {KEEP_DAYS} 天，共 {total:.1f} MB），"
            f"最新：{last.name}（{when}）。還原：先 py start_all.py stop，"
            "再把備份複製成 smartlife.db。")


if __name__ == "__main__":
    print(backup())
    print(status())
