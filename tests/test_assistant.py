"""Offline intent tests. Run: py tests\\test_assistant.py"""
import sys
import time
import json
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import assistant as a

P = a.parse
assert a.cn_number("二十五") == 25 and a.cn_number("十") == 10
assert a.cn_number("一百") == 100 and a.cn_number("兩") == 2
assert a.cn_number("abc") is None

cases = {
    "開燈": {"intent": "light_on"},
    "幫我把燈關掉": {"intent": "light_off"},
    "燈光變藍色": {"intent": "light", "color": "blue"},
    "亮度調到百分之五十": {"intent": "brightness", "value": 50},
    "現在溫度多少？": {"intent": "weather"},
    "開始讀書二十五分鐘": {"intent": "timer", "action": "study", "minutes": 25},
    "開始讀書 10 分鐘。": {"intent": "timer", "action": "study", "minutes": 10},
    "休息一下": {"intent": "timer", "action": "break", "minutes": 5},
    "暫停計時": {"intent": "timer", "action": "pause"},
    "繼續讀書計時": {"intent": "timer", "action": "resume"},
    "音樂暫停": {"intent": "music", "action": "pause"},
    "還剩多久時間": {"intent": "timer", "action": "timer"},
    "停止計時": {"intent": "timer", "action": "stop"},
    "播放音樂": {"intent": "music", "action": "play", "value": None},
    "播放月光": {"intent": "music", "action": "play", "value": "Moonlight"},
    "放蕭邦的歌": {"intent": "music", "action": "play", "value": "Chopin"},
    "下一首": {"intent": "music", "action": "next"},
    "音樂暫停": {"intent": "music", "action": "pause"},
    "音量三十": {"intent": "music", "action": "volume", "value": 30},
    "用Spotify播放無中生有": {"intent": "spotify"},
    "新增待辦寫期末報告": {"intent": "todo_add", "title": "寫期末報告"},
    "我有什麼待辦": {"intent": "todo_list"},
    "晚安": {"intent": "sleep"},
    "幫我拍照": {"intent": "snapshot"},
    "明天天氣如何": {"intent": "forecast", "day": 1},
    "今天會不會下雨": {"intent": "forecast", "day": 0},
    "": {"intent": "empty"},
}
for text, want in cases.items():
    got = P(text)
    assert got == want, (text, got, want)
assert P("今天要吃什麼")["intent"] == "unknown"

# weather text: fresh vs stale (remote M2, not "your room")
f = Path(tempfile.mkdtemp()) / "w.json"
now = time.time()
f.write_text(json.dumps({"temperature": {"value": 25.94, "timestamp": now},
                         "co2": {"value": 459, "timestamp": now - 100}}))
t = a.weather_text(f, now)
assert "溫度25.9度" in t and "二氧化碳" not in t, t
assert "過期" in a.weather_text(f, now + 1000)
assert a.validate({"intent": "pomodoro", "rounds": 99, "minutes": 1, "demo_seconds": 30}) == {
    "intent": "pomodoro", "rounds": 8, "minutes": 5, "demo_seconds": 30}
assert a.validate({"intent": "pomodoro", "rounds": "x"}) is None
print("PASS test_assistant")
