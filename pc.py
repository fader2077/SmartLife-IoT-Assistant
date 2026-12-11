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
Events: break reminder after BREAK_AFTER s of continuous use (Stretchly:
idle >= BREAK_RESET counts as a natural break; skipped during a study timer,
which has its own breaks), away / back during a study session,
"distracting app during study", CPU hog (one program >= CPU_HOG % of a core
for CPU_HOLD s, like a stuck tab or a runaway process; Task Manager style)
(focus guard), battery low, silent pc_stats heartbeat for the Dashboard.
Commands: status, usage (today's top apps), lock, screen_off, guard on/off,
cleanup (windowed apps not used for a while, by memory; like Chrome Memory
Saver / Windows Task Manager), close <app> (polite WM_CLOSE, so the app can
still ask to save; never killed), disk (what fills C:, like Windows Storage
Sense / WinDirStat: Recycle Bin, Downloads, Temp, pip / npm / Hugging Face
caches; only sizes and the official cleanup command, nothing is deleted).
"""

import os
import time
import ctypes
import threading
from datetime import datetime

import psutil

import smart_timer as st
import summary
import dbbackup
import calendar_ics
import pctools
import desktop

SAMPLE = 5                                    # seconds between samples
AWAY = int(os.getenv("PC_AWAY", 300))         # idle seconds = away
DISTRACT_HOLD = int(os.getenv("PC_DISTRACT_HOLD", 60))
DISTRACT_COOLDOWN = 600
BATTERY_LOW = int(os.getenv("PC_BATTERY_LOW", 20))
BEAT = 60
BREAK_AFTER = int(os.getenv("PC_BREAK_AFTER", 3000))     # 50 min; 0 = off
BREAK_RESET = int(os.getenv("PC_BREAK_RESET", 300))      # idle this long = rested
BREAK_REPEAT = 600
CPU_HOG = float(os.getenv("PC_CPU_HOG", 90))          # % of ONE core, per program
CPU_HOLD = int(os.getenv("PC_CPU_HOLD", 300))
CPU_COOLDOWN = 3600
SYSTEM = {"system idle process", "system", "svchost.exe", "registry",
          "memory compression", "msmpeng.exe", "wmiprvse.exe"}
CLEANUP_IDLE = int(os.getenv("PC_CLEANUP_IDLE", 1800))   # unused this long
MEM_HIGH = int(os.getenv("PC_MEM_HIGH", 85))             # RAM % for a reminder
MEM_HOLD = 120
DISK_HIGH = int(os.getenv("PC_DISK_HIGH", 90))           # C: % for a reminder
DISK_COOLDOWN = 86400
OLD_DAYS = 30
SUMMARY_AT = os.getenv("PC_SUMMARY_AT", "22:00")         # "" = no daily summary
MORNING_AT = os.getenv("PC_MORNING_AT", "08:00")         # "" = no morning briefing
BIG_FILE = 200 * 2**20
MEM_COOLDOWN = 3600
# shell / input / this project: never suggested for closing
KEEP = {"explorer.exe", "applicationframehost.exe", "textinputhost.exe",
        "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe",
        "systemsettings.exe", "lockapp.exe", "python.exe", "pythonw.exe",
        "py.exe", "pyw.exe", "taskmgr.exe", "dwm.exe", "ctfmon.exe",
        # shells / terminals: closing by name would close every window,
        # including the one running SmartLife or this assistant
        "powershell.exe", "pwsh.exe", "cmd.exe", "windowsterminal.exe",
        "conhost.exe", "openconsole.exe", "bash.exe", "wsl.exe", "claude.exe"}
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


_net = {}


def net_rate():
    """(upload, download) bytes/s since the previous call; (0, 0) at first."""
    c, now = psutil.net_io_counters(), time.monotonic()
    prev = _net.get("last")
    _net["last"] = (now, c.bytes_sent, c.bytes_recv)
    if not prev or now <= prev[0]:
        return 0.0, 0.0
    dt = now - prev[0]
    return (c.bytes_sent - prev[1]) / dt, (c.bytes_recv - prev[2]) / dt


def connections_by_app(limit=5):
    """[(exe, established TCP connections)] biggest first."""
    count = {}
    for c in psutil.net_connections("tcp"):
        if c.status == psutil.CONN_ESTABLISHED and c.pid:
            try:
                n = psutil.Process(c.pid).name()
            except psutil.Error:
                continue
            count[n] = count.get(n, 0) + 1
    return sorted(count.items(), key=lambda x: -x[1])[:limit]


def rate(b):
    return f"{b / 2**20:.1f} MB/s" if b >= 2**20 else f"{b / 1024:.0f} KB/s"


def net_report():
    up, down = _net.get("rate", (0, 0))
    top = connections_by_app()
    return (f"🌐 網路：下載 {rate(down)}、上傳 {rate(up)}（最近 {SAMPLE} 秒）。"
            + ("連線最多：" + "、".join(f"{n.removesuffix('.exe')} {k}"
                                       for n, k in top) + "。" if top else ""))


def sample():
    _net["rate"] = up_down = net_rate()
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
        "net_up": up_down[0], "net_down": up_down[1],
        "plugged": bat.power_plugged if bat else None,
    }


_WNDENUM = None


def _windows():
    """[(hwnd, exe name)] for visible, titled top-level windows."""
    global _WNDENUM
    u = ctypes.windll.user32
    _WNDENUM = _WNDENUM or ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p,
                                              ctypes.c_void_p)
    found = []

    def cb(hwnd, _):
        if u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd):
            pid = ctypes.c_uint32()
            u.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
            try:
                found.append((hwnd, psutil.Process(pid.value).name()))
            except psutil.Error:
                pass
        return True
    u.EnumWindows(_WNDENUM(cb), 0)
    return found


def app_memory(names):
    """{exe: {"mem": bytes summed over all its processes, "started": ts}}"""
    out = {}
    for p in psutil.process_iter(["name", "memory_info", "create_time"]):
        n = p.info["name"]
        if n in names and p.info["memory_info"]:
            a = out.setdefault(n, {"mem": 0, "started": p.info["create_time"]})
            mi = p.info["memory_info"]          # private bytes: RSS double-counts
            a["mem"] += getattr(mi, "private", mi.rss)   # shared browser pages
            a["started"] = min(a["started"], p.info["create_time"])
    return out


def last_used():
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS pc_seen (app TEXT PRIMARY KEY, ts REAL)")
        return {r["app"]: r["ts"] for r in db.execute("SELECT app, ts FROM pc_seen")}


def close_app(name):
    """Polite close: WM_CLOSE to the app's windows (it may ask to save)."""
    hits = [h for h, n in _windows() if n.lower() == name.lower()]
    snaps = []
    for h in hits:
        try:
            snaps.append(desktop.snapshot(h, name))
        except Exception as e:                  # a snapshot never blocks closing
            print("[PC Snapshot]", repr(e), flush=True)
        ctypes.windll.user32.PostMessageW(ctypes.c_void_p(h), 0x0010, 0, 0)
    close_app.snaps = [p for p in snaps if p]
    return len(hits)


def recycle_bin():
    """(bytes, items) in all Recycle Bins (SHQueryRecycleBinW)."""
    class Q(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_ulong), ("size", ctypes.c_longlong),
                    ("items", ctypes.c_longlong)]
    q = Q(ctypes.sizeof(Q), 0, 0)
    ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(q))
    return q.size, q.items


