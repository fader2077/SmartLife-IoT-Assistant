"""Scenario automation (single controller in the bot process).

Every action is a normal command on the shared queue, so it travels
TimerBridge -> IoTtalk -> device; triggers are device events that already
came back through IoTtalk (event["kind"]).

  study mode : timer STUDY (blue light) + focus music + posture monitor + TTS
  study_done : (SmartTimer) -> break music + TTS
  break_done : -> stop music + TTS
  sleep      : (SmartTimer sleep, from /sleep or voice) -> stop music,
               stop posture monitor, PCAgent screen off after
               SLEEP_SCREEN_DELAY s ("off" = keep the screen on), TTS good night
  sedentary / posture_warning (PoseMonitor) -> TTS reminder
  fence_enter (TripLogger geofence) -> TTS welcome home
  pomodoro   : /pomodoro N -> study -> (study_done) short/long break ->
               (break_done) next study ... N rounds; /stop cancels. State in
               SQLite (kv "pomodoro") so a bot restart continues the cycle.
  quiet hours: no scene speech between QUIET_HOURS (default 23-7)
"""

import os
import json
import time
import asyncio
from datetime import datetime

import smart_timer as st

active = {"study": False}   # music reactions only for study mode sessions
SLEEP_SCREEN_DELAY = os.getenv("SLEEP_SCREEN_DELAY", "30")
AUTO_PAUSE = os.getenv("PC_AUTO_PAUSE", "1") == "1"   # away -> pause timer
QUIET_HOURS = None        # None = Dashboard 設定 / .env ("" = always speak); tests override
VOICE = os.getenv("SMARTLIFE_VOICE") == "1"
# study -> minimize chat / game windows, study over -> restore ("" = off,
# "on" = PC_FOCUS_HIDE apps, "test" = only the smartlife-test-window)
FOCUS_AUTO = os.getenv("PC_FOCUS_AUTO", "")
CPU_MEME = os.getenv("FUN_CPU_MEME", "1") == "1"   # retired TTS; default: Windows toast


def submit(action, channel, **kw):
    return asyncio.to_thread(st.submit, action, channel, **kw)


def quiet(hour=None):
    """True inside QUIET_HOURS ("23-7" wraps midnight)."""
    import settings
    qh = settings.get("QUIET_HOURS") if QUIET_HOURS is None else QUIET_HOURS
    if not qh:
        return False
    a, b = (int(x) for x in qh.split("-"))
    h = datetime.now().hour if hour is None else hour
    return (a <= h or h < b) if a > b else (a <= h < b)


async def say(channel, text):
    """Spoken (retired) or Windows toast through IoTtalk -> PCAgent."""
    if quiet():
        return                     # text still reaches Discord via the event
    if VOICE:
        await submit("speak", channel, target="voice", value=text)
    else:
        await submit("notify", channel, target="pc", value=text)


# ---------- pomodoro (state in SQLite kv so it survives a bot restart) ----------

def pomo_get():
    import summary
    v = summary.kv_get("pomodoro")
    return json.loads(v) if v else None


def pomo_set(p):
    import summary
    summary.kv_set("pomodoro", json.dumps(p) if p else "")


def pomo_label(p, phase):
    return f"🍅 番茄鐘 第 {p['k']}/{p['n']} 輪{phase}"


async def pomodoro_start(channel, rounds, study, short, long_):
    p = {"n": rounds, "k": 1, "study": study, "short": short, "long": long_,
         "channel": str(channel)}
    pomo_set(p)
    await submit("study", channel, seconds=study, label=pomo_label(p, "專注結束"))


async def pomodoro_step(kind, channel):
    """study_done -> break; break_done -> next study or finish; stopped -> cancel.
    Returns True when the pomodoro handled the event."""
    p = pomo_get()
    if not p:
        return False
    if kind == "stopped":
        pomo_set(None)
        return True
    if kind == "study_done":
        long_break = p["k"] % 4 == 0 or p["k"] == p["n"]
        await submit("break", channel, seconds=p["long" if long_break else "short"],
                     label=pomo_label(p, "休息結束" + (
                         "，番茄鐘完成 🎉" if p["k"] == p["n"] else "")))
        return True
    if kind == "break_done":
        if p["k"] >= p["n"]:
            pomo_set(None)
            return True
        p["k"] += 1
        pomo_set(p)
        await submit("study", channel, seconds=p["study"],
                     label=pomo_label(p, "專注結束"))
        return True
    return False


async def study_mode(channel, seconds):
    active["study"] = True
    await submit("study", channel, seconds=seconds)
    import settings
    await submit("play", channel, target="music", value=settings.get("FOCUS_TRACK"))
    await submit("start", channel, target="pose")
    if FOCUS_AUTO:
        active["focus"] = True
        await submit("focus", channel, target="pc", value=FOCUS_AUTO)
    m = seconds // 60
    await say(channel, f"讀書模式開始，專注 {m} 分鐘" if m else
              f"讀書模式開始，專注 {seconds} 秒")


