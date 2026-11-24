"""PoseMonitor: webcam posture / presence / sedentary events through IoTtalk.

  Discord /posture_* -> smart_timer.submit(target="pose") -> TimerBridge IDF
      -> IoTtalk Join -> PoseMonitor ODF PoseControl-O -> receive_command()
  Camera thread (local inference, frames never stored or uploaded)
      -> state change -> emit(source="pose")
  PoseMonitor IDF Posture-I -> IoTtalk Join -> TimerBridge ODF TimerNotify-O
      -> Bot notify_loop -> Discord

Runs in .venv-pose (mediapipe + opencv); the main env is untouched.
Camera source: env POSE_CAMERA = index ("0") or URL (phone IP-camera stream)
or a video file path. POSE_PREVIEW=1 shows a landmark preview window.
Estimates only; not a medical assessment. Low confidence -> UNKNOWN.

Extras (ideas from desk.ai / BatesPosture, all local):
  posture score 0-100 (tilt + head drop vs calibration), sent every BEAT s as
  a silent IoTtalk event for the Dashboard trend; "too close to the screen"
  (shoulders much wider than calibrated); 20-20-20 eye-rest reminder after
  EYE_REST s of continuous presence; snooze silences reminders for N minutes.
"""

import os
import json
import time
import threading
from statistics import median

import smart_timer as st

SNAP_DIR = st.BASE / "evidence" / "snapshots"
# Upper-body + legs skeleton (MediaPipe pose landmark indices)
BONES = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24),
         (23, 24), (23, 25), (25, 27), (24, 26), (26, 28), (0, 11), (0, 12)]

TILT_MAX = 0.18        # |shoulder dy| / shoulder width
HEAD_DROP = 0.70       # head height below 70 % of calibrated baseline
MIN_VISIBILITY = 0.5
MIN_SHOULDER_WIDTH = 0.06   # fraction of frame width; below = side view
MODEL = st.BASE / "models" / os.getenv("POSE_MODEL",
                                       "pose_landmarker_lite.task")
HOLD = {"AWAY": 5.0, "PRESENT": 2.0, "POSTURE_WARNING": 3.0, "UNKNOWN": 5.0}
WARN_COOLDOWN = 60.0
CALIBRATION_SAMPLES = 10
FPS = 5
CLOSE_RATIO = 1.35     # shoulder width > 135 % of calibrated = too close
CLOSE_HOLD = 5.0
EYE_REST = int(os.getenv("POSE_EYE_REST", 1200))   # 20-20-20; 0 = off
BEAT = 30              # seconds between score heartbeats


def classify(lms, baseline=None):
    """lms: 33 pose landmarks (x, y, visibility) or None -> (status, metrics)."""
    if not lms:
        return "AWAY", {}
    nose, ls, rs = lms[0], lms[11], lms[12]
    if min(nose.visibility, ls.visibility, rs.visibility) < MIN_VISIBILITY:
        return "UNKNOWN", {}

    width = abs(ls.x - rs.x)
    if width < MIN_SHOULDER_WIDTH:
        # side view: shoulders overlap, tilt/head ratios are meaningless
        return "UNKNOWN", {"reason": "side_view"}
    tilt = abs(ls.y - rs.y) / width
    head = ((ls.y + rs.y) / 2 - nose.y) / width   # nose height above shoulders
    metrics = {"tilt": round(tilt, 3), "head": round(head, 3),
               "width": round(width, 3)}

    if tilt > TILT_MAX or (baseline and head < baseline * HEAD_DROP):
        return "POSTURE_WARNING", metrics
    return "PRESENT", metrics


def score(metrics, baseline=None):
    """0-100 posture score; each rule reaches 50 penalty at its warning
    threshold, so < 50 means a warning-level posture. None if unmeasured."""
    if "tilt" not in metrics:
        return None
    pen = min(50.0, metrics["tilt"] / TILT_MAX * 50)
    if baseline:
        drop = max(0.0, 1 - metrics["head"] / baseline)
        pen += min(50.0, drop / (1 - HEAD_DROP) * 50)
    return max(0, round(100 - pen))