def folder_size(path, cap=300000):
    total = n = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
            n += 1
            if n > cap:                       # ponytail: cap, not a full scan
                return total
    return total


def old_big_files(path, now, limit=5):
    out = []
    for root, _, files in os.walk(path):
        for f in files:
            try:
                s = os.lstat(os.path.join(root, f))
            except OSError:
                continue
            if s.st_size >= BIG_FILE and now - s.st_mtime >= OLD_DAYS * 86400:
                out.append((f, s.st_size, (now - s.st_mtime) / 86400))
    return sorted(out, key=lambda x: -x[1])[:limit]


# (label, path, official cleanup hint)
CACHES = [
    ("下載資料夾", "~/Downloads", "自己挑選刪除"),
    ("暫存檔 Temp", "%TEMP%", "Windows 設定 → 儲存空間 → 暫存檔案"),
    ("pip 快取", r"%LOCALAPPDATA%\pip\cache", "pip cache purge"),
    ("npm 快取", r"%LOCALAPPDATA%\npm-cache", "npm cache clean --force"),
    ("Hugging Face 模型快取", "~/.cache/huggingface",
     "hf cache scan 後挑選刪除，裡面有 SmartLife 用的 TTS／語音模型，別全刪"),
]


def disk_scan(now=None):
    now = now or time.time()
    d = psutil.disk_usage(os.getenv("SystemDrive", "C:") + "\\")
    rb, items = recycle_bin()
    places = [("資源回收筒", rb, f"清空資源回收筒，共 {items} 個項目")]
    for label, path, hint in CACHES:
        p = os.path.expanduser(os.path.expandvars(path))
        if os.path.isdir(p):
            places.append((label, folder_size(p), hint))
    return {"percent": d.percent, "free": d.free, "places": places,
            "old": old_big_files(os.path.expanduser("~/Downloads"), now)}


