"""SceneController: SmartScene life scenes and Workspace Manager as an IoTtalk device.

  Discord /scene /workspace or Dashboard -> smart_timer.submit(target="scene")
      -> TimerBridge IDF TimerCommand-I -> IoTtalk Join
      -> SceneController ODF SceneCommand-O -> receive_command()
  A scene runs local Windows steps here (volume, focus windows, media,
  allowlisted apps, window layout) and sends the other devices' steps through
  IoTtalk again (SmartTimer, Bulb colour via the result event, PCAgent toast).
  SceneController IDF SceneResult-I -> IoTtalk Join -> TimerBridge ODF
      TimerNotify-O -> Bot -> Discord / Dashboard (+ Bulb colour)

"<scene>:dry" lists the steps without doing anything (tests, previews).
Workspaces only start allowlisted programs and move / resize windows; they
never close anything. "test" workspace only touches smartlife-test windows.
"""
import ctypes
import os
import time

import smart_timer as st

ACTIONS = {"scene", "workspace", "scenes"}

# name: (label, bulb rgb or "off", steps); steps: (kind, value)
SCENES = {
    "study": ("讀書模式", [0, 90, 255], [
        ("timer", ("study", 25 * 60)), ("volume", 30), ("focus", "on"),
        ("open", "vscode"), ("notify", "讀書模式：25 分鐘專注，聊天視窗已縮小")]),
    "lab": ("實驗模式", [255, 255, 255], [
        ("volume", 20), ("focus", "on"), ("workspace", "coding"),
        ("notify", "實驗模式：工作區已排好，記得存實驗紀錄")]),
    "meeting": ("會議模式", [255, 200, 120], [
        ("media", "pause"), ("volume", 60), ("focus", "off"),
        ("notify", "會議模式：音樂已暫停，記得開麥克風前確認環境")]),
    "game": ("遊戲模式", [160, 60, 230], [
        ("timer_stop", None), ("volume", 70), ("focus", "off"),
        ("notify", "遊戲模式：專注計時已停止，玩得開心")]),
    "rest": ("休息模式", [0, 220, 90], [
        ("timer", ("break", 5 * 60)), ("focus", "off"), ("media", "play"),
        ("notify", "休息模式：5 分鐘，起來走走、喝水")]),
    "sleep": ("睡前模式", "off", [
        ("timer_stop", None), ("media", "pause"), ("volume", 15), ("focus", "off"),
        ("notify", "睡前模式：燈已關，晚安")]),
}

# name: [(allowlist app, exe name or title word, x, y, w, h as fractions of work area)]
WORKSPACES = {
    "coding": [("vscode", "code.exe", 0, 0, 0.66, 1), ("terminal", "windowsterminal.exe", 0.66, 0, 0.34, 1)],
    "research": [("edge", "msedge.exe", 0, 0, 0.5, 1), ("vscode", "code.exe", 0.5, 0, 0.5, 1)],
    "test": [(None, "smartlife-test-window-a", 0, 0, 0.5, 0.5),
             (None, "smartlife-test-window-b", 0.5, 0, 0.5, 0.5)],
}


def plan(name):
    """Readable step list (also what :dry returns)."""
    label, bulb, steps = SCENES[name]
    words = {"timer": lambda v: f"SmartTimer {'讀書' if v[0] == 'study' else '休息'} {v[1] // 60} 分",
             "timer_stop": lambda v: "停止計時", "volume": lambda v: f"系統音量 {v}%",
             "focus": lambda v: "縮小聊天／遊戲視窗" if v == "on" else "還原視窗",
             "open": lambda v: f"開啟 {v}", "media": lambda v: f"Spotify {'暫停' if v == 'pause' else '播放'}",
             "workspace": lambda v: f"工作區 {v}", "notify": lambda v: "Windows 通知"}
    return [f"Bulb {'關燈' if bulb == 'off' else 'rgb' + str(tuple(bulb))}"] + \
        [words[k](v) for k, v in steps]


def run_scene(value, channel):
    name, _, mode = str(value or "").partition(":")
    if name not in SCENES:
        return "可用情境：" + "、".join(f"{k}（{v[0]}）" for k, v in SCENES.items()), None
    label, bulb, steps = SCENES[name]
    if mode == "dry":
        return f"🎬 {label}（預覽，未執行）：" + " → ".join(plan(name)), None
    import desktop
    import pctools
    done = []
    for kind, v in steps:
        try:
            if kind == "timer":                       # through IoTtalk to SmartTimer
                st.submit(v[0], channel, seconds=v[1])
            elif kind == "timer_stop":
                st.submit("stop", channel)
            elif kind == "notify":                    # through IoTtalk to PCAgent
                st.submit("notify", channel, target="pc", value=v)
            elif kind == "volume":
                desktop.volume(str(v))
            elif kind == "focus":
                pctools.focus(v)
            elif kind == "open":
                desktop.launch(v)
            elif kind == "media":
                desktop.media(f"{v}:spotify")
            elif kind == "workspace":
                workspace(v)
            done.append("✓")
        except Exception as e:                        # one step failing keeps the rest
            done.append("✗")
            print("[Scene Step]", kind, repr(e), flush=True)
    steps_txt = " → ".join(f"{p}{d}" for p, d in zip(plan(name)[1:], done))
    return f"🎬 {label}：Bulb → {steps_txt}", ("off" if bulb == "off" else bulb)


