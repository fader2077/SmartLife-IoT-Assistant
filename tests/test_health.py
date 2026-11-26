"""Offline /health formatter test (everything injected).
Run: py tests\\test_health.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "test.db", tmp
st.init_db()
import health

NET = "🌐 IoTtalk 伺服器：正常（30 ms，200）\n本機網路：正常"
BK = "💾 資料庫備份 3 份（保留 7 天，共 1.8 MB），最新：x.db（11/26 03:13）。還原：先 py start_all.py stop"
good = health.report(now=1000, svc={"bot": True, "m2": True}, sup=True, alerts=[],
                     net=NET, m2=5, defender='', disk=60, backup=BK)
assert good.startswith("🩺 系統體檢：全部正常"), good
assert "服務 2/2 執行中；自動重啟監控執行中" in good and "・本機網路：正常" in good
assert "M2 資料：5 秒前更新" in good and "磁碟 C: 已用 60%" in good and "偏滿" not in good
assert "最新：x.db（11/26 03:13）。" in good and "還原" not in good

bad = health.report(now=1000, svc={"bot": True, "m2": False}, sup=False,
                    alerts=["M2 氣象資料已 10 分鐘沒有經 IoTtalk 更新"], net=NET,
                    m2=600, defender='', disk=93, backup=BK)
assert bad.startswith("🩺 系統體檢：有需要注意的項目")
assert "服務 1/2 執行中（停止：m2）" in bad and "start_all.py 監控沒有在執行" in bad
assert "⚠️ 10 分鐘沒更新" in bad and "偏滿" in bad and "目前告警：M2 氣象資料" in bad
none = health.report(now=1, svc={}, sup=True, alerts=[], net=NET, m2=None,
                     defender='', disk=1, backup=BK)
assert "M2 資料：沒有資料" in none and "有需要注意" in none
assert health.m2_age(1000) is None                        # no weather file yet
print("test_health: PASS")
