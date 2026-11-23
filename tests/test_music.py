"""Offline test of the MusicPlayer path (real pygame playback, IoTtalk simulated).
Run: py tests\\test_music.py   (plays ~3 s of demo audio)
"""
import sys
import json
import time
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st
import music

st.DB = Path(tempfile.mkdtemp()) / "test.db"
st.init_db()
assert music.playlist(), "run tools\\make_demo_music.py first"


def roundtrip(action, **extra):
    st.submit(action, 1, target="music", **extra)
    body = st.next_command()
    st.receive_command([body])      # SmartTimer must ignore music commands
    music.receive_command([body])   # MusicPlayer ODF
    ev = st.next_event("music")     # MusicPlayer IDF
    assert ev and st.next_event("timer") is None
    st.receive_event([ev])          # TimerBridge ODF
    assert st.next_command() is None, "command must be acknowledged"
    rows = st.pending_events()
    for r in rows:
        st.mark_notified(r["id"])
    return json.loads(rows[-1]["body"])["text"]


t = roundtrip("play", value=2)
assert "播放中" in t and "02_demo_break" in t, t
time.sleep(1.5)
assert music.mixer().music.get_busy()
assert "已暫停" in roundtrip("pause")
assert "播放中" in roundtrip("resume")
assert "音量 20%" in roundtrip("volume", value=20)
assert "03_demo_calm" in roundtrip("next")
assert "02_demo_break" in roundtrip("previous")
assert "已停止" in roundtrip("stop")
assert f"1–{len(music.playlist())}" in roundtrip("play", value=99)
assert "不支援" in roundtrip("dance")

# a timer command is not consumed by the music player
rid = st.submit("timer", 1)
music.receive_command([st.next_command()])
with st.database() as db:
    assert db.execute("SELECT processed FROM timer_commands WHERE id=?",
                      (rid,)).fetchone()[0] == 0

print("PASS test_music")
