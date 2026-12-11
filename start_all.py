"""One-command launcher + supervisor for every SmartLife process on this PC.

  py start_all.py                 start everything that is not running, then
                                  keep it running (restart on crash)
  py start_all.py --skip pet,qwen leave some services out
  py start_all.py status          show what is running
  py start_all.py stop            stop every SmartLife process

A service counts as running if any process has its folder as working
directory and its script on the command line, so processes started by hand
are adopted, never duplicated (two DAs with one device_id must never run).
Crash restarts are announced through the normal event queue (Discord,
Dashboard, desktop pet). More than MAX_RESTARTS within RESTART_WINDOW s and
the service is left stopped with an alert, so a broken DA cannot loop.
"""

import os
import sys
import time
import subprocess
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent
VENV = lambda name: str(ROOT / f".venv-{name}" / "Scripts" / "python.exe")
LOGS = ROOT / "logs"
CHECK_SECONDS = 5
MAX_RESTARTS, RESTART_WINDOW = 5, 300

# name: (folder, python, script, restart on exit)
SERVICES = {
    "bot":             (".", "py", "bot.py", True),
    "dashboard":       (".", "py", "dashboard.py", True),
    "discordbridge":   ("discordbridge314833008", "py", "DAI.py", True),
    "m2":              ("m2hw7314833008", "py", "DAI.py", True),
    "weatherreceiver": ("weatherreceiver314833008_v2", "py", "DAI.py", True),
    "timerbridge":     ("timerbridge314833008", "py", "DAI.py", True),
    "smarttimer":      ("smarttimer314833008", "py", "DAI.py", True),
    "musicplayer":     ("musicplayer314833008", "py", "DAI.py", True),
    "pcagent":         ("pcagent314833008", "py", "DAI.py", True),
    "funhub":          ("funhub314833008", "py", "DAI.py", True),
    "market":          ("marketwatch314833008", "py", "DAI.py", True),
    "scene":           ("scenecontroller314833008", "py", "DAI.py", True),
    "info":            ("infohub314833008", "py", "DAI.py", True),
    "auto":            ("autoengine314833008", "py", "DAI.py", True),
    "remote":          ("remotecontrol314833008", "py", "DAI.py", True),
    "link":            ("smartlifelink314833008", "py", "DAI.py", True),
    "hsinchu":         ("hsinchuws314833008", "py", "DAI.py", True),
    "power":           ("powermeter314833008", "py", "DAI.py", True),
    "posemonitor":     ("posemonitor314833008", VENV("pose"), "DAI.py", True),
    # closing the pet from its menu is a choice, not a crash
    "pet":             (".", "py", "desktop_pet.py", False),
}
# SmartLife Desktop (2026-11-26): phone GPS, trip log, voice assistant and
# Qwen TTS are retired. Their folders and code stay as history; set
# SMARTLIFE_VOICE=1 / SMARTLIFE_GPS=1 to run them again.
if os.getenv("SMARTLIFE_GPS") == "1":
    SERVICES["triplogger"] = ("triplogger314833008", "py", "DAI.py", True)
    SERVICES["phonegps"] = ("phonegps314833008", "py", "DAI.py", True)
if os.getenv("SMARTLIFE_VOICE") == "1":
    SERVICES["voiceassistant"] = ("voiceassistant314833008", VENV("voice"), "DAI.py", True)
    SERVICES["qwen"] = (".", VENV("qwen"), "qwen_tts_server.py", True)


def snapshot():
    """{(cwd, script): [processes]} from one pass over the process table
    (reading another process's cwd is slow on Windows, so scan once)."""
    scripts = {v[2] for v in SERVICES.values()}
    found = {}
    for p in psutil.process_iter(["cmdline"]):
        try:
            args = p.info["cmdline"] or []
            hit = next((a for a in args[1:] if a in scripts), None)
            if hit:
                found.setdefault((p.cwd().lower(), hit), []).append(p)
        except (psutil.Error, TypeError):
            pass
    return found


def running(name, snap=None):
    folder, _, script, _ = SERVICES[name]
    snap = snapshot() if snap is None else snap
    return snap.get((str((ROOT / folder).resolve()).lower(), script), [])


LOG_MAX = int(os.getenv("LOG_MAX_MB", 5)) * 2**20
LOG_KEEP = 2