# ---------- workspace manager ----------

def work_area():
    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long),
                    ("r", ctypes.c_long), ("b", ctypes.c_long)]
    r = RECT()
    ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)   # SPI_GETWORKAREA
    return r.l, r.t, r.r - r.l, r.b - r.t


def layout(area, frac):
    x0, y0, w, h = area
    fx, fy, fw, fh = frac
    return int(x0 + fx * w), int(y0 + fy * h), int(fw * w), int(fh * h)


def workspace(value):
    name, _, mode = str(value or "").partition(":")
    if name not in WORKSPACES:
        return "可用工作區：" + "、".join(WORKSPACES) + "。", None
    if mode == "dry":
        return f"🪟 工作區 {name}（預覽）：" + "、".join(
            f"{a or w} {int(f[2] * 100)}%" for a, w, *f in WORKSPACES[name]), None
    import desktop
    import pctools
    u = ctypes.windll.user32
    area = work_area()
    out = []
    for app, match, *frac in WORKSPACES[name]:
        hits = [h for h, exe, t in pctools.windows() if pctools.matches(exe, t, [match])]
        if not hits and app:
            desktop.launch(app)
            for _ in range(20):                       # wait for the window
                time.sleep(0.5)
                hits = [h for h, exe, t in pctools.windows() if pctools.matches(exe, t, [match])]
                if hits:
                    break
        if hits:
            x, y, w, h = layout(area, frac)
            u.ShowWindow(ctypes.c_void_p(hits[0]), 9)     # SW_RESTORE (un-maximize)
            u.MoveWindow(ctypes.c_void_p(hits[0]), x, y, w, h, True)
            out.append(f"{app or match} ✓")
        else:
            out.append(f"{app or match} ✗")
    return f"🪟 工作區 {name}：" + "、".join(out) + "（只開啟與排列，不關閉任何視窗）", None


def execute(action, value, channel=""):
    if action == "scene":
        return run_scene(value, channel)
    if action == "workspace":
        return workspace(value)
    if action == "scenes":
        return "🎬 情境：" + "；".join(f"{v[0]}：" + " → ".join(plan(k)) for k, v in SCENES.items()), None
    return f"不支援的情境指令：{action}", None


def receive_command(data):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, data, "scene")
        if not cmd:
            return
    try:
        text, light = execute(cmd["action"], cmd.get("value"), cmd.get("channel", ""))
    except Exception as e:
        text, light = f"情境執行失敗：{e!r}", None
    with st.database() as db:
        st.emit(db, cmd["id"], text, light=light, ack=True, source="scene")
    print("[Scene Command]", cmd["action"], "->", text[:80], flush=True)


# ---------- Discord ----------

def register_scene(bot):
    import asyncio
    from typing import Literal
    import discord

    async def send(i, action, value=None):
        await asyncio.to_thread(st.submit, action, i.channel_id, target="scene", value=value)
        await i.response.send_message("已送出命令至 IoTtalk，等待 SceneController 回應…",
                                      ephemeral=True)

    @bot.tree.command(name="scene", description="生活情境與自動化流程（讀書、睡前…；下班、早安、通風…；rules 看規則、stop 停止流程）")
    async def scene_cmd(i: discord.Interaction,
                        name: Literal["study", "lab", "meeting", "game", "rest", "sleep",
                                      "leave", "morning", "deepwork", "air", "rain_alert",
                                      "cpu_hot", "demo", "ping", "rules", "stop"],
                        preview: bool = False):
        import automation                    # flows run on the AutoEngine device
        if name in automation.FLOWS:
            await asyncio.to_thread(st.submit, "flow", i.channel_id, target="auto",
                                    value=name + (":dry" if preview else ""))
            await i.response.send_message("已送出命令至 IoTtalk，等待 AutoEngine 回應…", ephemeral=True)
        elif name in ("rules", "stop"):
            await asyncio.to_thread(st.submit, name, i.channel_id, target="auto", value="")
            await i.response.send_message("已送出命令至 IoTtalk，等待 AutoEngine 回應…", ephemeral=True)
        else:
            await send(i, "scene", name + (":dry" if preview else ""))

    @bot.tree.command(name="workspace", description="工作區：開啟並排列視窗（coding、research）")
    async def workspace_cmd(i: discord.Interaction, name: Literal["coding", "research"],
                            preview: bool = False):
        await send(i, "workspace", name + (":dry" if preview else ""))
