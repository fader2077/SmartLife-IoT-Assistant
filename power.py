"""PC power and electricity cost (PowerMeter_314833008 device).

Watts at the wall = (GPU + CPU + rest of the PC) / PSU efficiency:
  GPU   measured: nvidia-smi power.draw (the card's own sensor)
  CPU   estimated: idle + (full - idle) x CPU use (Windows exposes no CPU
        power reading without a kernel driver)
  rest  fixed estimate: motherboard, RAM, SSD, fans (monitor not counted)
Every POWER_SAMPLE s one sample goes into SQLite (power table, 35 days).

IoTtalk:
  PCPower-I + PowerPrice-I -> Join 53 join function powercost_314833008
      -> WeatherReceiver message-o: cost per hour and load level (IoTtalk computes it)
  PCPower-I (variant) -> Join 54 IDF function powerjump_314833008 (|change| >= 150 W)
  TimerCommand-I -> Join 51 -> PowerRequest-O (status / price / limit)
  PowerResult-I -> Join 52 -> TimerNotify-O (Discord / Dashboard)

Price: Taipower residential tiered rate (表燈非時間電價, from 2025-10-01; summer
= Jun 1 - Sep 30). Tiers are per household per month: this counts only this
PC, so the real marginal price at home is at least this. `price 3.5` fixes a
price instead.
"""
import csv
import json
import os
import re
import shutil
import subprocess
import time

import psutil

import smart_timer as st
import summary

CPU_IDLE = float(os.getenv("POWER_CPU_IDLE", 12))      # i7-13700 near idle (W)
CPU_FULL = float(os.getenv("POWER_CPU_FULL", 180))     # i7-13700 all-core turbo (W)
REST = float(os.getenv("POWER_REST", 45))              # board, RAM, SSD, fans (W)
PSU = float(os.getenv("POWER_PSU_EFF", 0.9))           # power supply efficiency
SAMPLE = int(os.getenv("POWER_SAMPLE", 30))
KEEP_DAYS = 35
# (kWh per month up to, NTD per kWh summer, non-summer); Taipower FAQ, 2025-10-01
TIERS = [(120, 1.78, 1.78), (330, 2.55, 2.26), (500, 3.80, 3.13),
         (700, 5.14, 4.24), (1000, 6.44, 5.27), (float("inf"), 8.86, 7.03)]
LIMIT_DEFAULT = 350                                    # W, alert above this (Join 53 level 2)


def summer(t=None):
    return 6 <= time.localtime(t or time.time()).tm_mon <= 9


def bill(kwh, is_summer):
    """Tiered cost of kwh in one month."""
    cost, low = 0.0, 0
    for top, s, n in TIERS:
        if kwh <= low:
            break
        cost += (min(kwh, top) - low) * (s if is_summer else n)
        low = top
    return cost


def marginal(kwh, is_summer):
    """Price of the next kWh at this month's usage."""
    for top, s, n in TIERS:
        if kwh < top:
            return s if is_summer else n


def gpu_watts():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--query-gpu=power.draw", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return round(sum(float(x) for x in out.split()), 1)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def estimate(gpu, cpu_pct):
    """(wall watts, cpu watts) from GPU watts and CPU use in %."""
    cpu = CPU_IDLE + (CPU_FULL - CPU_IDLE) * cpu_pct / 100
    return round(((gpu or 0) + cpu + REST) / PSU, 1), round(cpu, 1)


def init():
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS power (ts REAL PRIMARY KEY, watts REAL, gpu REAL, cpu REAL)")
        db.execute("CREATE TABLE IF NOT EXISTS power_apps (day TEXT, app TEXT, wh REAL, "
                   "PRIMARY KEY (day, app))")


GPU_IDLE = float(os.getenv("POWER_GPU_IDLE", 25))     # RTX 4090 at the desktop (W)
NCPU = psutil.cpu_count() or 1