# kind -> list of (action, kwargs) plus spoken text
REACTIONS = {
    "study_done": ([("play", {"target": "music", "value": "@break"})],
                   "專注時間結束，起來休息一下吧。"),
    "break_done": ([("stop", {"target": "music"})],
                   "休息結束，回來繼續加油。"),
    "sleep": ([("stop", {"target": "music"}), ("stop", {"target": "pose"})]
              + ([] if SLEEP_SCREEN_DELAY.lower() in ("", "off") else
                 [("screen_off", {"target": "pc",
                                  "value": int(SLEEP_SCREEN_DELAY)})]),
              "晚安，祝你好夢。"),
    "sedentary": ([], "你已經坐很久了，站起來伸展一下。"),
    "posture_warning": ([], "注意坐姿，背打直。"),
    "fence_enter": ([], "歡迎回家。"),
    # PCAgent: left the desk during study -> pause, back -> resume (no speech)
    "pc_away": ([("pause", {})], None),
    "pc_back": ([("resume", {})], None),
}


async def on_event(event, row):
    kind = event.get("kind")
    # stale events (e.g. after a restart) must not re-trigger scenes
    if kind is None or time.time() - event["timestamp"] > st.COMMAND_TTL:
        return
    channel = int(row["channel"])
    if kind in ("study_done", "break_done", "stopped"):
        await pomodoro_step(kind, channel)
    if kind in ("market_alert", "market_move"):  # MarketWatch -> Windows toast
        await say(channel, event.get("text", ""))
    if kind == "study_done":                     # study reward -> FunHub ticket
        await submit("reward", channel, target="fun")
    if kind == "pc_cpu" and CPU_MEME:            # PC Monitor -> FunHub meme
        await submit("meme", channel, target="fun", value="cpu")
    if kind in ("study_done", "stopped", "sleep") and active.get("focus"):
        active["focus"] = False                  # focus over: restore windows
        await submit("focus", channel, target="pc", value="off")
    if kind not in REACTIONS:
        return
    actions, text = REACTIONS[kind]
    if kind in ("pc_away", "pc_back") and not AUTO_PAUSE:
        return
    if kind in ("study_done", "break_done") and not active["study"]:
        actions = []          # plain /study: speak only, do not start music
    if kind in ("break_done", "sleep"):
        active["study"] = False
    for action, kw in actions:
        if kw.get("value") == "@break":           # Dashboard 設定 -> 休息音樂
            import settings
            kw = {**kw, "value": settings.get("BREAK_TRACK")}
        await submit(action, channel, **kw)
    if text:
        await say(channel, text)
    print("[Scene]", kind, flush=True)


def register_scenes(bot):
    import discord
    from discord import app_commands

    st.event_hooks.append(on_event)

    @bot.tree.command(name="pomodoro",
                      description="番茄鐘：專注／休息自動循環 N 輪（第 4 輪後長休息），/stop 取消")
    @app_commands.describe(demo_seconds="Demo 用：>0 時專注用此秒數，休息為其 1/3")
    async def pomodoro_cmd(
        i: discord.Interaction,
        rounds: app_commands.Range[int, 1, 8] = 4,
        minutes: app_commands.Range[int, 5, 90] = 25,
        short_break: app_commands.Range[int, 1, 30] = 5,
        long_break: app_commands.Range[int, 5, 60] = 15,
        demo_seconds: app_commands.Range[int, 0, 120] = 0
    ):
        if demo_seconds:
            await pomodoro_start(i.channel_id, rounds, demo_seconds,
                                 max(5, demo_seconds // 3), max(5, demo_seconds // 3))
        else:
            await pomodoro_start(i.channel_id, rounds, minutes * 60,
                                 short_break * 60, long_break * 60)
        await i.response.send_message(
            f"🍅 番茄鐘 {rounds} 輪已開始（命令經 IoTtalk 送到 SmartTimer）。", ephemeral=True)

    @bot.tree.command(name="study_mode",
                      description="一鍵讀書模式：計時＋藍燈＋專注音樂＋姿態監測＋語音")
    @app_commands.describe(demo_seconds="Demo 用秒數，>0 時取代 minutes")
    async def study_mode_cmd(
        i: discord.Interaction,
        minutes: app_commands.Range[int, 1, 180] = 25,
        demo_seconds: app_commands.Range[int, 0, 120] = 0
    ):
        await study_mode(i.channel_id, demo_seconds or minutes * 60)
        await i.response.send_message(
            "📚 讀書模式命令已送出至 IoTtalk（計時器、音樂、姿態監測、語音）。",
            ephemeral=True)