def fmt_disk(info, min_size=2**30):
    places = sorted((p for p in info["places"] if p[1] >= min_size),
                    key=lambda p: -p[1])
    text = (f"💽 C: 已用 {info['percent']:.0f}%，剩 {size(info['free'])}。")
    if places:
        text += "可清理：" + "；".join(f"{label} {size(b)}（{hint}）"
                                    for label, b, hint in places) + "。"
    if info["old"]:
        text += (f"下載資料夾超過 {OLD_DAYS} 天沒動的大檔：" + "、".join(
            f"{name[:40]} {size(b)}（{days:.0f} 天）"
            for name, b, days in info["old"]) + "。")
    return text + "只列出，不會自動刪除。"


_procs = {}


def cpu_by_app():
    """{exe: % of one core since the previous call}, summed per program.
    The first call only primes the counters (returns {})."""
    seen, out = {}, {}
    for pr in psutil.process_iter(["name"]):
        pr = _procs.get(pr.pid, pr)
        try:
            v = pr.cpu_percent()
            name = pr.name()
        except psutil.Error:
            continue
        seen[pr.pid] = pr
        if pr.pid in _procs:
            out[name] = out.get(name, 0) + v
    _procs.clear()
    _procs.update(seen)
    return out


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
        r = db.execute("SELECT mode, paused_left FROM timer_jobs "
                       "WHERE id = 'focus'").fetchone()
    return bool(r and r["mode"] == "study" and r["paused_left"] is None)


def rank_idle(apps, seen, now, min_idle=CLEANUP_IDLE, limit=8):
    """apps from app_memory(); seen = {exe: last foreground ts}.
    -> [(exe, bytes, idle seconds)] unused >= min_idle, biggest first.
    Never seen in the foreground = idle since the process started or since
    tracking began (earliest seen ts), whichever is later: no claims about
    time before PCAgent was watching."""
    track = min(seen.values(), default=now)
    out = []
    for name, a in apps.items():
        if name.lower() in KEEP:
            continue
        idle = now - max(seen.get(name, 0), a["started"], track)
        if idle >= min_idle:
            out.append((name, a["mem"], idle))
    return sorted(out, key=lambda x: -x[1])[:limit]


def size(b):
    return f"{b / 2**30:.1f} GB" if b >= 2**30 else f"{b / 2**20:.0f} MB"