def rotate(log, max_bytes=LOG_MAX, keep=LOG_KEEP):
    """name.log -> name.log.1 -> ... -> name.log.<keep> when over max_bytes.
    A file still open by a running process cannot be renamed on Windows:
    skipped, it is rotated on that service's next start. -> rotated?"""
    try:
        if not log.exists() or log.stat().st_size <= max_bytes:
            return False
        for k in range(keep, 0, -1):
            src = log if k == 1 else log.with_name(f"{log.name}.{k - 1}")
            if src.exists():
                os.replace(src, log.with_name(f"{log.name}.{k}"))
        return True
    except OSError:
        return False


def rotate_all():
    LOGS.mkdir(exist_ok=True)
    return [p.name for p in sorted(LOGS.glob("*.log")) if rotate(p)]


def start(name):
    folder, exe, script, _ = SERVICES[name]
    LOGS.mkdir(exist_ok=True)
    log = LOGS / f"{name}.log"
    rotate(log)
    out = open(log, "a", encoding="utf-8")
    out.write(f"\n===== start {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n")
    out.flush()
    return subprocess.Popen(
        [exe, "-u", script], cwd=ROOT / folder, stdout=out,
        stderr=subprocess.STDOUT,
        env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        creationflags=subprocess.CREATE_NO_WINDOW)


def notify(text):
    """Post through the event queue; the bot delivers it to Discord."""
    try:
        import smart_timer as st
        ch = os.getenv("SMARTLIFE_CHANNEL_ID")
        with st.database() as db:
            if not ch:
                row = db.execute("SELECT channel FROM timer_commands WHERE "
                                 "channel != '' ORDER BY created DESC "
                                 "LIMIT 1").fetchone()
                ch = row["channel"] if row else None
            if ch:
                st.notify_direct(db, ch, text, "supervisor", kind="restart")
    except Exception as e:
        print("[notify failed]", repr(e), flush=True)


# Self-healing: a DA can be alive but deaf (2026-12-11: InfoHub's MQTT stalled
# for 5 min after a slow command; the process never exited, so the crash
# restart above did not help). A command that TimerBridge keeps sending but
# its device never claims means that device no longer hears IoTtalk.
TARGETS = {"timer": "smarttimer", "music": "musicplayer", "pc": "pcagent", "fun": "funhub",
           "market": "market", "scene": "scene", "info": "info", "auto": "auto",
           "station": "hsinchu", "pose": "posemonitor", "power": "power"}
# healed in about 50 s, so the restarted DA still gets the command (COMMAND_TTL
# 120 s); at 60 / 30 the test command expired 8 s before FunHub was back
DEAF_SECONDS, HEAL_EVERY, HEAL_GAP = 40, 10, 300


def deaf(now=None):
    """Targets with a command sent through IoTtalk for over DEAF_SECONDS
    that their device never claimed."""
    import smart_timer as st
    now = now or time.time()
    with st.database() as db:
        rows = db.execute("""
            SELECT DISTINCT coalesce(json_extract(body, '$.target'), 'timer') AS t
            FROM timer_commands WHERE processed = 0 AND acknowledged = 0
            AND last_sent IS NOT NULL AND created BETWEEN ? AND ?
        """, (now - st.COMMAND_TTL, now - DEAF_SECONDS)).fetchall()
    return {r["t"] for r in rows}


def to_heal(targets, names, healed, now):
    """Services to restart. Three or more deaf devices at once point at the
    sender (TimerBridge) or IoTtalk itself, not at each device."""
    if len(targets) >= 3:
        want = {"timerbridge"}
    else:
        want = {TARGETS[t] for t in targets if t in TARGETS}
    return sorted(n for n in want if n in names and now - healed.get(n, 0) > HEAL_GAP)


def heal(names, healed, now):
    targets = deaf(now)
    out = to_heal(targets, names, healed, now)
    if out and "timerbridge" in out:
        import watchdog
        if not watchdog.probe_iottalk()[0]:    # IoTtalk down: restarting helps nothing
            return []
    snap = snapshot()
    for n in out:
        procs = running(n, snap)
        if not procs:
            continue
        healed[n] = now
        msg = (f"🩹 {n} 程式還在跑，但 IoTtalk 送來的命令超過 {DEAF_SECONDS} 秒沒收到"
               f"（{'、'.join(sorted(targets))}），已自動重啟")
        print(msg, flush=True)
        notify(msg)
        for p in procs:
            try:
                p.kill()                       # the loop below starts it again
            except psutil.Error:
                pass
    return out