def gpu_by_app():
    """{exe: GPU engine use in %} from Windows' own counters (all engines of
    each process summed; the same numbers as Task Manager's GPU column)."""
    try:
        out = subprocess.run(["typeperf", r"\GPU Engine(*)\Utilization Percentage", "-sc", "1"],
                             capture_output=True, text=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    lines = [x for x in out.splitlines() if x.startswith('"')]
    if len(lines) < 2:
        return {}
    heads, vals = next(csv.reader([lines[0]])), next(csv.reader([lines[1]]))
    use = {}
    for h, v in zip(heads[1:], vals[1:]):
        m = re.search(r"pid_(\d+)_", h)
        try:
            if m and float(v) > 0:
                use[int(m[1])] = use.get(int(m[1]), 0) + float(v)
        except ValueError:
            pass
    out = {}
    for pid, v in use.items():
        try:
            name = psutil.Process(pid).name()
        except psutil.Error:
            continue
        out[name] = out.get(name, 0) + v
    return out


def app_watts(cpu_apps, gpu_apps, gpu):
    """{exe: wall watts above idle}: CPU part split by each program's share of
    all cores, GPU part (watts above GPU_IDLE) split by GPU engine use. Idle
    and the rest of the PC belong to nobody."""
    out = {}
    for name, v in cpu_apps.items():
        if name != "System Idle Process" and v > 0:
            out[name] = out.get(name, 0) + (CPU_FULL - CPU_IDLE) * v / (100 * NCPU)
    total = sum(gpu_apps.values())
    extra = max(0, (gpu or 0) - GPU_IDLE)
    for name, v in gpu_apps.items():
        if total and extra:
            out[name] = out.get(name, 0) + extra * v / total
    return {k: v / PSU for k, v in out.items()}


def sample(now=None, apps=True):
    """Measure, store, return {watts, gpu, cpu, cpu_pct, apps}. apps: also
    charge this interval's energy to the programs that used it."""
    import pc
    now = now or time.time()
    gpu, pct = gpu_watts(), psutil.cpu_percent(interval=1)
    watts, cpu = estimate(gpu, pct)
    per = app_watts(pc.cpu_by_app(), gpu_by_app(), gpu) if apps else {}
    init()
    with st.database() as db:
        last = db.execute("SELECT max(ts) FROM power").fetchone()[0]
        db.execute("INSERT OR REPLACE INTO power VALUES (?, ?, ?, ?)", (now, watts, gpu, cpu))
        db.execute("DELETE FROM power WHERE ts < ?", (now - KEEP_DAYS * 86400,))
        dt = min(now - last, 2 * SAMPLE) if last else 0
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        for name, w in per.items():
            db.execute("INSERT INTO power_apps VALUES (?, ?, ?) ON CONFLICT (day, app) "
                       "DO UPDATE SET wh = wh + excluded.wh", (day, name, w * dt / 3600))
        db.execute("DELETE FROM power_apps WHERE day < ?",
                   (time.strftime("%Y-%m-%d", time.localtime(now - KEEP_DAYS * 86400)),))
    return {"watts": watts, "gpu": gpu, "cpu": cpu, "cpu_pct": pct, "ts": now, "apps": per}


def top_apps(day=None, n=5):
    """[(exe, Wh)] most energy above idle on that day (today by default)."""
    day = day or time.strftime("%Y-%m-%d")
    init()
    with st.database() as db:
        return [(r["app"], r["wh"]) for r in db.execute(
            "SELECT app, wh FROM power_apps WHERE day = ? ORDER BY wh DESC LIMIT ?", (day, n))]


def kwh(since, until=None):
    """Energy between two times: each sample counts until the next one
    (capped at 2 x SAMPLE, so time with the PC off counts as zero)."""
    until = until or time.time()
    init()
    with st.database() as db:
        rows = db.execute("SELECT ts, watts FROM power WHERE ts >= ? AND ts < ? ORDER BY ts",
                          (since, until)).fetchall()
    wh = 0.0
    for a, b in zip(rows, rows[1:] + [None]):
        dt = min((b["ts"] if b else until) - a["ts"], 2 * SAMPLE)
        wh += a["watts"] * dt / 3600
    return wh / 1000


def day_start(t=None):
    lt = time.localtime(t or time.time())
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))