def fmt_idle(rows, mem_pct=None):
    head = f"🧹 記憶體使用 {mem_pct:.0f}%。" if mem_pct is not None else "🧹 "
    if not rows:
        return head + f"沒有超過 {CLEANUP_IDLE // 60} 分鐘沒用的程式。"
    items = "、".join(f"{n.removesuffix('.exe')} {size(m)}（{i / 3600:.1f} 小時沒用）"
                     for n, m, i in rows)
    items += "（時間從 PCAgent 開始記錄起算）"
    tip = ("；Chrome 單一分頁的記憶體看不到，可開 Chrome 內建「記憶體節省」"
           "（chrome://settings/performance）" if any(
               n.lower() == "chrome.exe" for n, _, _ in rows) else "")
    return (head + f"可以考慮關閉：{items}{tip}。用 /pc_close 程式名稱 關閉"
            "（會先讓程式詢問存檔）。")


def idle_report(now=None):
    """Live list on this PC -> (rows, text)."""
    now = now or time.time()
    names = {n for _, n in _windows()}
    rows = rank_idle(app_memory(names), last_used(), now)
    return rows, fmt_idle(rows, psutil.virtual_memory().percent)


class Agent:
    def __init__(self):
        self.away_since = None
        self.distract_since = None
        self.distract_word = None
        self.last_distract = float("-inf")
        self.battery_warned = False
        self.active_since = None
        self.last_break = float("-inf")
        self.hog_since = {}
        self.hog_last = {}
        self.hogs = set()
        self.guard = os.getenv("PC_GUARD", "1") == "1"
        self.last = None
        self.mem_since = None
        self.last_mem_alert = float("-inf")
        self.last_disk_alert = float("-inf")

    def disk_alert(self, percent, now):
        """True when C: >= DISK_HIGH, at most once per DISK_COOLDOWN."""
        if percent >= DISK_HIGH and now - self.last_disk_alert >= DISK_COOLDOWN:
            self.last_disk_alert = now
            return True
        return False

    def mem_alert(self, mem, now):
        """True once RAM stayed >= MEM_HIGH for MEM_HOLD s (then cooldown)."""
        if mem < MEM_HIGH:
            self.mem_since = None
            return False
        if self.mem_since is None:
            self.mem_since = now
        if (now - self.mem_since >= MEM_HOLD and
                now - self.last_mem_alert >= MEM_COOLDOWN):
            self.last_mem_alert = now
            return True
        return False

    def step(self, s, now, study):
        """One sample -> list of (kind, text). Empty text = silent event."""
        self.last = s
        out = []
        idle = s["idle"] >= AWAY or s["locked"]
        if idle and self.away_since is None:
            self.away_since = now - (0 if s["locked"] else s["idle"])
            self.away_study = study
            if study:
                out.append(("pc_away", "💻 專注時間中，電腦已閒置／鎖定，"
                                       "看起來你離開座位了。"))
        elif not idle and self.away_since is not None:
            minutes = (now - self.away_since) / 60
            self.away_since = None
            if study or getattr(self, "away_study", False):
                self.away_study = False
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

        # continuous-use break reminder (not during study: the timer handles it)
        if s["locked"] or s["idle"] >= BREAK_RESET:
            self.active_since = None
        elif self.active_since is None:
            self.active_since = now - s["idle"]
        elif (BREAK_AFTER and not study and
              now - self.active_since >= BREAK_AFTER and
              now - self.last_break >= BREAK_REPEAT):
            self.last_break = now
            out.append(("pc_break", f"🧘 已連續使用電腦 {(now - self.active_since) / 60:.0f} "
                        f"分鐘，起來走走、看看遠方 {BREAK_RESET // 60} 分鐘吧。"))

        b, plugged = s["battery"], s["plugged"]
        if b is not None and not plugged and b <= BATTERY_LOW:
            if not self.battery_warned:
                self.battery_warned = True
                out.append(("pc_battery", f"🔋 筆電電量剩 {b}%，請接上電源。"))
        elif b is None or plugged or b > BATTERY_LOW + 10:
            self.battery_warned = False
        return out

    def cpu_hogs(self, usage, now):
        """usage = cpu_by_app(); -> [(exe, %, minutes)] newly worth a notice."""
        out = []
        busy = {n for n, v in usage.items()
                if v >= CPU_HOG and n.lower() not in KEEP | SYSTEM}
        for n in list(self.hog_since):
            if n not in busy:
                del self.hog_since[n]
        for n in busy:
            t0 = self.hog_since.setdefault(n, now)
            if (now - t0 >= CPU_HOLD and
                    now - self.hog_last.get(n, float("-inf")) >= CPU_COOLDOWN):
                self.hog_last[n] = now
                out.append((n, usage[n], (now - t0) / 60))
        self.hogs = {n for n in busy if now - self.hog_since[n] >= CPU_HOLD}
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
                f"記憶體 {s['mem']:.0f}%、磁碟 {s['disk']:.0f}%{bat}、"
                f"網路 ↓{rate(s.get('net_down', 0))} ↑{rate(s.get('net_up', 0))}；"
                f"專注防分心 {'開' if self.guard else '關'}。")