class Monitor:
    """Debounced state machine. update() returns texts to send (pure, testable)."""

    def __init__(self, sedentary_seconds=1800):
        self.sedentary_seconds = sedentary_seconds
        self.state = "UNKNOWN"
        self.candidate, self.cand_since = None, 0.0
        self.present_since = None
        self.sedentary_sent = False
        self.last_warn = -1e9
        self.samples, self.baseline = [], None
        self.widths, self.width_base = [], None
        self.metrics = {}
        self.close_since, self.last_close = None, -1e9
        self.eye_since = None
        self.snooze_until = 0.0
        self.scores, self.last_beat = [], 0.0

    def quiet(self, now):
        return now < self.snooze_until

    def beat(self, now):
        """Average score since the last heartbeat, every BEAT s (or None)."""
        if now - self.last_beat < BEAT or not self.scores:
            return None
        avg = round(sum(self.scores) / len(self.scores))
        self.scores, self.last_beat = [], now
        return avg

    def update(self, status, metrics, now):
        out = []
        self.metrics = metrics
        if status == "PRESENT" and self.baseline is None:
            self.samples.append(metrics["head"])
            self.widths.append(metrics["width"])
            if len(self.samples) >= CALIBRATION_SAMPLES:
                self.baseline = median(self.samples)
                self.width_base = median(self.widths)
                out.append("📐 姿態校準完成（以目前坐姿為正常姿勢）")
        sc = score(metrics, self.baseline) if self.baseline else None
        if sc is not None:
            self.scores.append(sc)
        quiet = self.quiet(now)

        # too close to the screen (debounced, same cooldown as warnings)
        close = bool(self.width_base and metrics.get("width", 0)
                     > self.width_base * CLOSE_RATIO)
        self.close_since = (self.close_since or now) if close else None
        if close and now - self.close_since >= CLOSE_HOLD and not quiet \
                and now - self.last_close >= WARN_COOLDOWN:
            self.last_close = now
            out.append("📏 距離提醒：離螢幕太近了，請往後坐一點")

        if status != self.candidate:
            self.candidate, self.cand_since = status, now
        if status != self.state and now - self.cand_since >= HOLD[status]:
            prev, self.state = self.state, status
            if status == "AWAY":
                out.append("🚶 偵測到離席")
                self.present_since, self.sedentary_sent = None, False
            elif prev == "AWAY" and status in ("PRESENT", "POSTURE_WARNING"):
                out.append("🪑 偵測到回座")
            if status == "POSTURE_WARNING" and not quiet and \
                    now - self.last_warn >= WARN_COOLDOWN:
                self.last_warn = now
                out.append("⚠️ 姿勢提醒：肩膀傾斜或頭部前傾，請調整坐姿"
                           f"（{metrics}）")

        if self.state in ("PRESENT", "POSTURE_WARNING"):
            self.present_since = self.present_since or now
            self.eye_since = self.eye_since or now
            if not self.sedentary_sent and not quiet and \
                    now - self.present_since >= self.sedentary_seconds:
                self.sedentary_sent = True
                out.append(f"🧍 久坐提醒：已連續在座 "
                           f"{int(now - self.present_since)} 秒，起來動一動！")
            if EYE_REST and now - self.eye_since >= EYE_REST:
                self.eye_since = now
                if not quiet:
                    out.append("👀 護眼提醒（20-20-20）：看 6 公尺外的地方 20 秒")
        else:
            self.eye_since = None
        return out

    def describe(self):
        name = {"PRESENT": "在座", "AWAY": "離席", "UNKNOWN": "無法判斷（低信心）",
                "POSTURE_WARNING": "姿勢異常（估計）"}[self.state]
        now = time.time()
        sat = int(now - self.present_since) if self.present_since else 0
        sc = score(self.metrics, self.baseline) if self.baseline else None
        snooze = (f"，提醒暫停到 {time.strftime('%H:%M', time.localtime(self.snooze_until))}"
                  if self.quiet(now) else "")
        return (f"姿態狀態：{name}，姿勢分數 {sc if sc is not None else '--'}，"
                f"連續在座 {sat} 秒，久坐門檻 {self.sedentary_seconds} 秒，校準 "
                f"{'完成' if self.baseline else '未完成'}{snooze}，{self.metrics}")


# =================================
# Camera worker (PoseMonitor DA process only)
# =================================

worker = {"thread": None, "stop": None, "monitor": Monitor(), "rid": None,
          "last": None}   # last = (frame, landmarks), memory only