def month_start(t=None):
    lt = time.localtime(t or time.time())
    return time.mktime((lt.tm_year, lt.tm_mon, 1, 0, 0, 0, 0, 0, -1))


def settings():
    s = json.loads(summary.kv_get("power_settings") or "{}")
    return {"price": s.get("price"), "limit": s.get("limit", LIMIT_DEFAULT)}


def price(now=None):
    """NTD per kWh sent to IoTtalk: fixed by the user, or the tier this PC's
    month is in."""
    fixed = settings()["price"]
    if fixed:
        return float(fixed)
    return marginal(kwh(month_start(now), now), summer(now))


def report(now=None):
    """Numbers for the Dashboard, Discord and the AI agent."""
    now = now or time.time()
    init()
    with st.database() as db:
        last = db.execute("SELECT * FROM power ORDER BY ts DESC LIMIT 1").fetchone()
        hist = db.execute("SELECT cast((ts - ?) / 600 AS int) AS k, avg(watts) AS w FROM power "
                          "WHERE ts >= ? GROUP BY k ORDER BY k", (now - 86400, now - 86400)).fetchall()
    today, month = kwh(day_start(now), now), kwh(month_start(now), now)
    lt = time.localtime(now)
    month_end = time.mktime((lt.tm_year + (lt.tm_mon == 12), lt.tm_mon % 12 + 1, 1, 0, 0, 0, 0, 0, -1))
    # rate since measuring began this month (the first day had only hours of data),
    # applied to the time left; off hours count, so the rate already includes them
    with st.database() as db:
        first = db.execute("SELECT min(ts) FROM power WHERE ts >= ?", (month_start(now),)).fetchone()[0]
    span = now - first if first else 0
    projected = month + month / span * (month_end - now) if span >= 3600 else None
    s = summer(now)
    live = json.loads(summary.kv_get("power_live") or "{}")
    return {
        "now": dict(last) if last else None,
        "today_kwh": round(today, 3), "month_kwh": round(month, 2),
        "today_cost": round(bill(month, s) - bill(month - today, s), 1),
        "month_cost": round(bill(month, s), 1),
        "projected_kwh": projected and round(projected, 1),
        "projected_cost": projected and round(bill(projected, s), 0),
        "price": price(now), "fixed": settings()["price"], "limit": settings()["limit"],
        "summer": s,
        "hist": [[time.strftime("%H:%M", time.localtime(now - 86400 + r["k"] * 600)), round(r["w"]), r["k"]] for r in hist],
        "iottalk": live,          # what Joins 53 / 54 computed
        "model": {"cpu_idle": CPU_IDLE, "cpu_full": CPU_FULL, "rest": REST, "psu": PSU, "gpu_idle": GPU_IDLE},
        "apps": [[a.removesuffix(".exe"), round(wh, 1), round(wh / 1000 * price(now), 2)] for a, wh in top_apps()],
    }


