"""Daily summary (one Discord message per evening, sent by PCAgent via IoTtalk).

Everything comes from the local SQLite that the devices already fill:
  focus time  : SmartTimer study commands (ended early by the next timer
                command: study / break / stop / sleep)
  computer    : PCAgent pc_usage (active, unlocked time per app)
  posture     : PoseMonitor pose_score heartbeats
  environment : WeatherReceiver weather_history (M2 site, not your room)
  todos       : open items
  incidents   : watchdog stale alerts
Days are local calendar days (Asia/Taipei on this PC).
"""

import os
import json
import time
from datetime import datetime, timedelta

import smart_timer as st

FOCUS_GOAL = int(os.getenv("SUMMARY_FOCUS_GOAL", 120))    # minutes a day
DISTRACT_LIMIT = 30                                       # minutes -> 0 points
TIMER_ACTIONS = ("study", "break", "stop", "sleep", "pause", "resume")


def day_bounds(day=None):
    d = (day or datetime.now()).replace(hour=0, minute=0, second=0,
                                        microsecond=0)
    return d.timestamp(), (d + timedelta(days=1)).timestamp()


def focus_minutes(cmds, now):
    """cmds = [(created, action, seconds)] sorted, acknowledged timer commands.
    -> (sessions, minutes actually spent in study)."""
    total, n = 0.0, 0
    for i, (t, action, seconds) in enumerate(cmds):
        if action == "resume":
            # ponytail: assumes the resumed timer was a study one and ends at
            # the next timer command (or now), capped at the 3 h timer max
            seconds = 3 * 3600
        elif action != "study":
            continue
        else:
            n += 1
        end = t + seconds
        if i + 1 < len(cmds):
            end = min(end, cmds[i + 1][0])
        total += max(0.0, min(end, now) - t)
    return n, total / 60


def distractions(day_key):
    """[(category, seconds)] for one 'YYYY-MM-DD', biggest first."""
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS pc_distract "
                   "(day TEXT, word TEXT, seconds REAL, PRIMARY KEY (day, word))")
        return [(r["word"], r["seconds"]) for r in db.execute(
            "SELECT word, seconds FROM pc_distract WHERE day = ? "
            "ORDER BY seconds DESC", (day_key,))]


def fmt_distract(rows):
    total = sum(s for _, s in rows)
    t = (lambda x: f"{x / 60:.0f} 分") if total >= 60 else (lambda x: f"{x:.0f} 秒")
    return (f"📵 分心網站／程式 {t(total)}（" +
            "、".join(f"{w} {t(s)}" for w, s in rows[:4]) + "）")


