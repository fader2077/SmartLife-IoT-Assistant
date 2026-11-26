"""Desktop-pet status line (pure function; tkinter is imported but no window
is created). Run: py tests\\test_pet.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    import desktop_pet as pet
except ImportError as e:                 # headless image without tkinter / PIL
    print("test_pet: SKIP", e)
    sys.exit(0)

assert pet.status_line(None) == ""
assert pet.status_line({"timer": {"mode": "study", "remaining": 754}}) == "專注 12:34"
s = pet.status_line({"timer": {"mode": "break", "remaining": 65, "paused": True},
                     "pomodoro": {"k": 2, "n": 4}, "pose_score": 85})
assert s == "🍅2/4 休息 01:05（暫停）　姿勢 85", s
assert pet.status_line({"pose_score": 70, "pomodoro": {"k": 1, "n": 4}}) == "姿勢 70"
# subtitles: one short line, no technical tails
sub = pet.subtitle
assert sub("🌐 網路：下載 80 KB/s、上傳 10 KB/s（最近 5 秒）。連線最多：msedge 72") == "🌐 網路：下載 80 KB/s、上傳 10 KB/s"
assert sub("🎬 休息模式：Bulb → SmartTimer\n第二行") == "🎬 休息模式：Bulb → SmartTimer"
assert len(sub("字" * 80)) == 40 and sub("字" * 80).endswith("…")
assert sub("") == ""
assert sub("✨ 獅子座 今日運勢（科技紫微網官方）：https://astro.click108.com.tw/daily_4.php") == "✨ 獅子座 今日運勢"
print("test_pet: PASS")
