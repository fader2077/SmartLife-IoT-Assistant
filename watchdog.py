"""Data-staleness watchdog: notices when IoTtalk stops moving data.

Two passive signals, no extra IoTtalk traffic:
  m2       : M2 -> IoTtalk -> WeatherReceiver stream older than M2_STALE s
             (continuous, so it also catches a server reset / project off).
  commands : a queued command not claimed by its device for CMD_STALE s
             (TimerBridge IDF -> IoTtalk -> device ODF path broken, or the
             device DA is not running).

The bot alerts once per outage and once on recovery, through the normal
event queue (Discord + Dashboard + desktop pet see the same message).
"""

import os
import time
import json

import smart_timer as st

M2_STALE = int(os.getenv("WATCHDOG_M2_STALE", 120))
CO2_HIGH = float(os.getenv("WATCHDOG_CO2_HIGH", 1000))   # ppm; set low for a demo
CO2_CLEAR = CO2_HIGH * 0.9                               # hysteresis
CMD_STALE = int(os.getenv("WATCHDOG_CMD_STALE", 60))
# Silent round-trip ping through IoTtalk to every command device. Catches a
# server reset that drops project bindings even when nobody sends commands
# (2026-11-25: only M2 noticed, 18 h later). 0 = off.
PING_EVERY = int(os.getenv("WATCHDOG_PING_EVERY", 600))
PING_TARGETS = os.getenv("WATCHDOG_PING_TARGETS",
                         "timer,music,pose,voice,pc").split(",")
NAMES = {"timer": "SmartTimer", "music": "MusicPlayer", "pose": "PoseMonitor",
         "voice": "VoiceAssistant", "gps": "TripLogger",
         "pc": "PCAgent"}


def problems(now=None):
    """{key: text} for every stale data path right now."""
    now = now or time.time()
    found = {}
    try:
        w = json.loads((st.DATA / "weather_state.json").read_text("utf-8"))
        age = now - max(v.get("timestamp", 0) for v in w.values())
    except (OSError, ValueError):
        age = None
    if age is None or age > M2_STALE:
        found["m2"] = ("M2 氣象資料" + ((f"已 {int(age // 60)} 分鐘" if age >= 60 else f"已 {int(age)} 秒")
                                       if age else "")
                       + "沒有經 IoTtalk 更新（檢查 Project 是否開啟、裝置是否綁定）")
    with st.database() as db:
        rows = db.execute(
            "SELECT DISTINCT json_extract(body, '$.target') t FROM timer_commands "
            "WHERE processed = 0 AND created BETWEEN ? AND ?",
            (now - st.COMMAND_TTL, now - CMD_STALE)).fetchall()
    for r in rows:
        name = NAMES.get(r["t"], r["t"])
        found["cmd:" + str(r["t"])] = (f"{name} 超過 {CMD_STALE} 秒沒有收到 IoTtalk 命令"
                                       "（檢查 DA 是否執行、Join 是否存在、"
                                       "裝置是否仍綁定在 Project）")
    return found


def environment(now=None, active=False):
    """{"env:co2": text} while the fresh M2 CO2 reading is high. active = the
    reminder is already on (clears only below CO2_CLEAR, no flapping).
    None = no fresh reading: unknown, so the caller keeps the current state
    (a stale M2 must not be reported as "CO2 back to normal")."""
    now = now or time.time()
    try:
        c = json.loads((st.DATA / "weather_state.json").read_text("utf-8"))["co2"]
    except (OSError, ValueError, KeyError):
        return None
    if now - c.get("timestamp", 0) > M2_STALE:
        return None                   # stale data is the staleness alert's job
    v = float(c["value"])
    if v > CO2_HIGH or (active and v > CO2_CLEAR):
        return {"env:co2": f"M2 站點 CO₂ {v:.0f} ppm，高於 {CO2_HIGH:.0f} ppm"
                           "（M2 實際位置未確認，不代表你房間的空氣）"}
    return {}


def ping_due(last, now):
    """Targets to ping now; last = {target: ts of last ping}."""
    if PING_EVERY <= 0:
        return []
    return [t for t in PING_TARGETS if now - last.get(t, 0) >= PING_EVERY]


def delivered(target):
    """True once the newest command for target was claimed by its device.
    A command that merely expired (TTL) is not a recovery."""
    with st.database() as db:
        r = db.execute("SELECT processed FROM timer_commands "
                       "WHERE json_extract(body, '$.target') IS ? "
                       "ORDER BY created DESC LIMIT 1", (target,)).fetchone()
    return bool(r and r["processed"])


def label(key):
    if key == "env:co2":
        return "M2 CO₂"
    return "M2 氣象資料" if key == "m2" else NAMES.get(key[4:], key[4:]) + " 命令"


def register_watchdog(bot):
    from discord.ext import tasks
    import asyncio

    active = {}
    pinged = {}

    def channel():
        env = os.getenv("SMARTLIFE_CHANNEL_ID")
        if env:
            return env
        with st.database() as db:
            row = db.execute("SELECT channel FROM timer_commands "
                             "ORDER BY created DESC LIMIT 1").fetchone()
        return row["channel"] if row else None

    def step():
        now_bad = problems()
        env = environment(active="env:co2" in active)
        if env is None:               # unknown: keep the reminder as it was
            env = {k: v for k, v in active.items() if k.startswith("env:")}
        now_bad.update(env)
        ch = channel()
        if not ch:
            return
        now = time.time()
        for t in ping_due(pinged, now):
            st.submit("ping", ch, target=t)
            pinged[t] = now
        with st.database() as db:
            for k, text in now_bad.items():
                if k not in active:
                    env = k.startswith("env:")
                    st.notify_direct(db, ch, ("🌬️ 環境提醒：" if env else
                                              "⚠️ 資料過期告警：") + text,
                                     "watchdog", kind="env" if env else "stale",
                                     key=k)
            for k in set(active) - set(now_bad):
                if k.startswith("cmd:") and not delivered(k[4:]):
                    now_bad[k] = active[k]      # expired, not fixed: stay quiet
                    continue
                text = (f"✅ {label(k)} 已回到 {CO2_CLEAR:.0f} ppm 以下"
                        if k.startswith("env:") else
                        f"✅ 已恢復：{label(k)}重新經 IoTtalk 更新")
                st.notify_direct(db, ch, text, "watchdog",
                                 kind="recovered", key=k)
        active.clear()
        active.update(now_bad)

    @tasks.loop(seconds=30)
    async def watch_loop():
        try:
            await asyncio.to_thread(step)
        except Exception as e:
            print("[Watchdog Error]", repr(e))

    @bot.listen("on_ready")
    async def start_watchdog():
        if not watch_loop.is_running():
            watch_loop.start()


if __name__ == "__main__":
    print(problems() or "all data paths fresh")