def collect(day=None, now=None):
    now = now or time.time()
    t0, t1 = day_bounds(day)
    out = {"date": datetime.fromtimestamp(t0).strftime("%m/%d")}
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS pc_usage "
                   "(day TEXT, app TEXT, seconds REAL, PRIMARY KEY (day, app))")
        db.execute("CREATE TABLE IF NOT EXISTS weather_history "
                   "(ts REAL, metric TEXT, value REAL)")
        cmds = [(r["created"], r["a"], r["s"] or 0) for r in db.execute(
            "SELECT created, json_extract(body, '$.action') a, "
            "json_extract(body, '$.seconds') s FROM timer_commands "
            "WHERE json_extract(body, '$.target') IS 'timer' AND acknowledged = 1 "
            "AND created BETWEEN ? AND ? ORDER BY created", (t0, t1))
            if r["a"] in TIMER_ACTIONS]
        out["focus"] = focus_minutes(cmds, min(now, t1))
        day_key = datetime.fromtimestamp(t0).strftime("%Y-%m-%d")
        out["apps"] = [(r["app"], r["seconds"]) for r in db.execute(
            "SELECT app, seconds FROM pc_usage WHERE day = ? "
            "ORDER BY seconds DESC", (day_key,))]
    out["distract"] = distractions(day_key)
    with st.database() as db:
        out["away"] = db.execute(
            "SELECT COUNT(*) FROM timer_events WHERE source = 'pc' AND "
            "json_extract(body, '$.kind') = 'pc_away' AND created BETWEEN ? AND ?",
            (t0, t1)).fetchone()[0]
        scores = [r[0] for r in db.execute(
            "SELECT json_extract(body, '$.score') FROM timer_events "
            "WHERE source = 'pose' AND json_extract(body, '$.kind') = 'pose_score' "
            "AND created BETWEEN ? AND ?", (t0, t1)) if r[0] is not None]
        out["posture"] = (sum(scores) / len(scores), len(scores)) if scores else None
        out["weather"] = {r["metric"]: (r["lo"], r["hi"]) for r in db.execute(
            "SELECT metric, MIN(value) lo, MAX(value) hi FROM weather_history "
            "WHERE ts BETWEEN ? AND ? GROUP BY metric", (t0, t1))}
        out["todos"] = [r["title"] for r in db.execute(
            "SELECT title FROM todos WHERE done = 0 ORDER BY id")]
        out["done_today"] = db.execute(
            "SELECT COUNT(*) FROM todos WHERE done = 1 AND completed_at "
            "BETWEEN ? AND ?", (t0, t1)).fetchone()[0]
        out["incidents"] = db.execute(
            "SELECT COUNT(*) FROM timer_events WHERE source = 'watchdog' AND "
            "json_extract(body, '$.kind') = 'stale' AND created BETWEEN ? AND ?",
            (t0, t1)).fetchone()[0]
    return out


def score(d):
    """-> (0-100, tip) or None when there was nothing to score.
    focus 50 (FOCUS_GOAL minutes), distraction 25 (0 at DISTRACT_LIMIT min),
    posture 25 (average score); without posture data the rest is rescaled."""
    n, m = d["focus"]
    dist = sum(s for _, s in d.get("distract", [])) / 60
    if not n and not d.get("apps"):
        return None
    parts = {"focus": (min(m / FOCUS_GOAL, 1) * 50, 50),
             "distract": (max(0.0, 1 - dist / DISTRACT_LIMIT) * 25, 25)}
    if d.get("posture"):
        parts["posture"] = (d["posture"][0] / 100 * 25, 25)
    got = sum(v for v, _ in parts.values())
    total = round(got / sum(w for _, w in parts.values()) * 100)
    weakest = min(parts, key=lambda k: parts[k][0] / parts[k][1])
    tip = {"focus": f"專注 {m:.0f} 分，離目標 {FOCUS_GOAL} 分還差一些，明天試試 /pomodoro",
           "distract": f"分心網站 {dist:.0f} 分，讀書時可開 /pc_guard",
           "posture": "姿勢分數偏低，讀書時開 /posture_start 提醒坐姿"}[weakest]
    if total >= 90:
        tip = "表現很好，保持！"
    if d.get("away"):
        tip += f"（今天讀書中離開 {d['away']} 次）"
    return total, tip


def today_card(d=None):
    """Small dict for the Dashboard: score, focus / distraction minutes,
    away count, tip."""
    d = d or collect()
    sc = score(d)
    return {"score": sc[0] if sc else None, "tip": sc[1] if sc else "",
            "focus_min": round(d["focus"][1]),
            "distract_min": round(sum(s for _, s in d.get("distract", [])) / 60),
            "away": d.get("away", 0)}


