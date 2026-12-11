"""Voice assistant intents: rule-based, only whitelisted structured commands.

parse(text) -> {"intent": ..., **args}  (pure, testable; no code execution)
register_assistant(bot, ...) executes intents in the bot process and
answers in Discord + spoken reply (voice target via IoTtalk).

Spotify is never controlled by voice (Spotify Developer Policy / AGENTS.md):
the assistant only points to /spotify (official link, played in the
official app by the user).
"""

import re

COLORS = {"紅": "red", "藍": "blue", "綠": "green", "黃": "yellow",
          "紫": "purple", "青": "cyan", "白": "white", "橘": "orange"}
CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "兩": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
# spoken names -> words in music file names
MUSIC_ALIASES = {"月光": "Moonlight", "貝多芬": "Beethoven", "蕭邦": "Chopin",
                 "圓舞曲": "Waltz", "華爾滋": "Waltz", "大圓舞曲": "Grande",
                 "專注": "focus", "休息": "break", "放鬆": "calm"}


SIMPLE = {"light_on", "light_off", "weather", "sleep", "snapshot", "posture",
          "pose_start", "pose_stop", "pose_demo", "todo_list"}
MUSIC = {"play", "pause", "resume", "stop", "next", "previous", "volume", "status"}


def validate(intent):
    """Whitelist + range checks shared by Dashboard and the LLM fallback.
    Returns a clean intent dict or None (nothing else can be executed)."""
    if not isinstance(intent, dict):
        return None
    k = intent.get("intent")
    try:
        if k in SIMPLE:
            return {"intent": k}
        if k == "light" and intent.get("color") in COLORS.values():
            return {"intent": k, "color": intent["color"]}
        if k == "brightness" and str(intent.get("value", "")).isdigit():
            return {"intent": k, "value": max(0, min(100, int(intent["value"])))}
        if k == "timer" and intent.get("action") in ("study", "break", "stop",
                                                     "timer", "pause", "resume"):
            m = int(intent.get("minutes") or 25)
            return {"intent": k, "action": intent["action"],
                    "minutes": max(1, min(180, m))}
        if k == "music" and intent.get("action") in MUSIC:
            out = {"intent": k, "action": intent["action"]}
            if intent["action"] == "volume":
                out["value"] = max(0, min(100, int(intent.get("value", 50))))
            elif intent["action"] == "play" and intent.get("value"):
                out["value"] = str(intent["value"])[:40]
            return out
        if k == "todo_add" and 0 < len(str(intent.get("title", ""))) <= 100:
            return {"intent": k, "title": str(intent["title"])}
        if k == "pomodoro":
            return {"intent": k,
                    "rounds": max(1, min(8, int(intent.get("rounds", 4)))),
                    "minutes": max(5, min(90, int(intent.get("minutes", 25)))),
                    "demo_seconds": max(0, min(120, int(intent.get("demo_seconds", 0))))}
        if k == "voice_wake":
            return {"intent": k, "on": bool(intent.get("on"))}
        if k == "pc" and intent.get("action") in ("status", "usage", "lock",
                                                  "screen_off", "cleanup",
                                                  "disk", "summary",
                                                  "backup_status", "weekly",
                                                  "calendar", "health",
                                                  "morning"):
            return {"intent": k, "action": intent["action"]}
        fun = {"tarot": r"(daily|three)(:bulb)?", "horoscope": r"|\w{2,4}",
               "lucky": r"bulb|nobulb", "gacha": r"((hsr|wuwa):)?(1|10)", "bag": r"", "cat": r"",
               "quiz": r"", "answer": r"[ABCD]",
               "meme": r"(cpu|study|bug|paper)|[^|]{0,40}\|[^|]{0,40}",
               # gacha admin page (local owner): rates %, next results, UP, tickets, own cards
               "admin_rates": r"reset|\d{1,3}(\.\d+)?,\d{1,3}(\.\d+)?,\d{1,3}(\.\d+)?",
               "admin_force": r"clear|[^|]{1,14}(\|[^|]{1,14}){0,49}", "admin_featured": r"[^|]{0,14}",
               "admin_tickets": r"-?\d{1,5}", "admin_card_add": r"[345]\|[^|]{1,14}\|[0-9a-f]{16}\.png",
               "admin_card_del": r"[^|]{1,14}"}
        mk = {"price": r"[A-Za-z0-9]{0,20}", "history": r"[A-Za-z0-9]{1,20}:\d{1,3}",
              "watch": r"[A-Za-z0-9]{1,20}", "unwatch": r"[A-Za-z0-9]{1,20}",
              "alerts": r"", "alert_delete": r"\d{1,6}",
              "alert": r"(stock:[A-Za-z0-9.\-]{1,12}|[A-Za-z0-9]{1,20}):(above|below):\d+(\.\d+)?",
              "all": r"", "stock": r"[A-Za-z0-9.\-]{0,12}",
              "stock_history": r"[A-Za-z0-9.\-]{1,12}:\d{1,3}",
              "stock_watch": r"[A-Za-z0-9.\-]{1,12}", "stock_unwatch": r"[A-Za-z0-9.\-]{1,12}"}
        sc = {"scene": r"(study|lab|meeting|game|rest|sleep)(:dry)?",
              "workspace": r"(coding|research|test)(:dry)?", "scenes": r""}
        if k == "scene" and intent.get("action") in sc and re.fullmatch(
                sc[intent["action"]], str(intent.get("value", ""))):
            return {"intent": k, "action": intent["action"],
                    "value": str(intent.get("value", ""))}
        if k == "info" and intent.get("action") == "ask" and re.fullmatch(
                r"[^\x00-\x1f]{1,200}", str(intent.get("value", ""))):
            return {"intent": k, "action": "ask", "value": str(intent["value"]).strip()}
        if k == "info" and intent.get("action") in (
                "weather", "quake", "rate", "news", "train", "hsr", "bus", "book", "concert", "game") and \
                re.fullmatch(r"[\w\s,，:：→>/\-]{0,40}", str(intent.get("value", ""))):
            return {"intent": k, "action": intent["action"],
                    "value": str(intent.get("value", "")).strip()}
        if k == "power" and intent.get("action") in ("status", "price", "limit", "week") and re.fullmatch(
                r"(auto|[0-9]{1,4}(\.[0-9]{1,2})?)?", str(intent.get("value", ""))):
            return {"intent": k, "action": intent["action"], "value": str(intent.get("value", ""))}
        if k == "auto" and intent.get("action") in ("flow", "stop", "flows", "rules") and re.fullmatch(
                r"([a-z0-9_]{1,20}(:dry)?)?", str(intent.get("value", ""))):
            return {"intent": k, "action": intent["action"], "value": str(intent.get("value", ""))}
        if k == "market" and intent.get("action") in mk and re.fullmatch(
                mk[intent["action"]], str(intent.get("value", ""))):
            return {"intent": k, "action": intent["action"],
                    "value": str(intent.get("value", ""))}
        if k == "fun" and intent.get("action") in fun and re.fullmatch(
                fun[intent["action"]], str(intent.get("value", ""))):
            return {"intent": k, "action": intent["action"],
                    "value": str(intent.get("value", ""))}
        if k == "pc" and intent.get("action") in ("limit", "startup", "net", "life", "defender"):
            return {"intent": k, "action": intent["action"]}
        val = str(intent.get("value", "status"))
        if k == "pc" and (
                intent.get("action") == "media" and re.fullmatch(
                    r"(status|play|pause|toggle|next|previous)(:[a-z0-9]{1,20})?", val)
                or intent.get("action") == "volume" and re.fullmatch(
                    r"status|mute|unmute|100|[1-9]?[0-9]", val)
                or intent.get("action") in ("notify", "open", "ls", "cd")
                and 0 < len(val) <= 200):
            return {"intent": k, "action": intent["action"], "value": val}
        safe = {"clean": ("pip", "temp", "recycle", "test", "test:confirm"),
                "focus": ("on", "off", "test"),
                "downloads": ("", "test", "test:confirm")}
        if k == "pc" and intent.get("action") in safe and \
                str(intent.get("value", "")) in safe[intent["action"]]:
            return {"intent": k, "action": intent["action"],
                    "value": str(intent.get("value", ""))}
        if k == "pc" and intent.get("action") == "close" and \
                0 < len(str(intent.get("value", ""))) <= 64:
            return {"intent": k, "action": "close", "value": str(intent["value"])}
        if k == "pose_snooze":
            return {"intent": k,
                    "minutes": max(0, min(240, int(intent.get("minutes", 30))))}
        if k == "forecast":
            return {"intent": k, "day": 0 if int(intent.get("day", 1)) == 0 else 1}
    except (TypeError, ValueError):
        return None
    return None


