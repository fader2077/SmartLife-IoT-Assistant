"""PCAgent: the computer itself as an IoTtalk device (Windows).

Ideas from HASS.Agent (PC sensors + remote commands), ActivityWatch (AFK and
foreground-app watchers, data kept locally) and Stretchly (idle pauses).

  Discord /pc_* -> smart_timer.submit(target="pc") -> TimerBridge IDF
      -> IoTtalk Join -> PCAgent ODF PCControl-O -> receive_command()
  Sampler thread (every SAMPLE s, local only)
      -> events -> emit(source="pc")
  PCAgent IDF PCStatus-I -> IoTtalk Join -> TimerBridge ODF TimerNotify-O
      -> Bot -> Discord / Dashboard

Sensors: keyboard/mouse idle time, screen locked, foreground app (exe name
only; window titles are matched locally and never stored or sent), CPU,
RAM, disk, battery.
Events: away / back during a study session, "distracting app during study"
(focus guard), battery low, silent pc_stats heartbeat for the Dashboard.
Commands: status, usage (today's top apps), lock, screen_off, guard on/off.
"""

import os
import time
import ctypes
import threading
from datetime import datetime

import psutil

import smart_timer as st

SAMPLE = 5                                    # seconds between samples
AWAY = int(os.getenv("PC_AWAY", 300))         # idle seconds = away
DISTRACT_HOLD = int(os.getenv("PC_DISTRACT_HOLD", 60))
DISTRACT_COOLDOWN = 600
BATTERY_LOW = int(os.getenv("PC_BATTERY_LOW", 20))
BEAT = 60
DISTRACT = [w.strip().lower() for w in os.getenv(
    "PC_DISTRACT", "youtube,netflix,twitch,bilibili,steam,facebook,"
    "instagram,x.com,巴哈姆特,leagueclient,epicgameslauncher"
).split(",") if w.strip()]


# ---------- Windows sensors (ctypes, no extra dependency) ----------

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint32)]


def idle_seconds():
    info = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
    # GetTickCount wraps every 49.7 days, like dwTime: use the same width
    now = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
    return ((now - info.dwTime) & 0xFFFFFFFF) / 1000


def foreground():
    """(exe name, window title) of the active window; ("", "") if none."""
    u = ctypes.windll.user32
    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return "", ""
    pid = ctypes.c_uint32()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    buf = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(hwnd, buf, 512)
    try:
        name = psutil.Process(pid.value).name()
    except (psutil.Error, ValueError):
        name = ""
    return name, buf.value


def sample():
    app, title = foreground()
    bat = psutil.sensors_battery()
    return {
        "idle": idle_seconds(),
        "app": app,
        "title": title,
        # no foreground window or the lock screen process = locked
        "locked": app.lower() in ("", "logonui.exe", "lockapp.exe"),
        "cpu": psutil.cpu_percent(),
        "mem": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage(os.getenv("SystemDrive", "C:") + "\\").percent,
        "battery": round(bat.percent) if bat else None,
        "plugged": bat.power_plugged if bat else None,
    }


def lock():
    ctypes.windll.user32.LockWorkStation()


def screen_off():
    # PostMessage, not SendMessage: a hung window must not block the agent
    ctypes.windll.user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)


# ---------- rules (pure, tested offline) ----------

def distracting(app, title):
    text = f"{app} {title}".lower()
    return next((w for w in DISTRACT if w in text), None)


def studying():
    with st.database() as db:
        r = db.execute("SELECT mode FROM timer_jobs WHERE id = 'focus'").fetchone()
    return bool(r and r["mode"] == "study")


class Agent:
    def __init__(self):
        self.away_since = None
        self.distract_since = None
        self.distract_word = None
        self.last_distract = float("-inf")
        self.battery_warned = False
        self.guard = os.getenv("PC_GUARD", "1") == "1"
        self.last = None

    def step(self, s, now, study):
        """One sample -> list of (kind, text). Empty text = silent event."""
        self.last = s
        out = []
        idle = s["idle"] >= AWAY or s["locked"]
        if idle and self.away_since is None:
            self.away_since = now - (0 if s["locked"] else s["idle"])
            if study:
                out.append(("pc_away", "💻 專注時間中，電腦已閒置／鎖定，"
                                       "看起來你離開座位了。"))
        elif not idle and self.away_since is not None:
            minutes = (now - self.away_since) / 60
            self.away_since = None
            if study:
                out.append(("pc_back", f"💻 歡迎回來，離開約 {minutes:.0f} 分鐘。"))

        word = distracting(s["app"], s["title"]) if not idle else None
        if word and study and self.guard:
            if self.distract_word != word:
                self.distract_since, self.distract_word = now, word
            elif (now - self.distract_since >= DISTRACT_HOLD and
                  now - self.last_distract >= DISTRACT_COOLDOWN):
                self.last_distract = now
                out.append(("pc_distract", f"📵 專注時間中已在「{word}」停留 "
                            f"{int(now - self.distract_since)} 秒，要回到讀書嗎？"))
        else:
            self.distract_since = self.distract_word = None

        b, plugged = s["battery"], s["plugged"]
        if b is not None and not plugged and b <= BATTERY_LOW:
            if not self.battery_warned:
                self.battery_warned = True
                out.append(("pc_battery", f"🔋 筆電電量剩 {b}%，請接上電源。"))
        elif b is None or plugged or b > BATTERY_LOW + 10:
            self.battery_warned = False
        return out

    def describe(self):
        s = self.last
        if not s:
            return "PCAgent 尚未取得資料。"
        bat = (f"，電池 {s['battery']}%" + ("（充電中）" if s["plugged"] else "")
               if s["battery"] is not None else "")
        state = ("已鎖定" if s["locked"] else
                 f"閒置 {s['idle'] / 60:.0f} 分鐘" if s["idle"] >= AWAY else "使用中")
        return (f"💻 電腦{state}；前景程式 {s['app'] or '無'}；CPU {s['cpu']:.0f}%、"
                f"記憶體 {s['mem']:.0f}%、磁碟 {s['disk']:.0f}%{bat}；"
                f"專注防分心 {'開' if self.guard else '關'}。")