def supervise(names):
    children, history, given_up = {}, {n: [] for n in names}, set()
    healed, last_heal = {}, time.time()
    snap = snapshot()
    for n in names:
        if running(n, snap):
            print(f"[{n}] already running, adopted", flush=True)
        else:
            children[n] = start(n)
            print(f"[{n}] started", flush=True)
    while True:
        time.sleep(CHECK_SECONDS)
        if time.time() - last_heal > HEAL_EVERY:
            last_heal = time.time()
            try:
                heal(names, healed, last_heal)
            except Exception as e:             # never let healing stop supervising
                print("[heal failed]", repr(e), flush=True)
        snap = None
        for n in names:
            if n in given_up:
                continue
            own = children.get(n)
            if own and own.poll() is None:
                continue
            snap = snap or snapshot()
            if running(n, snap):    # started by hand, or launcher child
                continue
            code = own.returncode if own else None
            if own and code == 0 and not SERVICES[n][3]:
                print(f"[{n}] closed by the user, not restarted", flush=True)
                given_up.add(n)
                continue
            now = time.time()
            history[n] = [t for t in history[n] if now - t < RESTART_WINDOW]
            if len(history[n]) >= MAX_RESTARTS:
                given_up.add(n)
                msg = (f"⚠️ {n} 在 {RESTART_WINDOW // 60} 分鐘內重啟 "
                       f"{MAX_RESTARTS} 次仍失敗，已停止自動重啟，請查看 "
                       f"logs\\{n}.log")
                print(msg, flush=True)
                notify(msg)
                continue
            history[n].append(now)
            children[n] = start(n)
            msg = (f"🔁 {n} 已停止" + (f"（代碼 {code}）" if code is not None
                                       else "") + "，已自動重啟")
            print(msg, flush=True)
            if n != "bot":           # the bot itself delivers the message
                notify(msg)


def other_supervisors():
    """Other running `start_all.py` supervisors (not status/stop calls, not
    this process or its ancestors)."""
    # this process and every ancestor (py.exe launcher, the cmd.exe of the
    # logon .vbs whose command line also names start_all.py) are not "others"
    mine = {os.getpid()} | {q.pid for q in psutil.Process().parents()}
    out = []
    for p in psutil.process_iter(["cmdline"]):
        try:
            args = p.info["cmdline"] or []
            if p.pid not in mine and "start_all.py" in args and \
                    "stop" not in args and "status" not in args:
                out.append(p)
        except (psutil.Error, TypeError):
            pass
    # a py.exe launcher and its python.exe child are one supervisor
    pids = {p.pid for p in out}
    return [p for p in out if _ppid(p) not in pids]


def _ppid(p):
    try:
        return p.ppid()
    except psutil.Error:
        return None


def main(argv):
    skip = set()
    if "--skip" in argv:
        skip = set(argv[argv.index("--skip") + 1].split(","))
    unknown = skip - set(SERVICES)
    if unknown:
        sys.exit(f"unknown service: {', '.join(sorted(unknown))}")
    names = [n for n in SERVICES if n not in skip]
    snap = snapshot()
    if "status" in argv:
        for n in SERVICES:
            pids = [p.pid for p in running(n, snap)]
            print(f"{n:16} {'running ' + str(pids) if pids else 'stopped'}")
    elif "stop" in argv:
        # stop the supervisor first, or it would restart what we stop
        for p in other_supervisors():
            for q in [p] + p.children(recursive=False):
                try:
                    if "start_all.py" in (q.cmdline() or []):
                        q.kill()
                except psutil.Error:
                    pass
        for n in names:
            for p in running(n, snap):
                p.kill()
            print(f"[{n}] stopped")
    else:
        # autostart at logon + a manual start must not supervise twice
        if other_supervisors():
            print("已經有 start_all.py 監控在執行，這次不再啟動。")
            return
        done = rotate_all()
        if done:
            print("[logs] rotated:", ", ".join(done), flush=True)
        supervise(names)


if __name__ == "__main__":
    main(sys.argv[1:])