# Frequent STT homophone errors measured in docs/voice_eval.md (synthetic speech)
HOMOPHONES = {"呆半": "待辦", "呆伴": "待辦", "呆板": "待辦", "該辦": "待辦",
              "代辦": "待辦", "消防": "蕭邦", "消邦": "蕭邦", "樂光": "月光",
              "聽指": "停止", "修行以下": "休息一下"}


def normalize(text):
    for wrong, right in HOMOPHONES.items():
        text = text.replace(wrong, right)
    return text


def cn_number(s):
    """'25' / '二十五' / '十' / '一百' -> int, else None."""
    s = s.strip()
    if s.isdigit():
        return int(s)
    if not s or any(c not in CN_DIGITS and c not in "十百" for c in s):
        return None
    total, num = 0, 0
    for c in s:
        if c in CN_DIGITS:
            num = CN_DIGITS[c]
        elif c == "十":
            total += (num or 1) * 10
            num = 0
        elif c == "百":
            total += (num or 1) * 100
            num = 0
    return total + num


def find_number(text):
    m = re.search(r"(\d+|[零〇一二兩三四五六七八九十百]+)", text)
    return cn_number(m.group(1)) if m else None


def parse(text):
    t = normalize(re.sub(r"[\s，。！？,.!?、《》\"]", "", text or ""))
    if not t:
        return {"intent": "empty"}
    # "如果 CO2 超過 1000 就提醒我通風" / "規則：…就…" -> AutoEngine rule (via IoTtalk)
    if re.match(r"(新增)?規則|(如果|當|假如|要是).+就", t):
        return {"intent": "auto_rule", "text": str(text).strip()[:100]}
    n = find_number(t.replace("百分之", "").replace("%", "").replace("一下", "").replace("一首", ""))

    if "spotify" in t.lower() or "思播" in t:
        return {"intent": "spotify"}

    # music
    if any(k in t for k in ("音樂", "歌", "播放", "下一首", "上一首", "音量")):
        if "下一首" in t:
            return {"intent": "music", "action": "next"}
        if "上一首" in t:
            return {"intent": "music", "action": "previous"}
        if "暫停" in t:
            return {"intent": "music", "action": "pause"}
        if "繼續" in t:
            return {"intent": "music", "action": "resume"}
        if "停" in t or "關掉" in t:
            return {"intent": "music", "action": "stop"}
        if "音量" in t and n is not None:
            return {"intent": "music", "action": "volume", "value": min(n, 100)}
        if "播放" in t or "放" in t:
            name = re.sub(r".*播放|音樂|歌曲|一首|的歌|一下", "", t)
            for zh, en in MUSIC_ALIASES.items():
                if zh in name:
                    return {"intent": "music", "action": "play", "value": en}
            return {"intent": "music", "action": "play",
                    "value": name or None}

    # light
    if "燈" in t or "亮度" in t:
        if "亮度" in t and n is not None:
            return {"intent": "brightness", "value": min(n, 100)}
        for zh, color in COLORS.items():
            if zh in t:
                return {"intent": "light", "color": color}
        if "關" in t:
            return {"intent": "light_off"}
        if "開" in t:
            return {"intent": "light_on"}

    # forecast for the user's area (Open-Meteo), before the M2 rule
    if ("預報" in t or "下雨" in t or "帶傘" in t or
            ("明天" in t and ("天氣" in t or "溫度" in t))):
        return {"intent": "forecast", "day": 1 if "明天" in t else 0}

    # weather (remote M2 station, never "your room")
    if any(k in t for k in ("溫度", "濕度", "天氣", "二氧化碳", "空氣")):
        return {"intent": "weather"}

    # study timer
    if any(k in t for k in ("計時", "讀書", "專注", "番茄")):
        if "暫停" in t:
            return {"intent": "timer", "action": "pause"}
        if "繼續" in t:
            return {"intent": "timer", "action": "resume"}
    if "讀書" in t or "專注" in t or "番茄" in t:
        if "停" in t or "結束" in t:
            return {"intent": "timer", "action": "stop"}
        return {"intent": "timer", "action": "study", "minutes": n or 25}
    if "休息" in t:
        return {"intent": "timer", "action": "break", "minutes": n or 5}
    if "剩" in t and ("時間" in t or "多久" in t or "幾分" in t):
        return {"intent": "timer", "action": "timer"}
    if ("停止" in t or "取消" in t) and "計時" in t:
        return {"intent": "timer", "action": "stop"}

    # todos
    m = re.search(r"(?:新增|加入|增加)待辦(?:事項)?(.+)", t)
    if m:
        return {"intent": "todo_add", "title": m.group(1)}
    if "待辦" in t:
        return {"intent": "todo_list"}

    if "睡覺" in t or "晚安" in t or "睡前" in t:
        return {"intent": "sleep"}
    if "拍照" in t or "拍張照" in t:
        return {"intent": "snapshot"}
    if "姿勢" in t or "坐姿" in t:
        return {"intent": "posture"}

    return {"intent": "unknown", "text": t}


