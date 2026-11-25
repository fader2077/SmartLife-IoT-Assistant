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
"""

import os
import time
import asyncio

import smart_timer as st

active = {"study": False}   # music reactions only for study mode sessions
FOCUS_TRACK = os.getenv("FOCUS_TRACK", "Moonlight")
BREAK_TRACK = os.getenv("BREAK_TRACK", "Waltz_Op69")
SLEEP_SCREEN_DELAY = os.getenv("SLEEP_SCREEN_DELAY", "30")
AUTO_PAUSE = os.getenv("PC_AUTO_PAUSE", "1") == "1"   # away -> pause timer


def submit(action, channel, **kw):
    return asyncio.to_thread(st.submit, action, channel, **kw)


async def say(channel, text):
    await submit("speak", channel, target="voice", value=text)


async def study_mode(channel, seconds):
    active["study"] = True
    await submit("study", channel, seconds=seconds)
    await submit("play", channel, target="music", value=FOCUS_TRACK)
    await submit("start", channel, target="pose")
    m = seconds // 60
    await say(channel, f"讀書模式開始，專注 {m} 分鐘" if m else
              f"讀書模式開始，專注 {seconds} 秒")


# kind -> list of (action, kwargs) plus spoken text
REACTIONS = {
    "study_done": ([("play", {"target": "music", "value": BREAK_TRACK})],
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
    if kind not in REACTIONS:
        return
    # stale events (e.g. after a restart) must not re-trigger scenes
    if time.time() - event["timestamp"] > st.COMMAND_TTL:
        return
    channel = int(row["channel"])
    actions, text = REACTIONS[kind]
    if kind in ("pc_away", "pc_back") and not AUTO_PAUSE:
        return
    if kind in ("study_done", "break_done") and not active["study"]:
        actions = []          # plain /study: speak only, do not start music
    if kind in ("break_done", "sleep"):
        active["study"] = False
    for action, kw in actions:
        await submit(action, channel, **kw)
    if text:
        await say(channel, text)
    print("[Scene]", kind, flush=True)


def register_scenes(bot):
    import discord
    from discord import app_commands

    st.event_hooks.append(on_event)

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
