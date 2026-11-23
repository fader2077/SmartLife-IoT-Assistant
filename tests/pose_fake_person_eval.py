"""Pose pipeline on openly licensed photos (no real user on camera).
Run: .venv-pose\\Scripts\\python.exe tests\\pose_fake_person_eval.py
Outputs annotated images to evidence\\pose_tests\\ and prints the monitor
event sequence produced from a video assembled from the photos.
Photos and licenses: downloads\\people\\LICENSES.md
"""
import os
import sys
import json
import time
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import smart_timer as st

st.DB = Path(tempfile.mkdtemp()) / "test.db"
st.init_db()
import pose
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

PEOPLE = ROOT / "downloads" / "people"
OUT = ROOT / "evidence" / "pose_tests"
OUT.mkdir(parents=True, exist_ok=True)

# 1) single photos: detection + classification + skeleton image
opts = vision.PoseLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=str(pose.MODEL)))
with vision.PoseLandmarker.create_from_options(opts) as lm:
    for f in sorted(PEOPLE.glob("*.jpg")):
        img = cv2.imread(str(f))
        res = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB,
                                 data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
        l = res.pose_landmarks[0] if res.pose_landmarks else None
        status, metrics = pose.classify(l)
        cv2.imwrite(str(OUT / f"{f.stem}_pose.jpg"), pose.annotate(img, l, status))
        print(f"{f.name}: landmarks={len(l) if l else 0} status={status} {metrics}")

# 2) video assembled from photos -> real monitor loop via the command path
size = (640, 480)
frames = []
def hold(path, seconds, tilt=0):
    img = cv2.resize(cv2.imread(str(path)), size) if path else \
        np.full((size[1], size[0], 3), 40, np.uint8)        # empty room
    if tilt:                                                # lean sideways
        m = cv2.getRotationMatrix2D((size[0] / 2, size[1] / 2), tilt, 1.0)
        img = cv2.warpAffine(img, m, size, borderMode=cv2.BORDER_REPLICATE)
    frames.extend([img] * int(seconds * pose.FPS))

SUBJECT = PEOPLE / "pd_frontal_portrait.jpg"   # public-domain frontal photo
hold(SUBJECT, 8)            # sit -> calibrate -> present
hold(None, 8)               # leave -> AWAY after 5 s
hold(SUBJECT, 14)           # come back -> sedentary after 10 s
hold(SUBJECT, 6, tilt=20)   # lean -> posture warning
video = str(Path(tempfile.mkdtemp()) / "fake_person.avi")
vw = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"MJPG"), pose.FPS, size)
for fr in frames:
    vw.write(fr)
vw.release()
os.environ["POSE_CAMERA"] = video


def command(action, **extra):
    """Deliver one command and consume its ack (as TimerBridge would)."""
    st.submit(action, 1, target="pose", **extra)
    pose.receive_command([st.next_command()])
    for _ in range(200):
        ev = st.next_event("pose")
        if not ev:
            return
        st.receive_event([ev])
        if json.loads(ev)["ack"]:
            return json.loads(ev)["text"]


command("sedentary", value=10)
reply = command("start")
if pose.worker["thread"] is None:
    print("start failed:", reply)
    sys.exit(1)
pose.worker["thread"].join(timeout=len(frames) / pose.FPS + 30)
command("stop")
with st.database() as db:
    events = [json.loads(b)["text"].split("（")[0] for (b,) in db.execute(
        "SELECT body FROM timer_events WHERE source = 'pose' AND "
        "json_extract(body, '$.ack') = 0 ORDER BY rowid")]
print("events:", events)
need = ["校準完成", "離席", "回座", "久坐", "姿勢提醒"]
missing = [k for k in need if not any(k in e for e in events)]
print("PASS pose_fake_person" if not missing else f"MISSING {missing}")