def annotate(frame, lms, label):
    import cv2
    out = frame.copy()
    h, w = out.shape[:2]
    pt = lambda p: (int(p.x * w), int(p.y * h))
    for a, b in BONES if lms else []:
        if min(lms[a].visibility, lms[b].visibility) >= MIN_VISIBILITY:
            cv2.line(out, pt(lms[a]), pt(lms[b]), (0, 255, 255), 2)
    for p in lms or []:
        if p.visibility >= MIN_VISIBILITY:
            cv2.circle(out, pt(p), 4, (0, 255, 0), -1)
    cv2.putText(out, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                (0, 0, 255), 2)
    return out


def snapshot():
    """Save raw + skeleton images on explicit request. Returns (text, files)."""
    import cv2
    last = worker["last"] if worker["thread"] and \
        worker["thread"].is_alive() else None
    if last is None:                       # not monitoring: one-shot capture
        cap = open_camera()
        if cap is None:
            return "📷 無法開啟攝影機，無法拍照。", []
        try:
            for _ in range(5):             # let exposure settle
                ok, frame = cap.read()
        finally:
            cap.release()
        if not ok:
            return "📷 攝影機讀取失敗。", []
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
        with vision.PoseLandmarker.create_from_options(
                vision.PoseLandmarkerOptions(
                    base_options=BaseOptions(model_asset_path=str(MODEL)))) as lm:
            res = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB,
                                     data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
        last = (frame, res.pose_landmarks[0] if res.pose_landmarks else None)

    frame, lms = last
    status, metrics = classify(lms, worker["monitor"].baseline)
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    raw, skel = SNAP_DIR / f"{stamp}_raw.jpg", SNAP_DIR / f"{stamp}_pose.jpg"
    cv2.imwrite(str(raw), frame)
    cv2.imwrite(str(skel), annotate(frame, lms, status))
    return (f"📸 姿態快照：{status} {metrics}（原圖＋骨架圖，存於本機 "
            f"evidence\\snapshots）", [str(raw), str(skel)])


def camera_source(choice=None):
    """'phone' -> the phone page's MJPEG relay on the local dashboard;
    otherwise POSE_CAMERA (index, URL or file)."""
    if choice == "phone":
        from dotenv import load_dotenv
        load_dotenv(st.BASE / ".env")
        return ("http://127.0.0.1:5000/api/phone/mjpeg?token="
                + os.getenv("PHONE_TOKEN", ""))
    return os.getenv("POSE_CAMERA", "0")


def open_camera(choice=None):
    import cv2
    src = camera_source(choice)
    cap = cv2.VideoCapture(int(src)) if src.isdigit() else cv2.VideoCapture(src)
    if not cap.isOpened() or not cap.read()[0]:
        cap.release()
        return None
    return cap


