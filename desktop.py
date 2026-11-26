"""Desktop Controller (Windows), run inside PCAgent behind IoTtalk.

  media     Windows media sessions (GlobalSystemMediaTransportControls, the
            same API as the volume flyout): play / pause / next / previous /
            status of Spotify running in the background. No Spotify Web API,
            no simulated keys; Spotify itself is unchanged.
  volume    system master volume (pycaw / Core Audio): status, 0-100, mute
  notify    Windows toast notification (replaces the retired TTS speaker)
  launch    start a program from the PC_LAUNCH allowlist only
  snapshot  PNG of a window right before SmartLife closes it (PrintWindow),
            kept locally in closed_snapshots/ (last SNAP_KEEP), never uploaded
"""

import asyncio
import ctypes
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SNAP_DIR = ROOT / "closed_snapshots"
SNAP_KEEP = 50
TEST_MEDIA = "smartlife-test-audio"
# name: what os.startfile opens (exe on PATH, URI or path); env JSON overrides
LAUNCH = json.loads(os.getenv("PC_LAUNCH", "{}")) or {
    "spotify": "spotify:", "notepad": "notepad.exe", "calculator": "calc.exe",
    "explorer": "explorer.exe", "vscode": "vscode:", "edge": "microsoft-edge:",
    "taskmgr": "taskmgr.exe", "terminal": "wt.exe"}
STATUS = {0: "已關閉", 1: "已開啟", 2: "切換中", 3: "已停止", 4: "播放中", 5: "已暫停"}


# ---------- media (Spotify in the background) ----------

def pick(sessions, app):
    """sessions = [(app id, title)] -> index of the target, or None.
    app "spotify" matches the app id; "test" matches only the test media."""
    for i, (aid, title) in enumerate(sessions):
        if app == "test" and TEST_MEDIA in (title or ""):
            return i
        if app != "test" and app in (aid or "").lower():
            return i
    return None


async def _media(action, app):
    from winrt.windows.media.control import \
        GlobalSystemMediaTransportControlsSessionManager as M
    m = await M.request_async()
    sessions = list(m.get_sessions())
    meta = []
    for s in sessions:
        try:
            p = await s.try_get_media_properties_async()
            meta.append((s.source_app_user_model_id, p.title, p.artist))
        except Exception:
            meta.append((s.source_app_user_model_id, "", ""))
    i = pick([(a, t) for a, t, _ in meta], app)
    if i is None:
        return None
    s = sessions[i]
    call = {"play": s.try_play_async, "pause": s.try_pause_async,
            "toggle": s.try_toggle_play_pause_async,
            "next": s.try_skip_next_async,
            "previous": s.try_skip_previous_async}.get(action)
    ok = await call() if call else True
    if call:
        await asyncio.sleep(0.8)
    _, title, artist = meta[i]
    if action in ("next", "previous"):
        try:
            p = await s.try_get_media_properties_async()
            title, artist = p.title, p.artist
        except Exception:
            pass
    return {"ok": bool(ok), "status": int(s.get_playback_info().playback_status),
            "title": title, "artist": artist}


def media(value):
    action, _, app = str(value or "status").partition(":")
    app = app or "spotify"
    if action not in ("status", "play", "pause", "toggle", "next", "previous"):
        return "媒體指令：status、play、pause、toggle、next、previous。"
    r = asyncio.run(_media(action, app))
    name = "測試音訊" if app == "test" else app.capitalize()
    if r is None:
        return (f"🎵 找不到 {name} 的播放工作階段（{name} 沒開或還沒播放過）。"
                + ("可以用 /pc_open spotify 開啟。" if app == "spotify" else ""))
    song = " - ".join(x for x in (r["artist"], r["title"]) if x) or "未知曲目"
    head = {"status": "", "play": "▶️ 已播放：", "pause": "⏸️ 已暫停：",
            "toggle": "⏯️ 已切換：", "next": "⏭️ 下一首：",
            "previous": "⏮️ 上一首："}[action]
    return (f"🎵 {name}：{head}{song}（{STATUS.get(r['status'], r['status'])}）"
            + ("" if r["ok"] else "；這個 App 拒絕了這個動作。"))


# ---------- system volume ----------