def fmt(d):
    lines = [f"📊 {d['date']} 每日總結"]
    n, m = d["focus"]
    lines.append(f"📚 專注 {n} 次，共 {m:.0f} 分鐘" if n else "📚 今天沒有專注計時")
    if d["apps"]:
        total = sum(s for _, s in d["apps"]) / 3600
        top = "、".join(f"{a.removesuffix('.exe')} {s / 60:.0f} 分"
                       for a, s in d["apps"][:3])
        lines.append(f"🖥️ 使用電腦 {total:.1f} 小時（{top}）")
    if d.get("distract"):
        lines.append(fmt_distract(d["distract"]))
    if d["posture"]:
        avg, k = d["posture"]
        lines.append(f"🧍 姿勢平均 {avg:.0f} 分（{k} 筆，約 {k / 2:.0f} 分鐘監測）")
    w = d["weather"]
    if w:
        parts = []
        for key, name, unit, dp in (("temperature", "溫度", "°C", 1),
                                    ("humidity", "濕度", "%", 0),
                                    ("co2", "CO₂", " ppm", 0)):
            if key in w:
                lo, hi = w[key]
                parts.append(f"{name} {lo:.{dp}f}–{hi:.{dp}f}{unit}")
        lines.append("🌡️ M2 站點 " + "、".join(parts) + "（M2 實際位置未確認）")
    todo = f"✅ 今天完成 {d['done_today']} 項待辦"
    if d["todos"]:
        todo += f"；還有 {len(d['todos'])} 項：" + "、".join(
            t[:20] for t in d["todos"][:3]) + ("…" if len(d["todos"]) > 3 else "")
    lines.append(todo)
    sc = score(d)
    if sc:
        lines.append(f"🎯 專注分數 {sc[0]}/100：{sc[1]}")
    if d["incidents"]:
        lines.append(f"⚠️ 今天有 {d['incidents']} 次資料過期告警（詳見 Dashboard）")
    if d.get("tomorrow"):
        lines.append("📅 明天：" + "、".join(f"{t} {s[:20]}" for _, t, s in d["tomorrow"]))
    return "\n".join(lines)


def text(day=None):
    d = collect(day)
    if os.getenv("CALENDAR_ICS"):
        import calendar_ics
        try:
            d["tomorrow"] = calendar_ics.agenda_items(
                calendar_ics.load(), days=2, limit=5, first_day=1)
        except Exception as e:                 # calendar must not block it
            print("[Summary] calendar skipped:", repr(e), flush=True)
    return fmt(d)


def collect_week(end=None, now=None):
    """7 daily collect() results, oldest first, ending on `end` (today)."""
    end = end or datetime.now()
    return [collect(end - timedelta(days=k), now) for k in range(6, -1, -1)]


def fmt_week(days):
    first, last = days[0]["date"], days[-1]["date"]
    n = sum(d["focus"][0] for d in days)
    m = sum(d["focus"][1] for d in days)
    lines = [f"🗓️ 週總結 {first}–{last}",
             (f"📚 專注 {n} 次，共 " + (f"{m / 60:.1f} 小時" if m >= 60 else
                                       f"{m:.0f} 分鐘")) if n else "📚 這週沒有專注計時"]
    hours = [sum(s for _, s in d["apps"]) / 3600 for d in days]
    if any(hours):
        best = max(range(7), key=lambda k: hours[k])
        apps = {}
        for d in days:
            for a, s in d["apps"]:
                apps[a] = apps.get(a, 0) + s
        top = "、".join(f"{a.removesuffix('.exe')} {s / 3600:.1f} 小時" for a, s in
                       sorted(apps.items(), key=lambda x: -x[1])[:3])
        lines.append(f"🖥️ 電腦 {sum(hours):.1f} 小時（平均每天 {sum(hours) / 7:.1f}，"
                     f"最多 {days[best]['date']} {hours[best]:.1f} 小時）；最常用：{top}")
    dist = {}
    for d in days:
        for w, s in d.get("distract", []):
            dist[w] = dist.get(w, 0) + s
    if dist:
        lines.append(fmt_distract(sorted(dist.items(), key=lambda x: -x[1])))
    scored = [d["posture"] for d in days if d["posture"]]
    if scored:
        k = sum(c for _, c in scored)
        avg = sum(a * c for a, c in scored) / k
        lines.append(f"🧍 姿勢平均 {avg:.0f} 分（{len(scored)} 天有監測）")
    w = {}
    for d in days:
        for key, (lo, hi) in d["weather"].items():
            a, b = w.get(key, (lo, hi))
            w[key] = (min(a, lo), max(b, hi))
    if "co2" in w or "temperature" in w:
        parts = []
        if "temperature" in w:
            parts.append(f"溫度 {w['temperature'][0]:.1f}–{w['temperature'][1]:.1f}°C")
        if "co2" in w:
            parts.append(f"CO₂ {w['co2'][0]:.0f}–{w['co2'][1]:.0f} ppm")
        lines.append("🌡️ M2 站點一週 " + "、".join(parts) + "（M2 實際位置未確認）")
    done = sum(d["done_today"] for d in days)
    lines.append(f"✅ 這週完成 {done} 項待辦；目前還有 {len(days[-1]['todos'])} 項")
    scs = [x[0] for x in (score(d) for d in days) if x]
    if scs:
        lines.append(f"🎯 專注分數平均 {sum(scs) / len(scs):.0f}/100（{len(scs)} 天，最高 {max(scs)}）")
    inc = sum(d["incidents"] for d in days)
    if inc:
        lines.append(f"⚠️ 這週有 {inc} 次資料過期告警")
    return "\n".join(lines)