def text(r=None):
    r = r or report()
    n = r["now"]
    if not n:
        return "⚡ 還沒有用電資料（PowerMeter 每 30 秒量一次）"
    lines = [f"⚡ 電腦現在約 {n['watts']:.0f} W（顯卡 {n['gpu'] if n['gpu'] is not None else '—'} W 實測、"
             f"CPU 約 {n['cpu']:.0f} W 估算、其他 {REST:.0f} W，電源效率 {PSU:.0%}）",
             f"今天 {r['today_kwh']:.2f} 度 ≈ {r['today_cost']:.1f} 元；本月 {r['month_kwh']:.{2 if r['month_kwh'] < 10 else 1}f} 度 ≈ {r['month_cost']:.{1 if r['month_cost'] < 10 else 0}f} 元"]
    if r["projected_kwh"]:
        lines.append(f"照這樣用，整個月約 {r['projected_kwh']:.0f} 度 ≈ {r['projected_cost']:.0f} 元")
    lines.append(f"電價 {r['price']:.2f} 元／度（" + ("自訂" if r["fixed"] else
                 f"台電住宅累進{'夏月' if r['summer'] else '非夏月'}，只算這台電腦的級距") + "）")
    if r["apps"]:
        lines.append("今天最耗電的程式（超出閒置的部分）：" + "、".join(f"{a} {wh:.0f} Wh" for a, wh, _ in r["apps"][:3]))
    iot = r["iottalk"].get("cost")
    if iot:
        lines.append(f"IoTtalk Join 53 算出：每小時 {iot['value']:.2f} 元")
    return "\n".join(lines)


BARS = "▁▂▃▄▅▆▇█"


def week(now=None):
    """Last full Monday-Sunday week: kWh per day, cost, change from the week
    before, the programs that used the most."""
    now = now or time.time()
    lt = time.localtime(now)
    this_monday = day_start(now) - lt.tm_wday * 86400
    start = this_monday - 7 * 86400
    days = [kwh(start + i * 86400, start + (i + 1) * 86400) for i in range(7)]
    total, before = sum(days), kwh(start - 7 * 86400, start)
    p = price(now)
    hi = max(days) or 1
    names = "一二三四五六日"
    first = time.strftime("%Y-%m-%d", time.localtime(start))
    last = time.strftime("%Y-%m-%d", time.localtime(start + 6 * 86400))
    with st.database() as db:
        init()
        apps = db.execute("SELECT app, sum(wh) AS wh FROM power_apps WHERE day BETWEEN ? AND ? "
                          "GROUP BY app ORDER BY wh DESC LIMIT 5", (first, last)).fetchall()
    lines = [f"📊 上週用電週報（{first[5:]}～{last[5:]}，只算這台電腦）",
             f"共 {total:.2f} 度 ≈ {total * p:.1f} 元（{p:.2f} 元／度）" +
             (f"，比前一週{'多' if total > before else '少'} {abs(total - before) / before:.0%}" if before > 0.01 else ""),
             "每天：" + " ".join(f"{names[i]}{BARS[min(7, int(d / hi * 7.99))]}{d:.1f}" for i, d in enumerate(days))]
    if total > 0:
        top = max(range(7), key=lambda i: days[i])
        lines.append(f"最耗電：星期{names[top]} {days[top]:.2f} 度")
    if apps:
        lines.append("最耗電的程式（超出閒置的部分）：" + "、".join(
            f"{r['app'].removesuffix('.exe')} {r['wh'] / 1000:.2f} 度" for r in apps))
    return "\n".join(lines)


def week_due(now=None):
    """Monday 09:00 or later, not sent for this week yet -> the week key."""
    now = now or time.time()
    lt = time.localtime(now)
    key = time.strftime("%G-W%V", lt)
    if lt.tm_wday == 0 and lt.tm_hour >= 9 and summary.kv_get("power_week_sent") != key:
        return key
    return None


def command(action, value):
    """PowerRequest-O commands -> reply text."""
    s = json.loads(summary.kv_get("power_settings") or "{}")
    value = str(value or "").strip()
    if action == "price":
        if value in ("", "auto", "自動"):
            s.pop("price", None)
            reply = "⚡ 電價改回台電住宅累進電價（自動依本月用電級距）"
        else:
            p = float(value)
            if not 0.5 <= p <= 20:
                return "⚡ 電價要在 0.5–20 元／度之間"
            s["price"] = p
            reply = f"⚡ 電價固定為 {p:.2f} 元／度"
    elif action == "limit":
        w = int(float(value))
        if not 50 <= w <= 2000:
            return "⚡ 耗電提醒要在 50–2000 W 之間"
        s["limit"] = w
        reply = f"⚡ 電腦超過 {w} W 持續時提醒（IoTtalk Join 53 判斷）"
    elif action == "week":
        return week()
    else:
        return text()
    summary.kv_set("power_settings", json.dumps(s))
    return reply