def _endpoint():
    from pycaw.pycaw import AudioUtilities
    return AudioUtilities.GetSpeakers().EndpointVolume


def volume(value):
    v = _endpoint()
    value = str(value or "status")
    if value == "mute":
        v.SetMute(1, None)
    elif value == "unmute":
        v.SetMute(0, None)
    elif value.isdigit():
        v.SetMasterVolumeLevelScalar(max(0, min(100, int(value))) / 100, None)
    elif value != "status":
        return "音量：status、0–100、mute、unmute。"
    level = round(v.GetMasterVolumeLevelScalar() * 100)
    return f"🔊 系統音量 {level}%" + ("（靜音）" if v.GetMute() else "") + "。"


# ---------- toast ----------

TOAST_PS = r"""
$t = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$n = $x.GetElementsByTagName('text')
[void]$n.Item(0).AppendChild($x.CreateTextNode($env:SL_TITLE))
[void]$n.Item(1).AppendChild($x.CreateTextNode($env:SL_TEXT))
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($x))
"""


def notify(text, title="SmartLife"):
    """Text goes through environment variables, never into the script."""
    env = dict(os.environ, SL_TITLE=title[:60], SL_TEXT=str(text)[:250])
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                        TOAST_PS], env=env, capture_output=True, timeout=20,
                       creationflags=0x08000000)          # CREATE_NO_WINDOW
    return r.returncode == 0


# ---------- allowlisted launcher ----------

def launch(name):
    name = str(name or "").strip().lower()
    if name not in LAUNCH:
        return ("只能開啟允許清單內的程式：" + "、".join(LAUNCH) +
                "（.env 的 PC_LAUNCH 可修改）。")
    os.startfile(LAUNCH[name])
    return f"🚀 已開啟 {name}。"


# ---------- snapshot before closing ----------

def snapshot(hwnd, label):
    """Save the window's own pixels (PrintWindow) -> Path, or None."""
    from PIL import Image
    u, g = ctypes.windll.user32, ctypes.windll.gdi32

    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long),
                    ("r", ctypes.c_long), ("b", ctypes.c_long)]
    r = RECT()
    h = ctypes.c_void_p(hwnd)
    if not u.GetWindowRect(h, ctypes.byref(r)) or u.IsIconic(h):
        return None
    w, ht = r.r - r.l, r.b - r.t
    if w <= 0 or ht <= 0:
        return None
    wdc = u.GetWindowDC(h)
    mdc = g.CreateCompatibleDC(wdc)
    bmp = g.CreateCompatibleBitmap(wdc, w, ht)
    g.SelectObject(mdc, bmp)
    try:
        u.PrintWindow(h, mdc, 2)                    # PW_RENDERFULLCONTENT

        class BMI(ctypes.Structure):
            _fields_ = [("size", ctypes.c_uint32), ("w", ctypes.c_int32),
                        ("h", ctypes.c_int32), ("planes", ctypes.c_uint16),
                        ("bits", ctypes.c_uint16), ("comp", ctypes.c_uint32),
                        ("rest", ctypes.c_uint32 * 5)]
        bmi = BMI(ctypes.sizeof(BMI), w, -ht, 1, 32, 0)
        buf = ctypes.create_string_buffer(w * ht * 4)
        g.GetDIBits(mdc, bmp, 0, ht, buf, ctypes.byref(bmi), 0)
        img = Image.frombuffer("RGB", (w, ht), buf, "raw", "BGRX", 0, 1)
    finally:
        g.DeleteObject(bmp)
        g.DeleteDC(mdc)
        u.ReleaseDC(h, wdc)
    SNAP_DIR.mkdir(exist_ok=True)
    safe = "".join(c for c in label if c.isalnum() or c in "._-")[:40] or "window"
    path = SNAP_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}_{safe}_{hwnd}.png"
    img.save(path)
    for old in sorted(SNAP_DIR.glob("*.png"))[:-SNAP_KEEP]:
        old.unlink(missing_ok=True)
    return path


def execute(action, value):
    if action == "media":
        return media(value)
    if action == "volume":
        return volume(value)
    if action == "notify":
        notify(str(value or ""))
        return ""                                   # silent ack
    if action == "open":
        return launch(value)
    return f"不支援的桌面指令：{action}"


ACTIONS = {"media", "volume", "notify", "open"}