def run(cap, stop, monitor, rid):
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    landmarker = vision.PoseLandmarker.create_from_options(
        vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL)),
            running_mode=vision.RunningMode.VIDEO))
    preview = os.getenv("POSE_PREVIEW") == "1"
    start = time.monotonic()
    try:
        while not stop.is_set():
            ok, frame = cap.read()
            if not ok:
                texts = ["📷 攝影機讀取失敗，姿態監測已停止"]
                stop.set()
            else:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = landmarker.detect_for_video(
                    mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb),
                    int((time.monotonic() - start) * 1000))
                lms = result.pose_landmarks[0] if result.pose_landmarks else None
                worker["last"] = (frame, lms)
                status, metrics = classify(lms, monitor.baseline)
                now = time.time()
                texts = monitor.update(status, metrics, now)
                avg = monitor.beat(now)
                if avg is not None:   # silent heartbeat: Dashboard trend only
                    with st.database() as db:
                        st.emit(db, rid, "", source="pose", kind="pose_score",
                                score=avg, state=monitor.state)
                if preview:
                    h, w = frame.shape[:2]
                    for p in lms or []:
                        cv2.circle(frame, (int(p.x * w), int(p.y * h)), 3,
                                   (0, 255, 0), -1)
                    cv2.putText(frame, monitor.state, (10, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                    cv2.imshow("SmartLife PoseMonitor", frame)
                    cv2.waitKey(1)
            if texts:
                with st.database() as db:
                    for t in texts:
                        kind = ("sedentary" if "久坐" in t else
                                "posture_warning" if "姿勢提醒" in t else
                                "away" if "離席" in t else
                                "back" if "回座" in t else
                                "too_close" if "距離提醒" in t else
                                "eye_rest" if "護眼" in t else None)
                        st.emit(db, rid, t, source="pose", kind=kind)
                print("[Pose]", texts, flush=True)
            time.sleep(1 / FPS)
    finally:
        worker["last"] = None  # drop the in-memory frame
        landmarker.close()
        cap.release()          # free the camera on every exit path
        if preview:
            cv2.destroyAllWindows()


def execute(action, value, rid):
    w = worker
    running = w["thread"] is not None and w["thread"].is_alive()
    if action == "start":
        if running:
            return "姿態監測已在執行中。"
        cap = open_camera(value)
        if cap is None:
            where = ("手機鏡頭（請先在手機頁面開啟鏡頭）" if value == "phone"
                     else f"POSE_CAMERA={os.getenv('POSE_CAMERA', '0')}")
            return f"📷 無法開啟攝影機（{where}），姿態監測未啟動。"
        old = w["monitor"]
        w["monitor"] = Monitor(old.sedentary_seconds)
        w["monitor"].snooze_until = old.snooze_until   # snooze survives restart
        w["stop"], w["rid"] = threading.Event(), rid
        w["thread"] = threading.Thread(
            target=run, args=(cap, w["stop"], w["monitor"], rid), daemon=True)
        w["thread"].start()
        return "姿態監測已啟動，請保持正常坐姿約 3 秒以完成校準。"
    if action == "stop":
        if not running:
            return "姿態監測未在執行。"
        w["stop"].set()
        w["thread"].join(timeout=5)
        return "姿態監測已停止，攝影機已釋放。"
    if action == "sedentary":
        w["monitor"].sedentary_seconds = int(value)
        return f"久坐提醒門檻已設為 {int(value)} 秒。"
    if action == "snooze":
        minutes = max(0, min(240, int(value or 0)))
        w["monitor"].snooze_until = time.time() + minutes * 60
        return (f"姿態提醒暫停 {minutes} 分鐘（仍會偵測離席與回座）。"
                if minutes else "姿態提醒已恢復。")
    if action == "status":
        return (w["monitor"].describe() if running
                else "姿態監測未在執行。")
    return f"不支援的姿態指令：{action}"


def receive_command(data):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, data, "pose")
        if not cmd:
            return
    # camera open / thread join may take seconds: run outside the DB lock
    files = None
    try:
        if cmd["action"] == "snapshot":
            text, files = snapshot()
        else:
            text = execute(cmd["action"], cmd.get("value"), cmd["id"])
    except Exception as e:
        text = f"姿態監測執行失敗：{e!r}"
    with st.database() as db:
        st.emit(db, cmd["id"], text, ack=True, source="pose", files=files)
    print("[Pose Command]", cmd["action"], "->", text, flush=True)


# =================================
# Discord Slash Commands (main bot env: no mediapipe import here)
# =================================

def register_pose(bot):
    import asyncio
    from typing import Literal
    import discord
    from discord import app_commands

    async def send(i, action, **extra):
        await asyncio.to_thread(st.submit, action, i.channel_id,
                                target="pose", **extra)
        await i.response.send_message(
            "已送出命令至 IoTtalk，等待 PoseMonitor 回應…", ephemeral=True)

    @bot.tree.command(name="posture_start",
                      description="啟動姿態監測（webcam 電腦鏡頭／phone 手機鏡頭）")
    async def posture_start(i: discord.Interaction,
                            camera: Literal["webcam", "phone"] = "webcam"):
        await send(i, "start", value=None if camera == "webcam" else "phone")

    @bot.tree.command(name="posture_stop", description="停止姿態監測並釋放攝影機")
    async def posture_stop(i: discord.Interaction):
        await send(i, "stop")

    @bot.tree.command(name="posture", description="查詢目前姿態狀態（由監測器回報）")
    async def posture(i: discord.Interaction):
        await send(i, "status")

    @bot.tree.command(name="posture_snapshot",
                      description="拍照：原圖＋姿態骨架圖（只在下指令時拍攝）")
    async def posture_snapshot(i: discord.Interaction):
        await send(i, "snapshot")

    @bot.tree.command(name="posture_snooze",
                      description="暫停姿勢／距離／久坐／護眼提醒（分鐘，0 = 恢復）")
    async def posture_snooze(i: discord.Interaction,
                             minutes: app_commands.Range[int, 0, 240] = 30):
        await send(i, "snooze", value=minutes)

    @bot.tree.command(name="sedentary", description="設定久坐提醒門檻（秒，Demo 可用 30）")
    async def sedentary(i: discord.Interaction,
                        seconds: app_commands.Range[int, 10, 7200]):
        await send(i, "sedentary", value=seconds)