# ---------- usage log (local SQLite, app names only) ----------

def log_usage(db, s, seconds):
    if s["locked"] or s["idle"] >= AWAY or not s["app"]:
        return
    db.execute("CREATE TABLE IF NOT EXISTS pc_seen (app TEXT PRIMARY KEY, ts REAL)")
    db.execute("INSERT OR REPLACE INTO pc_seen VALUES (?, ?)", (s["app"], time.time()))
    db.execute("CREATE TABLE IF NOT EXISTS pc_usage "
               "(day TEXT, app TEXT, seconds REAL, PRIMARY KEY (day, app))")
    db.execute("INSERT INTO pc_usage VALUES (?, ?, ?) ON CONFLICT(day, app) "
               "DO UPDATE SET seconds = seconds + excluded.seconds",
               (datetime.now().strftime("%Y-%m-%d"), s["app"], seconds))
    # distraction time per keyword category only (the title is never stored)
    word = distracting(s["app"], s.get("title", ""))
    if word:
        db.execute("CREATE TABLE IF NOT EXISTS pc_distract "
                   "(day TEXT, word TEXT, seconds REAL, PRIMARY KEY (day, word))")
        db.execute("INSERT INTO pc_distract VALUES (?, ?, ?) ON CONFLICT(day, word) "
                   "DO UPDATE SET seconds = seconds + excluded.seconds",
                   (datetime.now().strftime("%Y-%m-%d"), word, seconds))


def week_usage(today=None):
    """Last 7 days, oldest first: [["MM/DD", hours, top app], ...]."""
    from datetime import timedelta
    today = today or datetime.now()
    days = [(today - timedelta(days=k)) for k in range(6, -1, -1)]
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS pc_usage "
                   "(day TEXT, app TEXT, seconds REAL, PRIMARY KEY (day, app))")
        out = []
        for d in days:
            rows = db.execute("SELECT app, seconds FROM pc_usage WHERE day = ? "
                              "ORDER BY seconds DESC", (d.strftime("%Y-%m-%d"),)
                              ).fetchall()
            out.append([d.strftime("%m/%d"),
                        round(sum(r["seconds"] for r in rows) / 3600, 2),
                        rows[0]["app"].removesuffix(".exe") if rows else ""])
    return out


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
    d = summary.distractions(datetime.now().strftime("%Y-%m-%d"))
    return (f"🖥️ 今天使用電腦 {total / 3600:.1f} 小時；最多：{top}。" +
            (summary.fmt_distract(d) + "。" if d else ""))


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


def publish(events, s, beat, idle_rows=None):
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
                    stats={k: s.get(k) for k in ("idle", "app", "locked", "cpu",
                                                 "mem", "disk", "battery", "plugged",
                                                 "net_up", "net_down")},
                    idle_apps=[[n, round(m / 2**20), round(i)]
                               for n, m, i in idle_rows or []],
                    week=week_usage(),
                    today=summary.today_card(),
                    agenda=calendar_ics.agenda_items(calendar_ics.load())
                    if os.getenv("CALENDAR_ICS") else None)