def week_text(end=None):
    return fmt_week(collect_week(end))


def morning(now=None, weather=None, forecast_text=None, agenda=None):
    """Morning briefing; every input can be injected for tests."""
    now = now or datetime.now()
    lines = [f"☀️ 早安！{now:%m/%d} 簡報"]
    if agenda is None and os.getenv("CALENDAR_ICS"):
        try:
            import calendar_ics
            agenda = calendar_ics.agenda_items(calendar_ics.load(), days=1, limit=5)
        except Exception:
            agenda = None
    if agenda:
        lines.append("📅 今天：" + "、".join(f"{t} {s[:20]}" for _, t, s in agenda))
    with st.database() as db:
        todos = [r["title"] for r in db.execute(
            "SELECT title FROM todos WHERE done = 0 ORDER BY id LIMIT 5")]
    lines.append("📝 待辦：" + "、".join(t[:20] for t in todos) if todos
                 else "📝 沒有未完成待辦")
    if weather is None:
        try:
            weather = json.loads((st.DATA / "weather_state.json").read_text("utf-8"))
        except (OSError, ValueError):
            weather = {}
    fresh = {k: v["value"] for k, v in weather.items()
             if time.time() - v.get("timestamp", 0) < 600}
    if fresh:
        lines.append("🌡️ M2 站點現在 " + "、".join(
            f"{n} {fresh[k]:.{dp}f}{u}" for k, n, u, dp in
            (("temperature", "溫度", "°C", 1), ("humidity", "濕度", "%", 0),
             ("co2", "CO₂", " ppm", 0)) if k in fresh) + "（M2 實際位置未確認）")
    if forecast_text is None:
        try:
            import forecast
            forecast_text = forecast.summary(0)
        except Exception:
            forecast_text = ""
    if forecast_text:
        lines.append("🌦️ " + forecast_text)
    y = score(collect(now - timedelta(days=1)))
    if y:
        lines.append(f"🎯 昨天專注分數 {y[0]}/100")
    return "\n".join(lines)


def due(now_dt, at, last_day):
    """True once per day at/after at ("HH:MM"); last_day = 'YYYY-MM-DD' sent."""
    h, m = map(int, at.split(":"))
    today = now_dt.strftime("%Y-%m-%d")
    return last_day != today and (now_dt.hour, now_dt.minute) >= (h, m)


def kv_get(k):
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
        r = db.execute("SELECT v FROM kv WHERE k = ?", (k,)).fetchone()
    return r["v"] if r else None


def kv_set(k, v):
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
        db.execute("INSERT OR REPLACE INTO kv VALUES (?, ?)", (k, v))


def last_sent():
    return kv_get("summary_day")


def mark_sent(day):
    kv_set("summary_day", day)


if __name__ == "__main__":
    print(text())
    print(json.dumps(collect(), ensure_ascii=False, default=str)[:300])
