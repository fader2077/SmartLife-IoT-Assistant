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
CMD_STALE = int(os.getenv("WATCHDOG_CMD_STALE", 60))
NAMES = {"timer": "SmartTimer", "music": "MusicPlayer", "pose": "PoseMonitor",
         "voice": "VoiceAssistant", "gps": "TripLogger"}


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
        found["m2"] = ("M2 氣象資料" + (f"已 {int(age // 60)} 分鐘" if age else "")
                       + "沒有經 IoTtalk 更新（檢查 Project 是否開啟、裝置是否綁定）")
    with st.database() as db:
        rows = db.execute(
            "SELECT DISTINCT json_extract(body, '$.target') t FROM timer_commands "
            "WHERE processed = 0 AND created BETWEEN ? AND ?",
            (now - st.COMMAND_TTL, now - CMD_STALE)).fetchall()
    for r in rows:
        name = NAMES.get(r["t"], r["t"])
        found["cmd:" + str(r["t"])] = (f"{name} 超過 {CMD_STALE} 秒沒有收到 IoTtalk 命令"
                                       "（檢查 DA 是否執行、Join 是否存在）")
    return found


def label(key):
    return "M2 氣象資料" if key == "m2" else NAMES.get(key[4:], key[4:]) + " 命令"


def register_watchdog(bot):
    from discord.ext import tasks
    import asyncio

    active = {}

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
        ch = channel()
        if not ch:
            return
        with st.database() as db:
            for k, text in now_bad.items():
                if k not in active:
                    st.notify_direct(db, ch, "⚠️ 資料過期告警：" + text,
                                     "watchdog", kind="stale", key=k)
            for k in set(active) - set(now_bad):
                st.notify_direct(db, ch, f"✅ 已恢復：{label(k)}重新經 IoTtalk 更新",
                                 "watchdog", kind="recovered", key=k)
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
