"""Offline PoseMonitor test. Run with the pose venv:
    .venv-pose\\Scripts\\python.exe tests\\test_pose.py
Synthetic landmarks for the rules; a generated (person-free) video file for
the real MediaPipe + camera-release path. No real camera needed.
"""
import os
import sys
import json
import time
import tempfile
from types import SimpleNamespace as P
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st
import pose

st.DB = Path(tempfile.mkdtemp()) / "test.db"
st.init_db()


def body(nose_y=0.3, ly=0.5, ry=0.5, vis=0.9):
    lms = [P(x=0.5, y=0.9, visibility=vis) for _ in range(33)]
    lms[0] = P(x=0.5, y=nose_y, visibility=vis)
    lms[11] = P(x=0.6, y=ly, visibility=vis)
    lms[12] = P(x=0.4, y=ry, visibility=vis)
    return lms


# --- rules
assert pose.classify(None)[0] == "AWAY"
assert pose.classify(body(vis=0.2))[0] == "UNKNOWN"
s, m = pose.classify(body())
assert s == "PRESENT" and m["head"] == 1.0, (s, m)
assert pose.classify(body(ly=0.55))[0] == "POSTURE_WARNING"          # tilt 0.25
assert pose.classify(body(nose_y=0.45), baseline=1.0)[0] == "POSTURE_WARNING"
assert pose.classify(body(nose_y=0.45))[0] == "PRESENT"              # no baseline

# --- state machine (debounce, calibration, away/back, warning, sedentary)
mon = pose.Monitor(sedentary_seconds=30)
t, texts = 0.0, []


def feed(lms, seconds):
    global t
    for _ in range(int(seconds * 5)):
        t += 0.2
        texts.extend(mon.update(*pose.classify(lms, mon.baseline), t))


feed(body(), 3)
assert mon.state == "PRESENT" and mon.baseline == 1.0
assert any("校準完成" in x for x in texts)
feed(None, 3)
assert mon.state == "PRESENT", "AWAY must be debounced (5 s)"
feed(None, 3)
assert mon.state == "AWAY" and any("離席" in x for x in texts)
feed(body(), 3)
assert any("回座" in x for x in texts)
feed(body(nose_y=0.45), 4)
assert mon.state == "POSTURE_WARNING" and any("姿勢提醒" in x for x in texts)
texts.clear()
feed(body(), 30)
assert any("久坐提醒" in x for x in texts), texts
assert sum("久坐" in x for x in texts) == 1, "sedentary notice once"

# --- score, too close, 20-20-20, snooze, heartbeat
m = pose.classify(body())[1]
assert pose.score(m, 1.0) == 100 and pose.score({}, 1.0) is None
assert pose.score(pose.classify(body(ly=0.55))[1], 1.0) <= 50    # tilt warning
assert pose.score(pose.classify(body(nose_y=0.45))[1], 1.0) <= 50  # head drop


def wide(f=1.5):          # shoulders f times wider = leaning toward the camera
    lms = body()
    lms[11] = P(x=0.5 + 0.1 * f, y=0.5, visibility=0.9)
    lms[12] = P(x=0.5 - 0.1 * f, y=0.5, visibility=0.9)
    lms[0] = P(x=0.5, y=0.5 - 0.2 * f, visibility=0.9)
    return lms


pose.EYE_REST = 20
mon = pose.Monitor(sedentary_seconds=10_000)
t, texts = 0.0, []
feed(body(), 3)
assert mon.width_base == 0.2
feed(wide(), 7)
assert sum("距離提醒" in x for x in texts) == 1, texts
feed(body(), 20)
assert any("護眼提醒" in x for x in texts), texts
assert mon.beat(t + 1) is not None and mon.beat(t + 2) is None  # once per BEAT
mon.snooze_until = t + 1000
texts.clear()
feed(body(ly=0.55), 25)
feed(wide(), 70)
assert not any("姿勢提醒" in x or "距離" in x or "護眼" in x for x in texts), texts
pose.EYE_REST = 0

# --- head direction: turned away / looking down (ears 7, 8)
def face(yaw=0.0, pitch=0.1, ear_vis=0.9):
    lms = body()
    lms[7] = P(x=0.55, y=0.3 - 0.1 * pitch, visibility=ear_vis)
    lms[8] = P(x=0.45, y=0.3 - 0.1 * pitch, visibility=ear_vis)
    lms[0] = P(x=0.5 + 0.1 * yaw, y=0.3, visibility=0.9)
    return lms


m = pose.classify(face(yaw=0.6))[1]
assert m["yaw"] == 0.6 and abs(m["pitch"] - 0.1) < 1e-6, m
assert "yaw" not in pose.head_pose(face(ear_vis=0.1))          # no ears
mon = pose.Monitor(sedentary_seconds=10_000)
t, texts = 0.0, []
feed(face(), 3)
assert abs(mon.pitch_base - 0.1) < 1e-6
feed(face(yaw=0.6), 5)
assert not any("視線提醒" in x for x in texts), "needs LOOK_HOLD s"
feed(face(yaw=0.6), 5)
assert sum("視線提醒" in x for x in texts) == 1, texts
feed(face(pitch=0.6), 10)
assert sum("低頭提醒" in x for x in texts) == 1, texts
feed(face(yaw=0.6), 20)
assert sum("視線提醒" in x for x in texts) == 1, "cooldown"
feed(None, 10)                                  # away: no look reminders
texts.clear()
feed(face(yaw=0.6), 1)
assert not any("視線" in x for x in texts)

# --- real MediaPipe on a person-free video file, via the command path
import cv2
import numpy as np
video = str(Path(tempfile.mkdtemp()) / "empty.avi")
vw = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"MJPG"), 5, (320, 240))
for _ in range(60):
    vw.write(np.zeros((240, 320, 3), np.uint8))
vw.release()
os.environ["POSE_CAMERA"] = video


def command(action, **extra):
    st.submit(action, 1, target="pose", **extra)
    pose.receive_command([st.next_command()])
    while True:                                 # skip worker events, return ack
        ev = st.next_event("pose")
        st.receive_event([ev])
        if json.loads(ev)["ack"]:
            return json.loads(ev)["text"]


assert "已設為 20 秒" in command("sedentary", value=20)
assert "已啟動" in command("start"), "video source should open"
time.sleep(8)                                   # 12 frames -> AWAY after 5 s
assert pose.worker["monitor"].state == "AWAY", pose.worker["monitor"].state
assert "離席" in command("status")
assert "已停止" in command("stop")
assert not pose.worker["thread"].is_alive(), "camera thread must exit"

pose.SNAP_DIR = Path(tempfile.mkdtemp())       # one-shot snapshot from video
assert "姿態快照 #1：AWAY" in command("snapshot")
snaps = sorted(p.name for p in pose.SNAP_DIR.iterdir())
assert len(snaps) == 2 and snaps[0].endswith("_pose.jpg") and \
    snaps[1].endswith("_raw.jpg"), snaps
with st.database() as db:                       # same photo kept in SQLite
    row = db.execute("SELECT * FROM pose_photos").fetchall()
assert len(row) == 1 and row[0]["status"] == "AWAY" and row[0]["source"] == "file", dict(row[0])
assert row[0]["raw"][:2] == b"\xff\xd8" and row[0]["pose"][:2] == b"\xff\xd8"   # JPEG
assert row[0]["raw"] == (pose.SNAP_DIR / snaps[1]).read_bytes()

os.environ["POSE_CAMERA"] = "9"                 # no such camera
assert "無法開啟攝影機" in command("start")

print("PASS test_pose")