# ---------- usage log (local SQLite, app names only) ----------

def log_usage(db, s, seconds):
    if s["locked"] or s["idle"] >= AWAY or not s["app"]:
        return
    db.execute("CREATE TABLE IF NOT EXISTS pc_usage "
               "(day TEXT, app TEXT, seconds REAL, PRIMARY KEY (day, app))")
    db.execute("INSERT INTO pc_usage VALUES (?, ?, ?) ON CONFLICT(day, app) "
               "DO UPDATE SET seconds = seconds + excluded.seconds",
               (datetime.now().strftime("%Y-%m-%d"), s["app"], seconds))


def usage_today(limit=5):
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS pc_usage "
                   "(day TEXT, app TEXT, seconds REAL, PRIMARY KEY (day, app))")
        rows = db.execute("SELECT app, seconds FROM pc_usage WHERE day = ? "
                          "ORDER BY seconds DESC", (datetime.now().strftime(
                              "%Y-%m-%d"),)).fetchall()
    if not rows:
        return "今天還沒有電腦使用紀錄。"
    total = sum(r["seconds"] for r in rows)
    top = "、".join(f"{r['app'].removesuffix('.exe')} {r['seconds'] / 60:.0f} 分"
                   for r in rows[:limit])
    return f"🖥️ 今天使用電腦 {total / 3600:.1f} 小時；最多：{top}。"


# ---------- DA side ----------

agent = Agent()
_channel = {"rid": None}


def channel():
    env = os.getenv("SMARTLIFE_CHANNEL_ID")
    if env:
        return env
    with st.database() as db:
        r = db.execute("SELECT channel FROM timer_commands WHERE channel != '' "
                       "ORDER BY created DESC LIMIT 1").fetchone()
    return r["channel"] if r else None


def publish(events, s, beat):
    """Queue events for the PCStatus-I IDF (IoTtalk carries them)."""
    if not events and not beat:
        return
    ch = channel()
    if not ch:
        return
    with st.database() as db:
        rid = st.anchor(db, ch, "pc")
        for kind, text in events:
            st.emit(db, rid, text, source="pc", kind=kind)
        if beat:
            st.emit(db, rid, "", source="pc", kind="pc_stats",
                    stats={k: s[k] for k in ("idle", "app", "locked", "cpu",
                                             "mem", "disk", "battery", "plugged")})


def run(stop):
    psutil.cpu_percent()                      # prime the CPU counter
    last_beat = 0.0
    while not stop.wait(SAMPLE):
        try:
            now = time.time()
            s = sample()
            events = agent.step(s, now, studying())
            with st.database() as db:
                log_usage(db, s, SAMPLE)
            beat = now - last_beat >= BEAT
            if beat:
                last_beat = now
            publish(events, s, beat)
            for e in events:
                print("[PC Event]", e[1], flush=True)
        except Exception as e:                # one bad sample must not stop it
            print("[PC Error]", repr(e), flush=True)


def start():
    stop = threading.Event()
    threading.Thread(target=run, args=(stop,), daemon=True).start()
    return stop


def execute(action, value):
    if action == "status":
        return agent.describe()
    if action == "usage":
        return usage_today()
    if action == "lock":
        lock()
        return "🔒 電腦已鎖定。"
    if action == "screen_off":
        screen_off()
        return "🌙 螢幕已關閉（動一下滑鼠即可喚醒）。"
    if action == "guard":
        agent.guard = value == "on"
        return "專注防分心已" + ("開啟。" if agent.guard else "關閉。")
    return f"不支援的電腦指令：{action}"


def receive_command(data):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, data, "pc")
        if not cmd:
            return
    try:
        text = execute(cmd["action"], cmd.get("value"))
    except Exception as e:
        text = f"電腦指令執行失敗：{e!r}"
    with st.database() as db:
        st.emit(db, cmd["id"], text, ack=True, source="pc")
    print("[PC Command]", cmd["action"], "->", text, flush=True)


# ---------- Discord ----------

def register_pc(bot):
    import asyncio
    from typing import Literal
    import discord

    async def send(i, action, **extra):
        await asyncio.to_thread(st.submit, action, i.channel_id,
                                target="pc", **extra)
        await i.response.send_message(
            "已送出命令至 IoTtalk，等待 PCAgent 回應…", ephemeral=True)

    @bot.tree.command(name="pc", description="電腦狀態：使用中／閒置、前景程式、CPU、記憶體、電池")
    async def pc(i: discord.Interaction):
        await send(i, "status")

    @bot.tree.command(name="pc_usage", description="今天的電腦使用時間與最常用程式（只存程式名稱）")
    async def pc_usage(i: discord.Interaction):
        await send(i, "usage")

    @bot.tree.command(name="pc_lock", description="遠端鎖定電腦")
    async def pc_lock(i: discord.Interaction):
        await send(i, "lock")

    @bot.tree.command(name="pc_screen_off", description="關閉螢幕（動滑鼠即喚醒）")
    async def pc_screen_off(i: discord.Interaction):
        await send(i, "screen_off")

    @bot.tree.command(name="pc_guard", description="專注時偵測分心程式（YouTube、遊戲等）並提醒")
    async def pc_guard(i: discord.Interaction, mode: Literal["on", "off"] = "on"):
        await send(i, "guard", value=mode)