# =================================
# Execution in the bot process
# =================================

def weather_text(path, now=None):
    """Spoken summary of the remote M2 station; stale data (>30 s) is said so."""
    import json
    import time
    now = now or time.time()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "目前沒有 M2 氣象資料。"
    parts = []
    for key, name, unit in (("temperature", "溫度", "度"),
                            ("humidity", "濕度百分之", ""),
                            ("co2", "二氧化碳", "ppm")):
        e = data.get(key) or {}
        try:
            if 0 <= now - float(e["timestamp"]) <= 30:
                v = float(e["value"])
                parts.append(f"{name}{v:.0f}{unit}" if unit != "度"
                             else f"{name}{v:.1f}{unit}")
        except (KeyError, TypeError, ValueError):
            pass
    if not parts:
        return "M2 氣象資料已過期，暫時無法播報。"
    return "M2 氣象站目前" + "，".join(parts) + "。"


def register_assistant(bot, state, save_state, rgb):
    import os
    import asyncio
    from typing import Literal
    import discord
    from discord import app_commands
    import smart_timer as st

    owner_env = os.getenv("SMARTLIFE_OWNER_ID") or "voice"

    async def execute(intent, channel_id, owner):
        """Run one parsed intent; returns the reply text (spoken + posted)."""
        k = intent["intent"]
        submit = lambda *a, **kw: asyncio.to_thread(st.submit, *a, **kw)

        if k == "auto_rule":
            await submit("rule_add", channel_id, target="auto", value=intent["text"])
            return "規則句子已送到 AutoEngine（經 IoTtalk）解析，結果會貼在這裡。"

        if k == "light":
            state["color"] = rgb[intent["color"]]
            state["brightness"] = state["brightness"] or 1.0
            save_state()
            return f"好的，燈光改成{[z for z, c in COLORS.items() if c == intent['color']][0]}色。"
        if k == "light_on":
            state["brightness"] = 1.0
            save_state()
            return "已開燈。"
        if k == "light_off":
            state["brightness"] = 0.0
            save_state()
            return "已關燈。"
        if k == "brightness":
            state["brightness"] = intent["value"] / 100
            save_state()
            return f"亮度調到百分之{intent['value']}。"
        if k == "weather":
            return weather_text(st.DATA / "weather_state.json")
        if k == "forecast":
            import forecast
            return await asyncio.to_thread(forecast.summary, intent.get("day", 1))
        if k == "timer" and intent["action"] == "study":
            import scenes
            await scenes.study_mode(channel_id, intent["minutes"] * 60)
            return f"讀書模式開始：{intent['minutes']} 分鐘，燈光、音樂和姿態監測一起啟動。"
        if k == "timer":
            a = intent["action"]
            await submit(a, channel_id, seconds=intent.get("minutes", 0) * 60)
            return {"study": f"開始專注 {intent.get('minutes')} 分鐘，加油！",
                    "break": f"休息 {intent.get('minutes')} 分鐘。",
                    "stop": "已停止計時。",
                    "pause": "計時暫停。", "resume": "計時繼續。",
                    "timer": "我查一下剩餘時間。"}[a]
        if k == "music":
            await submit(intent["action"], channel_id, target="music",
                         value=intent.get("value"))
            return {"play": "好的，播放音樂。", "pause": "音樂暫停。",
                    "resume": "繼續播放。", "stop": "音樂停止。",
                    "next": "下一首。", "previous": "上一首。",
                    "volume": f"音量調到 {intent.get('value')}。",
                    "status": "查詢播放器狀態。"
                    }[intent["action"]]
        if k == "todo_add":
            tid = await asyncio.to_thread(st.todo_add, owner, intent["title"])
            return f"已新增待辦第 {tid} 項：{intent['title']}。"
        if k == "todo_list":
            rows = await asyncio.to_thread(st.todo_list, owner)
            return ("你的待辦有：" + "、".join(r["title"] for r in rows) + "。"
                    if rows else "目前沒有未完成的待辦。")
        if k == "sleep":
            await submit("sleep", channel_id)
            return "晚安，已進入睡前模式。"
        if k == "snapshot":
            await submit("snapshot", channel_id, target="pose")
            return "好，幫你拍一張姿態照片。"
        if k == "posture":
            await submit("status", channel_id, target="pose")
            return "我查一下目前姿態。"
        if k == "spotify":
            return ("Spotify 不支援語音控制，請在 Discord 輸入 /spotify "
                    "用官方 App 開啟歌單。")
        if k == "empty":
            return "沒有聽到聲音，請再說一次。"
        return "抱歉，我聽不懂這個指令。"

    async def handle(text, channel_id, owner, speak=True):
        intent = parse(text)
        via_llm = False
        if intent["intent"] == "unknown":
            # rules failed: ask the LLM, then whitelist its JSON
            import llm
            raw = await asyncio.to_thread(llm.classify, text)
            checked = validate(raw) if raw else None
            if checked and str(checked.get("action", "")).startswith("admin_"):
                checked = None          # gacha admin only from the Dashboard, never from AI text
            if checked:
                intent, via_llm = checked, True
        reply = await execute(intent, channel_id, owner)
        if via_llm:
            reply = "（AI 理解）" + reply
        channel = bot.get_channel(channel_id) or \
            await bot.fetch_channel(channel_id)
        await channel.send(f"🗣️ 「{text}」\n🤖 {reply}",
                           allowed_mentions=discord.AllowedMentions.none())
        import scenes
        if speak and scenes.VOICE:
            await asyncio.to_thread(st.submit, "speak", channel_id,
                                    target="voice", value=reply)
        return intent, reply

    async def on_voice_event(event, row):
        # transcript arrived from the VoiceAssistant DA through IoTtalk
        if event.get("source") == "voice" and "transcript" in event:
            await handle(event["transcript"], int(row["channel"]), owner_env)

    st.event_hooks.append(on_voice_event)

    # ---- Web Dashboard requests: same executor, same IoTtalk paths ----
    from discord.ext import tasks

    def take_ui_requests():
        with st.database() as db:
            rows = db.execute("SELECT id, intent, created FROM ui_requests "
                              "WHERE done = 0 ORDER BY id LIMIT 5").fetchall()
            db.executemany("UPDATE ui_requests SET done = 1 WHERE id = ?",
                           [(r["id"],) for r in rows])
            last = db.execute("SELECT channel FROM timer_commands "
                              "ORDER BY created DESC LIMIT 1").fetchone()
        return rows, (os.getenv("SMARTLIFE_CHANNEL_ID") or
                      (last["channel"] if last else None))

    @tasks.loop(seconds=1)
    async def ui_loop():
        import json
        import time
        rows, channel = await asyncio.to_thread(take_ui_requests)
        for r in rows:
            try:
                if not channel or time.time() - r["created"] > 60:
                    continue                      # stale or nowhere to reply
                intent = json.loads(r["intent"])
                cid = int(channel)
                if intent["intent"] == "text":
                    await handle(intent["text"], cid, owner_env)
                    continue
                if intent["intent"] == "pomodoro":
                    import scenes
                    d, m = intent["demo_seconds"], intent["minutes"]
                    await scenes.pomodoro_start(
                        cid, intent["rounds"], d or m * 60,
                        max(5, d // 3) if d else 300, max(5, d // 3) if d else 900)
                    reply = f"🍅 番茄鐘 {intent['rounds']} 輪已開始。"
                elif intent["intent"] == "voice_wake":
                    await asyncio.to_thread(st.submit, "wake", cid,
                                            target="voice",
                                            value="on" if intent["on"] else "off")
                    reply = "喚醒詞" + ("開啟" if intent["on"] else "關閉") + "命令已送出。"
                elif intent["intent"] == "pose_snooze":
                    await asyncio.to_thread(st.submit, "snooze", cid,
                                            target="pose",
                                            value=intent["minutes"])
                    reply = f"姿態提醒暫停 {intent['minutes']} 分鐘命令已送出。"
                elif intent["intent"] == "scene":
                    await asyncio.to_thread(st.submit, intent["action"], cid,
                                            target="scene", value=intent["value"])
                    reply = "情境指令已送出，等待 SceneController 回應。"
                elif intent["intent"] == "auto":
                    await asyncio.to_thread(st.submit, intent["action"], cid,
                                            target="auto", value=intent["value"])
                    reply = "自動化指令已送出，等待 AutoEngine 回應。"
                elif intent["intent"] == "info":
                    await asyncio.to_thread(st.submit, intent["action"], cid,
                                            target="info", value=intent["value"])
                    reply = "資訊查詢已送出，等待 InfoHub 回應。"
                elif intent["intent"] == "power":
                    await asyncio.to_thread(st.submit, intent["action"], cid,
                                            target="power", value=intent["value"])
                    reply = "用電指令已送出，等待 PowerMeter 回應。"
                elif intent["intent"] == "market":
                    await asyncio.to_thread(st.submit, intent["action"], cid,
                                            target="market", value=intent["value"])
                    reply = "行情指令已送出，等待 MarketWatch 回應。"
                elif intent["intent"] == "fun":
                    await asyncio.to_thread(st.submit, intent["action"], cid,
                                            target="fun", value=intent["value"])
                    reply = "FunHub 指令已送出，等待回應。"
                elif intent["intent"] == "pc":
                    await asyncio.to_thread(st.submit, intent["action"], cid,
                                            target="pc",
                                            value=intent.get("value"))
                    reply = "電腦指令已送出，等待 PCAgent 回應。"
                elif intent["intent"] == "pose_demo":
                    await asyncio.to_thread(st.submit, "start", cid,
                                            target="pose", value="demo")
                    reply = "姿態監測（示範影片）啟動命令已送出。"
                elif intent["intent"] in ("pose_start", "pose_stop"):
                    await asyncio.to_thread(
                        st.submit, intent["intent"][5:], cid, target="pose")
                    reply = "姿態監測" + ("啟動" if intent["intent"] ==
                                        "pose_start" else "停止") + "命令已送出。"
                else:
                    reply = await execute(intent, cid, owner_env)
                ch = bot.get_channel(cid) or await bot.fetch_channel(cid)
                await ch.send(f"🖥️ Dashboard：{reply}",
                              allowed_mentions=discord.AllowedMentions.none())
                import scenes                  # spoken echo respects QUIET_HOURS
                if scenes.VOICE:               # the Dashboard already shows it
                    await scenes.say(cid, reply)
            except Exception as e:
                print("[Dashboard Request Error]", repr(e))

    @bot.listen("on_ready")
    async def start_ui_loop():
        if not ui_loop.is_running():
            ui_loop.start()

    async def send(i, action, **extra):
        await asyncio.to_thread(st.submit, action, i.channel_id,
                                target="voice", **extra)
        await i.response.send_message(
            "已送出命令至 IoTtalk，等待 VoiceAssistant 回應…", ephemeral=True)

    @bot.tree.command(name="ask",
                      description="文字指令（規則優先，LLM 只做選配的解析）")
    async def ask(i: discord.Interaction, text: str):
        await i.response.send_message("處理中…", ephemeral=True)
        await handle(text[:100], i.channel_id, str(i.user.id), speak=False)

    @bot.tree.command(name="forecast", description="今天／明天天氣預報（Open-Meteo）")
    async def forecast_cmd(i: discord.Interaction,
                           day: Literal["today", "tomorrow"] = "tomorrow"):
        import forecast
        await i.response.defer(ephemeral=True)
        text = await asyncio.to_thread(forecast.summary,
                                       0 if day == "today" else 1)
        await i.followup.send("🌦️ " + text, ephemeral=True)

    import scenes
    if not scenes.VOICE:               # SmartLife Desktop: voice retired
        return

    @bot.tree.command(name="voice_listen",
                      description="讓電腦麥克風聆聽一句語音指令（秒）")
    async def voice_listen(i: discord.Interaction,
                           seconds: app_commands.Range[int, 2, 10] = 5):
        await send(i, "listen", value=seconds)

    @bot.tree.command(name="voice_wake",
                      description="喚醒詞開關（說 hey jarvis 後直接下指令；只在本機判斷）")
    async def voice_wake(i: discord.Interaction,
                         mode: Literal["on", "off"] = "on"):
        await send(i, "wake", value=mode)

    @bot.tree.command(name="voice_text", description="以文字測試語音指令")
    async def voice_text(i: discord.Interaction, text: str):
        await i.response.send_message("處理中…", ephemeral=True)
        await handle(text[:100], i.channel_id, str(i.user.id))

    @bot.tree.command(name="voice_say", description="用喇叭唸出一段文字（TTS 測試）")
    async def voice_say(i: discord.Interaction, text: str):
        await send(i, "speak", value=text[:200])

    @bot.tree.command(name="voice_persona",
                      description="語音角色：normal 女聲／coach 熱血教練／keynote 科技發表（原創風格）")
    async def voice_persona(i: discord.Interaction,
                            persona: Literal["normal", "coach", "keynote"]):
        await send(i, "persona", value=persona)