# Join 53: two inputs; the larger is the watts, the smaller the price (a PC
# never draws under 20 W, the price is under 20 NTD), so the order IoTtalk
# hands them over in does not matter (Join 42's order differed from creation)
POWERCOST_FN = '''def run(*args):
    # SmartLife: PC watts + NTD per kWh -> cost per hour and load level
    vals = []
    for a in args:
        try:
            vals.append(float(a))
        except (TypeError, ValueError):
            return None
    if len(vals) < 2:
        return None
    w, p = max(vals), min(vals)
    level = 2 if w >= 350 else (1 if w >= 150 else 0)
    return "PowerCost_314833008: {:.3f}|{:.0f}|{}".format(w / 1000 * p, w, level)
'''

POWERJUMP_FN = '''def run(*args):
    # SmartLife: PC watts in variant mode -> change since the previous sample
    if not args or args[0] is None:
        return None
    try:
        d = float(args[0])
    except (TypeError, ValueError):
        return None
    if abs(d) < 150:
        return None
    return "PowerJump_314833008: {:.0f}".format(d)
'''


def channel():
    with st.database() as db:
        r = db.execute("SELECT channel FROM timer_commands WHERE channel != '' ORDER BY created DESC LIMIT 1").fetchone()
    return os.getenv("SMARTLIFE_CHANNEL_ID") or (r["channel"] if r else "")


ALERT_GAP = 1800


def receive(name, value, now=None):
    """WeatherReceiver got what Join 53 / 54 computed."""
    now = now or time.time()
    live = json.loads(summary.kv_get("power_live") or "{}")
    notice = None
    if name.startswith("powercost"):
        try:
            cost, w, level = value.split("|")
            cost, w, level = float(cost), float(w), int(level)
        except ValueError:
            return None
        old = live.get("cost", {})
        high_since = old.get("high_since") if old.get("watts", 0) >= settings()["limit"] else None
        if w >= settings()["limit"]:
            high_since = high_since or now
        last = old.get("alerted", 0)
        if high_since and now - high_since >= 600 and now - last > ALERT_GAP:
            last = now
            notice = (f"⚡ 電腦已經連續 10 分鐘超過 {settings()['limit']} W（現在約 {w:.0f} W，"
                      f"每小時約 {cost:.2f} 元，IoTtalk Join 53 計算）。不用的程式可以關掉。")
        live["cost"] = {"value": cost, "watts": w, "level": level, "timestamp": now,
                        "high_since": high_since, "alerted": last}
    elif name.startswith("powerjump"):
        try:
            d = float(value)
        except ValueError:
            return None
        live["jump"] = {"value": d, "timestamp": now}
    summary.kv_set("power_live", json.dumps(live))
    if notice:
        ch = channel()
        if ch:
            with st.database() as db:
                st.notify_direct(db, ch, notice, "power", kind="power")
    return notice


