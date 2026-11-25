"""Offline DB backup test (temp DATA dir).
Run: py tests\\test_dbbackup.py
"""
import sys
import sqlite3
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "test.db", tmp
st.init_db()
import dbbackup

assert dbbackup.status() == "💾 還沒有資料庫備份。"
st.todo_add("u", "備份測試")
path, ok = dbbackup.backup(datetime(2026, 11, 26))
assert ok and path.name == "smartlife-20261126.db"
copy = sqlite3.connect(path)
assert copy.execute("SELECT title FROM todos").fetchone()[0] == "備份測試"
copy.close()

# same day overwrites; KEEP_DAYS newest kept
for k in range(10):
    dbbackup.backup(datetime(2026, 11, 26) - timedelta(days=k))
files = sorted(p.name for p in dbbackup.folder().glob("smartlife-*.db"))
assert len(files) == dbbackup.KEEP_DAYS and files[-1] == "smartlife-20261126.db", files
assert files[0] == "smartlife-20261120.db"
assert not list(dbbackup.folder().glob("*.tmp"))
t = dbbackup.status()
assert f"備份 {dbbackup.KEEP_DAYS} 份" in t and "start_all.py stop" in t

print("test_dbbackup: PASS")
