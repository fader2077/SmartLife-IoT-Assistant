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
import socket
import urllib.request
import urllib.error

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
                         "timer,music,pose,pc,fun,market,scene,info,auto" + (",voice" if os.getenv("SMARTLIFE_VOICE") == "1"
                         else "")).split(",")
NAMES = {"timer": "SmartTimer", "music": "MusicPlayer", "pose": "PoseMonitor",
         "voice": "VoiceAssistant", "fun": "FunHub", "market": "MarketWatch", "scene": "SceneController", "info": "InfoHub", "auto": "AutoEngine", "gps": "TripLogger",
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
        # "notice" rows are device-initiated anchors (born processed), not
        # commands the device received, so they prove nothing
        r = db.execute("SELECT processed FROM timer_commands "
                       "WHERE json_extract(body, '$.target') IS ? AND "
                       "json_extract(body, '$.action') IS NOT 'notice' "
                       "ORDER BY created DESC LIMIT 1", (target,)).fetchone()
    return bool(r and r["processed"])


# ---------- network vs IoTtalk server (which side is broken?) ----------
IOTTALK_URL = os.getenv("WATCHDOG_IOTTALK_URL", "https://class.iottalk.tw/")
NET_HOSTS = [("1.1.1.1", 443), ("8.8.8.8", 53)]   # plain TCP connect, no data
NET_FAILS = 2                                       # consecutive bad checks


def probe_iottalk(timeout=5):
    """(ok, milliseconds or None, short reason)."""
    t = time.time()
    try:
        with urllib.request.urlopen(IOTTALK_URL, timeout=timeout) as r:
            return r.status < 500, round((time.time() - t) * 1000), str(r.status)
    except urllib.error.HTTPError as e:
        return e.code < 500, round((time.time() - t) * 1000), str(e.code)
    except Exception as e:
        return False, None, type(e).__name__


def internet(timeout=3):
    for host in NET_HOSTS:
        try:
            socket.create_connection(host, timeout).close()
            return True
        except OSError:
            pass
    return False


def classify(iot_ok, net_ok):
    if iot_ok:
        return "ok"
    return "iottalk_down" if net_ok else "offline"


NET_TEXT = {
    "iottalk_down": "IoTtalk 伺服器（class.iottalk.tw）沒有回應或回傳錯誤，但這台電腦的網路正常"
                    "：是伺服器端的問題，恢復後可能要重新綁定 Project 裡的裝置",
    "offline": "這台電腦連不上網路（IoTtalk 和外部網站都連不到）：請檢查 Wi-Fi／網路線",
}


def ping_rtt(since):
    """{target: seconds} command -> device pong round trip, latest per target."""
    with st.database() as db:
        rows = db.execute(
            "SELECT json_extract(c.body, '$.target') t, e.created - c.created rtt "
            "FROM timer_commands c JOIN timer_events e ON e.request_id = c.id "
            "WHERE json_extract(c.body, '$.action') = 'ping' AND c.created > ? "
            "AND e.received = 1 ORDER BY c.created", (since,)).fetchall()
    return {r["t"]: r["rtt"] for r in rows}


def status_text(now=None):
    now = now or time.time()
    ok, ms, why = probe_iottalk()
    net = internet()
    lines = [f"🌐 IoTtalk 伺服器：{'正常' if ok else '異常'}（{ms} ms，{why}）"
             if ms is not None else f"🌐 IoTtalk 伺服器：連不上（{why}）",
             f"本機網路：{'正常' if net else '斷線'}"]
    rtt = ping_rtt(now - 3 * PING_EVERY if PING_EVERY else now - 1800)
    if rtt:
        lines.append("裝置往返（命令 → IoTtalk → 裝置）：" + "、".join(
            f"{NAMES.get(t, t)} {v:.1f} 秒" for t, v in sorted(rtt.items())))
    return "\n".join(lines)


REBIND = os.getenv("IOTTALK_AUTO_REBIND", "1") == "1"
REBIND_EVERY = 600


def should_rebind(now_bad, last, now):
    """Many command paths dead at once (or M2 + one) looks like the daily
    server reset that drops project bindings, not one crashed DA."""
    cmds = sum(1 for k in now_bad if k.startswith("cmd:"))
    return REBIND and now - last >= REBIND_EVERY and (
        cmds >= 3 or (cmds >= 1 and "m2" in now_bad))


GROUP_MIN = 3        # this many data-path alerts at once -> one message


def messages(new, recovered):
    """new = {key: text} just went bad, recovered = [keys] just fixed.
    -> [(text, kind, key)]. Data-path (m2 / cmd:*) alerts that start or end
    together (the daily IoTtalk reset) are merged so Discord gets one line."""
    out = []
    paths = [k for k in new if k == "m2" or k.startswith("cmd:")]
    if len(paths) >= GROUP_MIN:
        out.append((f"⚠️ 資料過期告警：{len(paths)} 個資料路徑同時中斷（"
                    + "、".join(label(k) for k in paths)
                    + "）。多半是 IoTtalk 伺服器重置或 Project 綁定遺失，會先嘗試自動重新綁定。",
                    "stale", "group"))
    else:
        paths = []
    for k, text in new.items():
        if k in paths:
            continue
        env = k.startswith("env:")
        prefix = ("🌐 連線告警：" if k == "net" else
                  "🌬️ 環境提醒：" if env else "⚠️ 資料過期告警：")
        out.append((prefix + text, "net" if k == "net" else
                    "env" if env else "stale", k))
    back = [k for k in recovered if k == "m2" or k.startswith("cmd:")]
    if len(back) >= GROUP_MIN:
        out.append((f"✅ 已恢復：{len(back)} 個資料路徑重新經 IoTtalk 更新（"
                    + "、".join(label(k) for k in back) + "）", "recovered", "group"))
    else:
        back = []
    for k in recovered:
        if k in back:
            continue
        out.append((f"✅ {label(k)} 已回到 {CO2_CLEAR:.0f} ppm 以下"
                    if k.startswith("env:") else
                    f"✅ 已恢復：{label(k)}連線正常" if k == "net" else
                    f"✅ 已恢復：{label(k)}重新經 IoTtalk 更新", "recovered", k))
    return out


def load_active():
    """Alerts already announced, kept across bot restarts so the matching
    "recovered" message is still sent (kv table, see summary.kv_*)."""
    import summary
    try:
        return json.loads(summary.kv_get("watchdog_active") or "{}")
    except ValueError:
        return {}


def save_active(active):
    import summary
    summary.kv_set("watchdog_active", json.dumps(active, ensure_ascii=False))


def label(key):
    if key == "net":
        return "網路／IoTtalk 伺服器"
    if key == "env:co2":
        return "M2 CO₂"
    return "M2 氣象資料" if key == "m2" else NAMES.get(key[4:], key[4:]) + " 命令"


DRIFT_AT = (5, 20)        # daily IoTtalk setup check, after the 05:00 server reset


def drift_due(last_day, now):
    """True once a day, at DRIFT_AT or later (local time)."""
    t = time.localtime(now)
    return (t.tm_hour, t.tm_min) >= DRIFT_AT and time.strftime("%Y-%m-%d", t) != last_day


def drift_job(ch, previous):
    """Compare the IoTtalk project with the Git baseline (about a minute);
    post to Discord when something differs or when it is fixed again."""
    import iottalk_snapshot as snap
    try:
        res = snap.check()
    except Exception as e:
        print("[Watchdog drift]", repr(e), flush=True)
        return previous
    if res["changes"] or previous:
        with st.database() as db:
            st.notify_direct(db, ch, snap.text(res), "watchdog", kind="drift")
    return bool(res["changes"])


def register_watchdog(bot):
    from discord.ext import tasks
    import asyncio

    active = load_active()
    pinged = {}
    net = {"bad": 0, "state": "ok"}
    rebound = {"t": 0.0}
    drift = {"day": "", "bad": False, "busy": False}

    def run_drift(ch):
        try:
            drift["bad"] = drift_job(ch, drift["bad"])
        finally:
            drift["busy"] = False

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
        state = classify(probe_iottalk()[0], internet())
        net["bad"] = net["bad"] + 1 if state != "ok" else 0
        if state != "ok":
            net["state"] = state
        if net["bad"] >= NET_FAILS or ("net" in active and state != "ok"):
            now_bad["net"] = NET_TEXT[net["state"]]
        ch = channel()
        if not ch:
            return
        now = time.time()
        if should_rebind(now_bad, rebound["t"], now) and "net" not in now_bad:
            rebound["t"] = now
            try:
                import iottalk_rebind
                text = iottalk_rebind.text(*iottalk_rebind.rebind())
            except Exception as e:
                text = f"🔗 自動重新綁定失敗（{type(e).__name__}），請到 IoTtalk GUI 手動綁定。"
            with st.database() as db:
                st.notify_direct(db, ch, text, "watchdog", kind="rebind")
        if drift_due(drift["day"], now) and not drift["busy"] and "net" not in now_bad:
            drift.update(day=time.strftime("%Y-%m-%d"), busy=True)
            import threading                        # ~1 min of classgui calls: off the loop
            threading.Thread(target=run_drift, args=(ch,), daemon=True).start()
        for t in ping_due(pinged, now):
            st.submit("ping", ch, target=t)
            pinged[t] = now
        with st.database() as db:
            new = {k: t for k, t in now_bad.items() if k not in active}
            recovered = []
            for k in sorted(set(active) - set(now_bad)):
                if k.startswith("cmd:") and not delivered(k[4:]):
                    now_bad[k] = active[k]      # expired, not fixed: stay quiet
                    continue
                recovered.append(k)
            for text, kind, key in messages(new, recovered):
                st.notify_direct(db, ch, text, "watchdog", kind=kind, key=key)
        active.clear()
        active.update(now_bad)
        save_active(active)

    @tasks.loop(seconds=30)
    async def watch_loop():
        try:
            await asyncio.to_thread(step)
        except Exception as e:
            print("[Watchdog Error]", repr(e))

    import discord

    @bot.tree.command(name="iottalk_status",
                      description="IoTtalk 伺服器與本機網路狀態、各裝置命令往返時間")
    async def iottalk_status(i: discord.Interaction):
        await i.response.defer(ephemeral=True)
        await i.followup.send(await asyncio.to_thread(status_text), ephemeral=True)

    @bot.listen("on_ready")
    async def start_watchdog():
        if not watch_loop.is_running():
            watch_loop.start()


if __name__ == "__main__":
    print(problems() or "all data paths fresh")