def run(stop):
    psutil.cpu_percent()                      # prime the CPU counter
    last_beat = 0.0
    while not stop.wait(SAMPLE):
        try:
            now = time.time()
            s = sample()
            beat = now - last_beat >= BEAT
            events = agent.step(s, now, studying())
            if agent.mem_alert(s["mem"], now):
                events.append(("pc_memory", idle_report(now)[1]))
            if beat:
                for n, v, m in agent.cpu_hogs(cpu_by_app(), now):
                    events.append(("pc_cpu", f"🔥 {n.removesuffix('.exe')} 已連續 "
                                   f"{m:.0f} 分鐘佔用約 {v:.0f}% CPU（一個核心 = 100%）。"
                                   "若不是你正在用的（遊戲、編譯、訓練模型屬正常），"
                                   f"可以用 /pc_close {n} 關閉。"))
            if beat:
                events += pctools.limit_events(s)
                for text in calendar_ics.reminders(now):
                    events.append(("pc_calendar", text))
            today = datetime.now().strftime("%Y-%m-%d")
            if beat and summary.kv_get("backup_day") != today:
                summary.kv_set("backup_day", today)
                try:
                    path, ok = dbbackup.backup()
                    if not ok:
                        events.append(("pc_backup", f"💾 今天的資料庫備份 {path.name} "
                                       "完整性檢查失敗，請檢查 smartlife.db。"))
                except Exception as e:
                    events.append(("pc_backup", f"💾 資料庫備份失敗：{e!r}"))
            if agent.disk_alert(s["disk"], now) and                     summary.kv_get("disk_alert_day") != today:   # survives restarts
                summary.kv_set("disk_alert_day", today)
                events.append(("pc_disk", fmt_disk(disk_scan(now))))
            if beat and MORNING_AT and summary.due(
                    datetime.now(), MORNING_AT, summary.kv_get("morning_day")) \
                    and datetime.now().hour < 12:          # not at 3 pm after a late start
                summary.kv_set("morning_day", datetime.now().strftime("%Y-%m-%d"))
                events.append(("pc_morning", summary.morning()))
            if beat and SUMMARY_AT and summary.due(datetime.now(), SUMMARY_AT,
                                                   summary.last_sent()):
                events.append(("pc_summary", summary.text()))
                summary.mark_sent(datetime.now().strftime("%Y-%m-%d"))
                if datetime.now().weekday() == 6:          # Sunday: weekly too
                    events.append(("pc_weekly", summary.week_text()))
            with st.database() as db:
                log_usage(db, s, SAMPLE)
            rows = None
            if beat:
                last_beat = now
                rows = idle_report(now)[0]
            publish(events, s, beat, rows)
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
        delay = max(0, min(600, int(value or 0)))
        if delay:
            threading.Timer(delay, screen_off).start()
            return f"🌙 {delay} 秒後關閉螢幕（動一下滑鼠即可喚醒）。"
        screen_off()
        return "🌙 螢幕已關閉（動一下滑鼠即可喚醒）。"
    if action == "backup_status":
        return dbbackup.status()
    if action == "health":
        import health                      # imports start_all / watchdog lazily
        return health.report()
    if action == "calendar":
        return calendar_ics.agenda(calendar_ics.load(force=True))
    if action == "morning":
        return summary.morning()
    if action == "weekly":
        return summary.week_text()
    if action == "summary":
        return summary.text()
    if action == "disk":
        return fmt_disk(disk_scan())
    if action == "cleanup":
        return idle_report()[1]
    if action == "close":
        name = str(value or "").strip()
        if not name.lower().endswith(".exe"):
            name += ".exe"
        rows = idle_report()[0]
        allowed = {n.lower() for n, _, _ in rows} | {n.lower() for n in agent.hogs}
        if name.lower() not in allowed:
            return (f"{name} 不在「很久沒用」或「持續吃滿 CPU」清單裡，為了安全不關閉。"
                    "先用 /pc_cleanup 查看清單。")
        n = close_app(name)
        snaps = getattr(close_app, "snaps", [])
        return (f"已請 {name} 關閉 {n} 個視窗（有未存檔內容時程式會先詢問）。"
                + (f"關閉前截圖 {len(snaps)} 張存在本機 closed_snapshots\\（不上傳）。"
                   if snaps else "")
                if n else f"找不到 {name} 的視窗。")
    if action == "net":
        return net_report()
    if action == "life":
        import life
        return life.report()
    if action == "defender":
        import life
        return life.defender()[0]
    if action in desktop.ACTIONS:
        return desktop.execute(action, value)
    if action in pctools.ACTIONS:
        return pctools.execute(action, value)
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
    files = None
    try:
        text = execute(cmd["action"], cmd.get("value"))
        if isinstance(text, tuple):                   # (text, [image paths])
            text, files = text
    except Exception as e:
        text = f"電腦指令執行失敗：{e!r}"
    with st.database() as db:
        st.emit(db, cmd["id"], text, ack=True, source="pc", files=files)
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

    @bot.tree.command(name="pc", description="電腦狀態；power 選項：用電與電費（PowerMeter，IoTtalk Join 51–54）")
    @discord.app_commands.describe(power="用電：報告、固定電價、台電累進電價、耗電提醒門檻",
                                   value="固定電價填 元／度（例 3.5）；提醒門檻填 W（例 300）")
    async def pc(i: discord.Interaction,
                 power: Literal["報告", "上週週報", "固定電價", "台電累進", "提醒門檻"] | None = None,
                 value: str = ""):
        if power is None:
            await send(i, "status")
            return
        action = {"報告": "status", "上週週報": "week", "固定電價": "price", "台電累進": "price", "提醒門檻": "limit"}[power]
        value = "auto" if power == "台電累進" else value.strip()[:8]
        await asyncio.to_thread(st.submit, action, i.channel_id, target="power", value=value)
        await i.response.send_message("已送出命令至 IoTtalk，等待 PowerMeter 回應…", ephemeral=True)

    @bot.tree.command(name="pc_usage", description="今天的電腦使用時間與最常用程式（只存程式名稱）")
    async def pc_usage(i: discord.Interaction):
        await send(i, "usage")

    @bot.tree.command(name="pc_lock", description="遠端鎖定電腦")
    async def pc_lock(i: discord.Interaction):
        await send(i, "lock")

    @bot.tree.command(name="pc_screen_off", description="關閉螢幕（動滑鼠即喚醒）")
    async def pc_screen_off(i: discord.Interaction):
        await send(i, "screen_off")

    @bot.tree.command(name="pc_cleanup",
                      description="列出很久沒用、佔記憶體的程式（可考慮關閉）")
    async def pc_cleanup(i: discord.Interaction):
        await send(i, "cleanup")

    @bot.tree.command(name="daily_summary",
                      description="今日總結：專注、電腦使用、姿勢、M2、待辦（每天 22:00 也會自動送出）")
    async def daily_summary(i: discord.Interaction):
        await send(i, "summary")

    @bot.tree.command(name="backup_status",
                      description="smartlife.db 每日備份狀態（保留 7 天）與還原方式")
    async def backup_status(i: discord.Interaction):
        await send(i, "backup_status")

    @bot.tree.command(name="morning",
                      description="早安簡報：今天行程、待辦、M2、天氣預報、昨天專注分數（每天 08:00 自動）")
    async def morning_cmd(i: discord.Interaction):
        await send(i, "morning")

    @bot.tree.command(name="weekly_summary",
                      description="近 7 天總結（每週日 22:00 也會自動送出）")
    async def weekly_summary(i: discord.Interaction):
        await send(i, "weekly")

    @bot.tree.command(name="health",
                      description="系統體檢：服務、IoTtalk、M2、磁碟、備份、告警（一則訊息）")
    async def health_cmd(i: discord.Interaction):
        await send(i, "health")

    @bot.tree.command(name="calendar",
                      description="今明兩天行程（.env 的 CALENDAR_ICS；開始前 10 分鐘自動提醒）")
    async def calendar(i: discord.Interaction):
        await send(i, "calendar")

    @bot.tree.command(name="pc_disk",
                      description="C 槽被什麼佔滿：資源回收筒、下載、快取（只列出，不刪除）")
    async def pc_disk(i: discord.Interaction):
        await send(i, "disk")

    @bot.tree.command(name="pc_close",
                      description="關閉清單中的程式（正常關閉，會先詢問存檔）")
    async def pc_close(i: discord.Interaction, app: str):
        await send(i, "close", value=app[:64])

    @bot.tree.command(name="pc_clean",
                      description="清理 pip 快取／Temp／資源回收筒：預設只預覽，confirm:True 才真的清")
    async def pc_clean(i: discord.Interaction,
                       target: Literal["pip", "temp", "recycle", "test"],
                       confirm: bool = False):
        await send(i, "clean", value=target + (":confirm" if confirm else ""))

    @bot.tree.command(name="pc_limit",
                      description="分心網站每日上限（PC_DISTRACT_LIMIT 分鐘）與今天的使用量")
    async def pc_limit(i: discord.Interaction):
        await send(i, "limit")

    @bot.tree.command(name="pc_focus",
                      description="讀書工作區：最小化 Discord、LINE、Steam 等視窗（不關閉），off 還原")
    async def pc_focus(i: discord.Interaction, mode: Literal["on", "off"] = "on"):
        await send(i, "focus", value=mode)

    @bot.tree.command(name="pc_downloads",
                      description="下載資料夾的重複檔與舊安裝檔；confirm:True 把重複檔移到資源回收筒")
    async def pc_downloads(i: discord.Interaction, confirm: bool = False,
                           here: bool = False):
        await send(i, "downloads", value=("here" if here else "") +
                   (":confirm" if confirm else ""))

    @bot.tree.command(name="pc_startup",
                      description="開機自動啟動的程式清單（只列出）")
    async def pc_startup(i: discord.Interaction):
        await send(i, "startup")

    @bot.tree.command(name="life", description="生活紀錄：今天與近 7 天電腦時間的分類（開發、文書、溝通、娛樂…）")
    async def life_cmd(i: discord.Interaction):
        await send(i, "life")

    @bot.tree.command(name="pc_media",
                      description="背景播放控制（預設 Spotify）：狀態、播放、暫停、上一首、下一首")
    async def pc_media(i: discord.Interaction,
                       action: Literal["status", "play", "pause", "toggle",
                                       "next", "previous"] = "status",
                       app: str = "spotify"):
        await send(i, "media", value=f"{action}:{app.lower()[:20]}")

    @bot.tree.command(name="pc_volume", description="系統音量：查詢、設定 0–100、靜音")
    async def pc_volume(i: discord.Interaction, level: str = "status"):
        await send(i, "volume", value=level[:8])

    @bot.tree.command(name="pc_open", description="開啟允許清單內的程式（spotify、notepad、calculator…）")
    async def pc_open(i: discord.Interaction, app: str):
        await send(i, "open", value=app[:20])

    @bot.tree.command(name="pc_net", description="網路速度與連線最多的程式")
    async def pc_net(i: discord.Interaction):
        await send(i, "net")

    @bot.tree.command(name="pc_ls", description="列出目前資料夾（只讀；用 /pc_cd 切換）")
    async def pc_ls(i: discord.Interaction, path: str = ""):
        await send(i, "ls", value=path[:200])

    @bot.tree.command(name="pc_cd", description="切換 /pc_ls、/pc_downloads 使用的資料夾（..、子資料夾或完整路徑）")
    async def pc_cd(i: discord.Interaction, path: str):
        await send(i, "cd", value=path[:200])

    @bot.tree.command(name="pc_guard", description="專注時偵測分心程式（YouTube、遊戲等）並提醒")
    async def pc_guard(i: discord.Interaction, mode: Literal["on", "off"] = "on"):
        await send(i, "guard", value=mode)