if __name__ == "__main__":
    import tempfile
    from pathlib import Path
    st.DB, st.DATA = Path(tempfile.mkdtemp()) / "t.db", Path(tempfile.mkdtemp())
    st.init_db()
    # tiers: 330 kWh non-summer = 120*1.78 + 210*2.26
    assert abs(bill(330, False) - (120 * 1.78 + 210 * 2.26)) < 1e-6
    assert abs(bill(50, True) - 89) < 1e-6 and bill(0, True) == 0
    assert marginal(10, True) == 1.78 and marginal(400, True) == 3.80 and marginal(2000, False) == 7.03
    assert estimate(100, 0) == (round((100 + CPU_IDLE + REST) / PSU, 1), CPU_IDLE)
    # per-program: a program using all cores gets the whole dynamic CPU part;
    # GPU above idle split by engine use; idle belongs to nobody
    w = app_watts({"a.exe": 100 * NCPU, "System Idle Process": 500}, {"g.exe": 30, "a.exe": 10}, GPU_IDLE + 40)
    assert abs(w["a.exe"] - ((CPU_FULL - CPU_IDLE) + 10) / PSU) < 1e-6 and abs(w["g.exe"] - 30 / PSU) < 1e-6
    assert "System Idle Process" not in w and app_watts({}, {"g.exe": 50}, GPU_IDLE - 5) == {}
    # energy: 300 W for an hour in 30 s samples = 0.3 kWh; a gap (PC off) counts as zero
    t0 = day_start(time.mktime((2026, 12, 11, 12, 0, 0, 0, 0, -1))) + 3600
    init()
    with st.database() as db:
        for i in range(121):
            db.execute("INSERT INTO power VALUES (?, 300, 100, 50)", (t0 + i * 30,))
        db.execute("INSERT INTO power VALUES (?, 300, 100, 50)", (t0 + 7200,))     # after 1 h off
    assert abs(kwh(t0, t0 + 3600) - 0.3) < 0.003, kwh(t0, t0 + 3600)
    assert abs(kwh(t0, t0 + 7230) - (0.3 + 0.3 * 60 / 3600 + 0.3 * 30 / 3600)) < 0.003
    # the IoTtalk functions as IoTtalk runs them
    ns = {}
    exec(POWERCOST_FN, ns)
    assert ns["run"](400, 2.5) == ns["run"](2.5, 400) == "PowerCost_314833008: 1.000|400|2"
    assert ns["run"](100, 2.26).endswith("|100|0") and ns["run"](None, 2) is None
    exec(POWERJUMP_FN, ns)
    assert ns["run"](-200) == "PowerJump_314833008: -200" and ns["run"](80) is None
    # Discord only after 10 min above the limit, then not again for 30 min
    assert receive("powercost_314833008", "1.000|400|2", now=t0) is None
    assert receive("powercost_314833008", "1.000|400|2", now=t0 + 601)
    assert receive("powercost_314833008", "1.000|400|2", now=t0 + 900) is None
    assert receive("powercost_314833008", "0.200|100|0", now=t0 + 1000) is None
    assert "固定" in command("price", "3.5") and price() == 3.5 and "自動" in command("price", "auto")
    assert "50–2000" in command("limit", "10")
    # energy charged per program: the first sample after a gap counts at most
    # 2 x SAMPLE (60 s), the next one its 30 s -> 90 s of this program's watts
    import pc
    pc.cpu_by_app = lambda: {"a.exe": 50.0}
    g0, gpu_watts_real = gpu_by_app, gpu_watts
    globals()["gpu_by_app"], globals()["gpu_watts"] = (lambda: {}), (lambda: 0.0)
    sample(now=t0 + 9000)
    sample(now=t0 + 9030)
    day = time.strftime("%Y-%m-%d", time.localtime(t0 + 9030))
    want = (CPU_FULL - CPU_IDLE) * 50 / (100 * NCPU) / PSU * 90 / 3600
    assert abs(top_apps(day)[0][1] - want) < 1e-6, top_apps(day)
    # weekly report: the week before this Monday, Monday 09:00 once
    mon = time.mktime((2026, 12, 14, 9, 30, 0, 0, 0, -1))           # a Monday
    with st.database() as db:
        db.execute("DELETE FROM power")
        for i in range(3):                                           # Tue 7th: 1.5 h at 400 W
            db.execute("INSERT INTO power VALUES (?, 400, 200, 100)", (mon - 6 * 86400 - 9.5 * 3600 + 12 * 3600 + i * 1800,))
    r = week(mon)
    assert "12-07～12-13" in r and "二" in r, r
    assert week_due(mon) == "2026-W51" and week_due(mon - 3600) is None and week_due(mon + 86400) is None
    summary.kv_set("power_week_sent", "2026-W51")
    assert week_due(mon) is None
    print("power self-check ok")
