"""AutoEngine: proactive rules evaluated inside IoTtalk + multi-step flows.

Rules (proactive, no command needed)
  Every CONTEXT_EVERY s this device builds a snapshot of what the system
  knows (M2 CO2 / temperature / humidity, CWA rain and outdoor temperature,
  time, SmartTimer mode, PCAgent CPU / RAM / idle / foreground app, optional
  bus ETA) plus the enabled rules, and sends it on IDF Context-I.
  IoTtalk Join 34 runs RULE_FN (an IDF function) on it and returns which
  rules are true on ODF RuleFired-O of this same device. A rule fires on the
  false -> true edge, at most once per its cooldown, and starts its flow.
  So the decision is made by IoTtalk; this process only reacts.

Flows (multi-step automation)
  Started by a rule, by Discord /scene, or by the Dashboard (both go
  TimerBridge TimerCommand-I -> Join 35 -> FlowCommand-O). Steps:
    say      Discord text (through FlowResult-I -> Join 36 -> TimerNotify-O)
    notify   Windows toast (PCAgent, through IoTtalk)
    do       command to a device through IoTtalk; waits for its ack,
             one retry on timeout
    wait     seconds
    until    wait until a context condition holds (or timeout)
    event    wait for a device event kind (e.g. study_done)
    light    Bulb colour / brightness (event through IoTtalk; "save" and
             "restore" keep the colour the flow started with)
    ramp     brightness fade in N steps
  Any step may carry "when": conditions; false -> the step is skipped.
  Runs are stored in SQLite (auto_runs) for the Dashboard. A run that was
  in progress when this process stopped is marked interrupted (not resumed).

Flows only contain fixed, safe actions from this file. Custom flows (built
in the Dashboard flow editor, stored in auto_flows) may combine the same
step kinds, but a "do" step can only name an entry of DO_MENU, so no new
device action can be defined from outside.

DF aliases: the IoTtalk GUI shows a device feature's alias as its name.
This device sets its own aliases (csmapi set_alias) to a live status, e.g.
"Context-I_314833008｜CO₂ 820・讀書中"; code reading feature names from
the GUI strips everything after "｜" (iottalk_rebind.feature).
"""
import json
import os
import re
import threading
import time
import uuid
from datetime import datetime

import settings
import smart_timer as st

ACTIONS = {"flow", "stop", "flows", "rules", "snooze", "disable", "rule_add"}
CONTEXT_EVERY = 15                 # seconds between Context-I samples
ACK_TIMEOUT = 25                   # seconds a "do" step waits for its device
STATE = st.DATA / "auto_state.json"   # last IoTtalk evaluation (Dashboard)

# context key: (label, unit or allowed values) - also the Dashboard dropdown
CTX = {
    "co2": ("M2 CO₂", "ppm"), "temp": ("M2 溫度", "°C"), "humidity": ("M2 濕度", "%"),
    "rain": ("降雨機率", "%"), "outdoor": ("戶外溫度", "°C"),
    "hhmm": ("時間", "HHMM"), "weekday": ("星期", "1–7"),
    "mode": ("計時模式", "study / break / idle"),
    "cpu": ("CPU", "%"), "mem": ("RAM", "%"), "idle": ("離開電腦", "秒"),
    "app": ("前景程式", "exe"), "bus": ("公車到站", "分"),
    "comfort": ("舒適度", "0–100（Join 37）"),
    "co2_trend": ("CO₂ 趨勢", "ppm／10 分"), "co2_30m": ("CO₂ 30 分後", "ppm（預測）"),
    "co2_z": ("CO₂ 異常度", "z（6 小時）"),
    "pose": ("姿態", "PRESENT / AWAY / POSTURE_WARNING"), "pose_score": ("姿勢分數", "0–100"),
    "distract_10m": ("低頭／轉頭提醒", "次／10 分"),
    "peer": ("別組數值", "PeerValue-O（跨組介接）"),
    "hc_temp": ("測站溫度", "°C（氣象站，可切換，Join 43）"), "hc_hum": ("測站濕度", "%（氣象站，可切換，Join 44）"),
    "window": ("開窗建議", "1 建議／0 不用（Join 42）"),
    "watts": ("電腦耗電", "W（PowerMeter）"),
}
OPS = (">", ">=", "<", "<=", "==", "!=")

# The IoTtalk IDF function of Join 34 (uploaded as-is; also run by tests).
RULE_FN = '''def run(*args):
    # SmartLife AutoEngine: which rules hold for this context snapshot
    import json
    if not args or args[0] is None:
        return None
    try:
        d = json.loads(args[0])
    except Exception:
        return None
    ctx = d.get("ctx", {})

    def test(c):
        k, op, want = c
        have = ctx.get(k)
        if have is None:
            return False
        try:
            a, b = float(have), float(want)
        except (TypeError, ValueError):
            a, b = str(have).lower(), str(want).lower()
            if op not in ("==", "!="):
                return False
        if op == ">":
            return a > b
        if op == ">=":
            return a >= b
        if op == "<":
            return a < b
        if op == "<=":
            return a <= b
        if op == "==":
            return a == b
        if op == "!=":
            return a != b
        return False

    hold = [r[0] for r in d.get("rules", []) if r[1] and all(test(c) for c in r[1])]
    return json.dumps({"t": d.get("t"), "true": hold, "n": len(d.get("rules", []))})
'''

# The IoTtalk join function of Join 37: M2 Temperature, Humidity, CO2 (in that
# order) -> comfort score 0-100 for WeatherReceiver. THI as used by CWA:
# T - 0.55 * (1 - RH) * (T - 14); 20-26 comfortable. CO2 above 800 ppm costs
# up to 40 points.
COMFORT_FN = '''def run(*args):
    # SmartLife: comfort score from M2 temperature, humidity, CO2
    if len(args) < 3 or None in args[:3]:
        return None
    t, rh, co2 = float(args[0]), float(args[1]), float(args[2])
    thi = t - 0.55 * (1 - rh / 100.0) * (t - 14)
    score = 100.0
    if thi < 20:
        score -= (20 - thi) * 8
    elif thi > 26:
        score -= (thi - 26) * 8
    if co2 > 800:
        score -= min(40.0, (co2 - 800) / 20.0)
    return "Comfort_314833008: {:.0f}".format(max(0.0, min(100.0, score)))
'''

AMBER, CYAN, WHITE = [255, 140, 0], [0, 200, 255], [255, 255, 255]
# name: (label, steps)
FLOWS = {
    "demo": ("自動化示範", [
        {"say": "🤖 自動化示範：每種步驟各跑一次"},
        {"light": "save"},
        {"light": CYAN},
        {"ramp": [1.0, 0.3], "steps": 3, "every": 2},
        {"do": ("info", "weather", "@home")},
        {"notify": "示範：這一步只在降雨 ≥ 60% 時執行", "when": [["rain", ">=", 60]]},
        {"until": [["hhmm", ">=", 0]], "timeout": 10},
        {"do": ("timer", "study", None, {"seconds": 12})},
        {"event": "study_done", "timeout": 40},
        {"light": "restore"},
        {"say": "🤖 自動化示範完成"},
    ]),
    "remind": ("提醒", [
        {"say": "🔔 {rule}"},
        {"notify": "{rule}"},
    ]),
    "ping": ("規則測試", [
        {"say": "✅ IoTtalk 規則觸發測試：Join 34 函式判定成立，AutoEngine 已執行"},
    ]),
    "leave": ("下班離開", [
        {"say": "🏁 下班流程開始：收尾、查天氣與回家車次、燈慢慢變暗"},
        {"do": ("timer", "stop")},
        {"do": ("music", "stop")},
        {"do": ("pc", "media", "pause:spotify")},
        {"do": ("info", "weather", "@home")},
        {"do": ("info", "train", "@train"), "when": [["train", "!=", ""]]},
        {"notify": "會下雨，記得帶傘 ☔", "when": [["rain", ">=", 60]]},
        {"light": "save"},
        {"ramp": [1.0, 0.1], "steps": 4, "every": 3},
        {"say": "🏁 下班流程完成，辛苦了"},
    ]),
    "morning": ("早安", [
        {"light": WHITE, "brightness": 0.2},
        {"ramp": [0.2, 1.0], "steps": 4, "every": 3},
        {"do": ("pc", "morning")},
        {"notify": "今天會下雨，出門帶傘 ☔", "when": [["rain", ">=", 60]]},
        {"do": ("info", "news", "")},
    ]),
    "deepwork": ("深度專注", [
        {"do": ("scene", "scene", "study")},
        {"event": "study_done", "timeout": 26 * 60},
        {"do": ("scene", "scene", "rest")},
        {"event": "break_done", "timeout": 6 * 60},
        {"say": "🧠 深度專注一輪完成"},
    ]),
    "air": ("通風提醒", [
        {"say": "🌬️ CO₂ 偏高，開窗通風；燈變琥珀色直到空氣恢復"},
        {"notify": "CO₂ 偏高，開窗通風"},
        {"light": "save"},
        {"light": AMBER},
        {"until": [["co2", "<", 800]], "timeout": 600},
        {"light": "restore"},
        {"say": "🌬️ 通風流程結束"},
    ]),
    "rain_alert": ("帶傘提醒", [
        {"notify": "接下來會下雨，出門記得帶傘 ☔"},
        {"light": "save"},
        {"light": [0, 120, 255]}, {"wait": 2}, {"light": "restore"}, {"wait": 2},
        {"light": [0, 120, 255]}, {"wait": 2}, {"light": "restore"},
    ]),
    "refocus": ("拉回專注", [
        {"say": "📵 讀書中一直低頭或轉頭（{rule}），手機先放旁邊，回到螢幕"},
        {"notify": "讀書中常低頭或轉頭，手機先放旁邊"},
        {"light": "save"},
        {"light": [255, 60, 60]}, {"wait": 2}, {"light": "restore"}, {"wait": 1},
        {"light": [255, 60, 60]}, {"wait": 2}, {"light": "restore"},
    ]),
    "power_save": ("閒置省電", [
        {"say": "💤 你離開電腦，但電腦還在高耗電（{rule}）：關螢幕，附上今天的耗電排行"},
        {"do": ("power", "status")},
        {"do": ("pc", "screen_off")},
    ]),
    "cpu_hot": ("電腦過熱", [
        {"say": "🔥 你離開電腦，但 CPU 一直很忙，回來看看是哪個程式"},
        {"do": ("pc", "status")},
    ]),
}

# (name, conditions, flow, cooldown s, enabled, seed version): a rule is added
# once, when the stored seed version is lower (deleted rules stay deleted)
# safe device actions a custom flow may use: key -> (label, do step)
DO_MENU = {
    "study25": ("開始讀書 25 分", ("timer", "study", None, {"seconds": 1500})),
    "break5": ("開始休息 5 分", ("timer", "break", None, {"seconds": 300})),
    "timer_stop": ("停止計時", ("timer", "stop")),
    "music_play": ("播放本機音樂", ("music", "play", None)),
    "music_stop": ("停止本機音樂", ("music", "stop")),
    "spotify_pause": ("Spotify 暫停", ("pc", "media", "pause:spotify")),
    "scene_study": ("讀書情境", ("scene", "scene", "study")),
    "scene_rest": ("休息情境", ("scene", "scene", "rest")),
    "weather": ("查住家天氣", ("info", "weather", "@home")),
    "news": ("查今日新聞", ("info", "news", "")),
    "pc_status": ("回報電腦狀態", ("pc", "status")),
    "screen_off": ("關螢幕（動滑鼠就亮）", ("pc", "screen_off")),
    "power_report": ("用電報告", ("power", "status")),
}
EVENTS = {"study_done": "讀書時間結束", "break_done": "休息時間結束",
          "head_down": "低頭（姿態）", "look_away": "轉頭（姿態）",
          "away": "離席（姿態）", "back": "回座（姿態）"}
STEP_KINDS = ("say", "notify", "light", "ramp", "wait", "until", "event", "do")

DEFAULT_RULES = [
    ("CO₂ 偏高又在讀書", [["co2", ">", 1000], ["mode", "==", "study"]], "air", 1800, 1, 1),
    ("早上會下雨", [["hhmm", ">=", 700], ["hhmm", "<", 900], ["rain", ">=", 60]], "rain_alert", 43200, 1, 1),
    ("離開時 CPU 很忙", [["cpu", ">=", 90], ["idle", ">=", 300]], "cpu_hot", 3600, 1, 1),
    ("平日 18:00 下班", [["weekday", "<=", 5], ["hhmm", ">=", 1800], ["hhmm", "<", 1810]], "leave", 43200, 0, 1),
    ("CO₂ 預測 30 分後超標", [["co2_30m", ">", 1000], ["co2_trend", ">", 20]], "air", 3600, 1, 2),
    ("室內不舒適", [["comfort", "<", 60]], "air", 3600, 0, 2),
    ("讀書中常低頭或轉頭", [["mode", "==", "study"], ["distract_10m", ">=", 2]], "refocus", 1200, 1, 3),
    # idle desktop is about 100 W, so this only fires when something heavy keeps running while away
    ("離開 30 分鐘還在高耗電", [["idle", ">=", 1800], ["watts", ">=", 150]], "power_save", 3600, 1, 4),
]


# ---------- storage ----------

def init():
    with st.database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS auto_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            conds TEXT NOT NULL, flow TEXT NOT NULL, cooldown INTEGER DEFAULT 1800,
            enabled INTEGER DEFAULT 1, active INTEGER DEFAULT 0, last_fired REAL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS auto_runs (
            id TEXT PRIMARY KEY, flow TEXT, source TEXT, status TEXT,
            steps TEXT, started REAL, updated REAL);
        CREATE TABLE IF NOT EXISTS auto_flows (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            steps TEXT NOT NULL, updated REAL);
        """)
        cols = {r[1] for r in db.execute("PRAGMA table_info(auto_rules)")}
        if "snooze_until" not in cols:
            db.execute("ALTER TABLE auto_rules ADD COLUMN snooze_until REAL DEFAULT 0")
        mark = st.DATA / ".auto_seeded"
        try:
            seeded = int(mark.read_text().strip() or 0)
        except (OSError, ValueError):
            seeded = 0
        new = [r for r in DEFAULT_RULES if r[5] > seeded]
        if new:
            db.executemany("INSERT INTO auto_rules (name, conds, flow, cooldown, enabled) VALUES (?, ?, ?, ?, ?)",
                           [(n, json.dumps(c, ensure_ascii=False), f, cd, e) for n, c, f, cd, e, _ in new])
            mark.write_text(str(max(r[5] for r in DEFAULT_RULES)))


def clean_rule(body):
    """Validated rule dict from the Dashboard, or None."""
    try:
        name = str(body.get("name", "")).strip()[:40]
        conds = body.get("conds")
        flow = str(body.get("flow"))
        cooldown = max(60, min(86400, int(body.get("cooldown", 1800))))
        out = _clean_conds(conds)
        if not name or flow not in flows() or not out:
            return None
        return {"name": name, "conds": out, "flow": flow, "cooldown": cooldown}
    except (TypeError, ValueError, AttributeError):
        return None


def _clean_conds(conds):
    """1-5 [key, op, value] with known keys and operators, or None."""
    if not isinstance(conds, list) or not 0 < len(conds) <= 5:
        return None
    out = []
    for k, op, v in conds:
        if k not in CTX or op not in OPS:
            return None
        v = str(v).strip()[:30]
        try:
            v = float(v) if "." in v else int(v)
        except ValueError:
            if op not in ("==", "!=") or not v:
                return None
        out.append([k, op, v])
    return out


# ---------- custom flows (Dashboard flow editor) ----------

def clean_flow(body):
    """Validated custom flow {"name", "steps"} from the Dashboard, or None.
    Every value is clamped; "do" must be a DO_MENU key, "event" an EVENTS key."""
    try:
        name = str(body.get("name", "")).strip()[:30]
        steps = body.get("steps")
        if not name or not isinstance(steps, list) or not 0 < len(steps) <= 20:
            return None
        out = []
        for s in steps:
            kind = next((k for k in STEP_KINDS if k in s), None)
            if kind is None:
                return None
            v, o = s[kind], {}
            if kind in ("say", "notify"):
                v = str(v).strip()[:200]
                if not v:
                    return None
                o[kind] = v
            elif kind == "light":
                if v in ("save", "restore"):
                    o["light"] = v
                else:
                    if not isinstance(v, list) or len(v) != 3:
                        return None
                    o["light"] = [max(0, min(255, int(x))) for x in v]
                    if s.get("brightness") not in (None, ""):
                        o["brightness"] = max(0.0, min(1.0, float(s["brightness"])))
            elif kind == "ramp":
                if not isinstance(v, list) or len(v) != 2:
                    return None
                o = {"ramp": [max(0.0, min(1.0, float(x))) for x in v],
                     "steps": max(1, min(10, int(s.get("steps", 3)))),
                     "every": max(1, min(30, int(s.get("every", 2))))}
            elif kind == "wait":
                o["wait"] = max(1, min(3600, int(v)))
            elif kind == "until":
                c = _clean_conds(v)
                if not c:
                    return None
                o = {"until": c, "timeout": max(10, min(3600, int(s.get("timeout", 300))))}
            elif kind == "event":
                if v not in EVENTS:
                    return None
                o = {"event": v, "timeout": max(10, min(7200, int(s.get("timeout", 1800))))}
            elif kind == "do":
                if v not in DO_MENU:
                    return None
                o["do"] = v
            if s.get("when"):
                c = _clean_conds(s["when"])
                if not c:
                    return None
                o["when"] = c
            out.append(o)
        return {"name": name, "steps": out}
    except (TypeError, ValueError, AttributeError):
        return None


def custom_flows():
    with st.database() as db:
        rows = db.execute("SELECT * FROM auto_flows ORDER BY id").fetchall()
    return [{"id": r["id"], "key": f"c{r['id']}", "name": r["name"], "steps": json.loads(r["steps"])}
            for r in rows]


def save_flow(f, fid=None):
    with st.database() as db:
        if fid:
            n = db.execute("UPDATE auto_flows SET name = ?, steps = ?, updated = ? WHERE id = ?",
                           (f["name"], json.dumps(f["steps"], ensure_ascii=False), time.time(), fid)).rowcount
            return fid if n else None
        return db.execute("INSERT INTO auto_flows (name, steps, updated) VALUES (?, ?, ?)",
                          (f["name"], json.dumps(f["steps"], ensure_ascii=False), time.time())).lastrowid


def delete_flow(fid):
    """Rules that used the flow are disabled (not deleted: the user may repoint them)."""
    with st.database() as db:
        db.execute("UPDATE auto_rules SET enabled = 0 WHERE flow = ?", (f"c{fid}",))
        return db.execute("DELETE FROM auto_flows WHERE id = ?", (fid,)).rowcount


def _resolve(s):
    """Stored custom step -> runnable step (DO_MENU key -> do tuple + label)."""
    if isinstance(s.get("do"), str):
        if s["do"] not in DO_MENU:
            return {"say": f"⚠️ 已移除的動作 {s['do']}"}
        label, do = DO_MENU[s["do"]]
        return {**s, "do": do, "label": label}
    return s


def flows():
    """Built-in FLOWS plus custom flows ("c<id>")."""
    out = dict(FLOWS)
    for f in custom_flows():
        out[f["key"]] = (f["name"], [_resolve(s) for s in f["steps"]])
    return out


def rules(enabled_only=False):
    with st.database() as db:
        rows = db.execute("SELECT * FROM auto_rules" + (" WHERE enabled = 1" if enabled_only else "") +
                          " ORDER BY id").fetchall()
    return [{**dict(r), "conds": json.loads(r["conds"])} for r in rows]


def add_rule(r):
    with st.database() as db:
        return db.execute("INSERT INTO auto_rules (name, conds, flow, cooldown) VALUES (?, ?, ?, ?)",
                          (r["name"], json.dumps(r["conds"], ensure_ascii=False), r["flow"],
                           r["cooldown"])).lastrowid


def set_rule(rid, enabled=None, delete=False):
    with st.database() as db:
        if delete:
            return db.execute("DELETE FROM auto_rules WHERE id = ?", (rid,)).rowcount
        return db.execute("UPDATE auto_rules SET enabled = ?, active = 0 WHERE id = ?",
                          (1 if enabled else 0, rid)).rowcount


def snooze(rid, seconds):
    with st.database() as db:
        return db.execute("UPDATE auto_rules SET snooze_until = ? WHERE id = ?",
                          (time.time() + max(0, min(7 * 86400, int(seconds))), rid)).rowcount


def runs(limit=6):
    with st.database() as db:
        rows = db.execute("SELECT * FROM auto_runs ORDER BY started DESC LIMIT ?", (limit,)).fetchall()
    return [{**dict(r), "steps": json.loads(r["steps"])} for r in rows]


def write_state(d):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), "utf-8")
    for i in range(10):                  # Windows: replace fails while being read
        try:
            os.replace(tmp, STATE)
            return
        except PermissionError:
            time.sleep(0.05 * (i + 1))


def read_state():
    try:
        return json.loads(STATE.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


# ---------- context ----------

_bus = {"t": 0.0, "v": None}


def bus_eta():
    """Minutes until the next bus at AUTO_BUS ("臺北市 307 捷運西門站"), cached 60 s."""
    spec = settings.get("AUTO_BUS").split()
    if len(spec) < 3 or time.time() - _bus["t"] < 60:
        return _bus["v"]
    _bus["t"] = time.time()
    try:
        import info
        county, _ = info.split_place(spec[0])
        rows = info.tdx(f"v2/Bus/EstimatedTimeOfArrival/City/{info.COUNTIES[county][1]}/{spec[1]}",
                        **{"$filter": f"StopName/Zh_tw eq '{spec[2].replace(chr(39), '')}'", "$top": 20})
        secs = [r["EstimateTime"] for r in rows if r.get("EstimateTime") is not None]
        _bus["v"] = min(secs) // 60 if secs else None
    except Exception as e:
        print("[AutoEngine bus]", type(e).__name__, flush=True)
        _bus["v"] = None
    return _bus["v"]


def trend(points, now, window=1800):
    """Least-squares slope (per second) of the last `window` s, latest value,
    and z-score of the latest value against all points. None if too few."""
    recent = [(t, v) for t, v in points if t > now - window]
    if len(recent) < 5 or len(points) < 20:
        return None
    n = len(recent)
    mt = sum(t for t, _ in recent) / n
    mv = sum(v for _, v in recent) / n
    var = sum((t - mt) ** 2 for t, _ in recent)
    slope = sum((t - mt) * (v - mv) for t, v in recent) / var if var else 0.0
    vals = [v for _, v in points]
    mean = sum(vals) / len(vals)
    sd = (sum((v - mean) ** 2 for v in vals) / len(vals)) ** 0.5
    last = recent[-1][1]
    return slope, last, (last - mean) / sd if sd > 1e-9 else 0.0


def analytics(now):
    """CO2 trend, 30-minute forecast and anomaly from the last 6 h of M2 data
    (weather_history, about one sample a minute)."""
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS weather_history (ts REAL, metric TEXT, value REAL)")
        pts = [(r["ts"], r["value"]) for r in db.execute(
            "SELECT ts, value FROM weather_history WHERE metric = 'co2' AND ts > ? ORDER BY ts",
            (now - 6 * 3600,))]
    t = trend(pts, now)
    if not t or now - pts[-1][0] > 300:          # stale M2 history: say nothing
        return {}
    slope, last, z = t
    return {"co2_trend": round(slope * 600, 1), "co2_30m": round(last + slope * 1800),
            "co2_z": round(z, 1)}


def pose_context(now):
    """PoseMonitor events that came back through IoTtalk: latest state and
    score (heartbeat within 90 s) and head-down / turned-away reminders in
    the last 10 minutes."""
    with st.database() as db:
        hb = db.execute("SELECT body, created FROM timer_events WHERE source = 'pose' AND "
                        "json_extract(body, '$.kind') = 'pose_score' AND received = 1 "
                        "ORDER BY rowid DESC LIMIT 1").fetchone()
        n = db.execute("SELECT COUNT(*) FROM timer_events WHERE source = 'pose' AND received = 1 "
                       "AND json_extract(body, '$.kind') IN ('head_down', 'look_away') "
                       "AND created > ?", (now - 600,)).fetchone()[0]
    out = {"distract_10m": n}
    if hb and now - hb["created"] < 90:
        b = json.loads(hb["body"])
        out["pose"], out["pose_score"] = b.get("state"), b.get("score")
    return out


def context(now=None, need=()):
    now = time.time() if now is None else now
    c = {}
    try:
        w = json.loads((st.DATA / "weather_state.json").read_text("utf-8"))
        for k in ("co2", "temperature", "humidity"):
            v = w.get(k, {})
            if now - v.get("timestamp", 0) < 120 and v.get("value") is not None:
                c["temp" if k == "temperature" else k] = round(float(v["value"]), 1)
    except (OSError, ValueError):
        pass
    try:
        import info
        h = info.home()
        if h:
            c["rain"], c["outdoor"] = h
    except Exception:
        pass
    t = datetime.fromtimestamp(now, st.TZ)
    c["hhmm"], c["weekday"] = t.hour * 100 + t.minute, t.isoweekday()
    with st.database() as db:
        job = db.execute("SELECT mode, due, paused_left FROM timer_jobs WHERE id = 'focus'").fetchone()
        pc = db.execute("SELECT body, created FROM timer_events WHERE source = 'pc' AND "
                        "json_extract(body, '$.kind') = 'pc_stats' AND received = 1 "
                        "ORDER BY rowid DESC LIMIT 1").fetchone()
    c["mode"] = job["mode"] if job and (job["paused_left"] is not None or job["due"] > now) else "idle"
    if pc and now - pc["created"] < 150:
        s = json.loads(pc["body"])["stats"]
        for k in ("cpu", "mem", "idle", "app"):
            if s.get(k) is not None:
                c[k] = s[k] if k == "app" else round(float(s[k]))
    c.update(analytics(now))
    c.update(pose_context(now))
    try:
        d = json.loads((st.DATA / "outdoor_state.json").read_text("utf-8")).get("comfort", {})
        if now - d.get("timestamp", 0) < 300:
            c["comfort"] = d["value"]
    except (OSError, ValueError, KeyError):
        pass
    try:
        import info
        h = info.station(now)
        if "temp" in h:
            c["hc_temp"] = h["temp"]
        if "hum" in h:
            c["hc_hum"] = h["hum"]
        w = info._load().get("window", {})
        if now - w.get("timestamp", 0) < info.STATION_TTL:
            c["window"] = w["value"]
    except Exception:
        pass
    try:
        import peerlink
        p = peerlink.peer_value(now)
        if p is not None:
            c["peer"] = p                       # number another group sent (PeerValue-O)
    except Exception:
        pass
    if "bus" in need:
        b = bus_eta()
        if b is not None:
            c["bus"] = b
    with st.database() as db:
        try:
            p = db.execute("SELECT ts, watts FROM power ORDER BY ts DESC LIMIT 1").fetchone()
        except Exception:                       # no PowerMeter table yet
            p = None
    if p and now - p["ts"] < 120:
        c["watts"] = round(p["watts"])
    c["train"] = settings.get("AUTO_TRAIN")
    return c


def payload(now=None):
    """Context-I value: snapshot + enabled rules, for the IoTtalk function."""
    rs = rules(enabled_only=True)
    need = {k for r in rs for k, _, _ in r["conds"]}
    return json.dumps({"t": round(time.time() if now is None else now, 1),
                       "ctx": context(now, need), "rules": [[r["id"], r["conds"]] for r in rs]},
                      ensure_ascii=False)


_out = {"payload": None, "last": 0.0}


def next_context():
    """IDF Context-I (polled every second by DAN): one snapshot per CONTEXT_EVERY s."""
    if time.time() - _out["last"] < CONTEXT_EVERY:
        return None
    _out["last"] = time.time()
    try:
        p = payload()
    except Exception as e:                   # keep the DA alive
        print("[AutoEngine context]", repr(e), flush=True)
        return None
    _out["payload"] = p
    try:
        c = json.loads(p)["ctx"]
        mode = {"study": "讀書中", "break": "休息中"}.get(c.get("mode"), "待命")
        co2 = f"CO₂ {c['co2']:.0f}" if isinstance(c.get("co2"), (int, float)) else "CO₂ —"
        set_alias("Context-I_314833008", f"{co2}・{mode}")
    except (ValueError, KeyError, TypeError):
        pass
    return p


# ---------- live status as IoTtalk DF aliases (shown on the project GUI) ----------

ALIAS = None          # (server URL, device id), set by SA.py; None = off (tests, Dashboard)
_alias = {}           # df -> last alias sent


def set_alias(df, status):
    """Show `status` next to this device's feature name on the IoTtalk GUI.
    Sent only when it changes, in a thread (never blocks the DA loop)."""
    if not ALIAS:
        return
    text = f"{df}｜{status}"[:60]
    if _alias.get(df) == text:
        return
    _alias[df] = text

    def go():
        import requests
        try:
            r = requests.get(f"{ALIAS[0]}/set_alias/{ALIAS[1]}/{df}/alias", params={"name": text}, timeout=10)
            r.raise_for_status()
        except Exception as e:
            _alias.pop(df, None)             # retry on the next change / sample
            print("[AutoEngine alias]", df, repr(e)[:120], flush=True)
    threading.Thread(target=go, daemon=True).start()


def flow_alias():
    with _lock:
        names = [r["flow"] for r in _running.values()]
    fl = flows()
    set_alias("FlowCommand-O_314833008",
              "執行中：" + "、".join(fl.get(n, (n,))[0] for n in names) if names else "待命")


def channel():
    with st.database() as db:
        r = db.execute("SELECT channel FROM timer_commands WHERE channel != '' "
                       "ORDER BY created DESC LIMIT 1").fetchone()
    return os.getenv("SMARTLIFE_CHANNEL_ID") or (r["channel"] if r else "")


def announce(text, **extra):
    """Device-initiated event to Discord / Bulb through FlowResult-I."""
    ch = channel()
    if not ch:
        return
    with st.database() as db:
        st.emit(db, st.anchor(db, ch, "auto"), text, source="auto", **extra)


# ---------- ODF RuleFired-O: IoTtalk's verdict ----------

def receive_verdict(data, now=None):
    now = time.time() if now is None else now
    try:
        raw = data[0] if isinstance(data, (list, tuple)) else data
        v = json.loads(raw)
        hold = {int(x) for x in v.get("true", [])}
        sent = float(v.get("t") or 0)
    except (ValueError, TypeError, AttributeError):
        print("[AutoEngine] bad verdict", repr(data)[:120], flush=True)
        return []
    if now - sent > 120:                      # stale (e.g. after a restart)
        return []
    fired = []
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        for r in db.execute("SELECT * FROM auto_rules WHERE enabled = 1").fetchall():
            on = r["id"] in hold
            # edge: fire once per true period; a period that starts inside the
            # cooldown fires when the cooldown ends (if still true)
            fire = on and not r["active"] and now - r["last_fired"] >= r["cooldown"] and                 now >= (r["snooze_until"] or 0)
            if fire:
                fired.append(dict(r))
                db.execute("UPDATE auto_rules SET last_fired = ? WHERE id = ?", (now, r["id"]))
            db.execute("UPDATE auto_rules SET active = ? WHERE id = ?",
                       (1 if fire or on and r["active"] else 0, r["id"]))
    try:
        ctx = json.loads(_out["payload"] or "{}").get("ctx", {})
    except ValueError:
        ctx = {}
    write_state({"t": now, "sent": sent, "true": sorted(hold), "n": v.get("n"), "ctx": ctx})
    set_alias("RuleFired-O_314833008", f"{len(hold)}/{v.get('n', '?')} 條成立")
    for r in fired:
        if r["flow"] not in (fl := flows()):
            continue
        label = fl[r["flow"]][0]
        rid = start(r["flow"], f"規則：{r['name']}")
        # Discord buttons (bot renders them; a click goes back through IoTtalk)
        buttons = ([["停止這次流程", f"stop:{rid}"]] if rid else []) + [
            ["暫停此規則 1 小時", f"snooze:{r['id']}:3600"], ["停用此規則", f"disable:{r['id']}"]]
        announce(f"⚙️ IoTtalk 規則成立：「{r['name']}」→ 執行流程「{label}」", buttons=buttons)
    return [r["name"] for r in fired]


# ---------- flow runner ----------

_running = {}            # run id -> {"stop": bool, "flow": name}
_lock = threading.Lock()


def describe(step):
    if "say" in step:
        return "Discord：" + step["say"][:30]
    if "notify" in step:
        return "Windows 通知：" + step["notify"][:30]
    if "label" in step:
        return step["label"]
    if "do" in step:
        t, a = step["do"][:2]
        v = step["do"][2] if len(step["do"]) > 2 else None
        return f"{t} {a}" + (f" {v}" if v and not str(v).startswith("@") else "")
    if "wait" in step:
        return f"等待 {step['wait']} 秒"
    if "until" in step:
        return "等到 " + " 且 ".join(f"{CTX[k][0]} {o} {v}" for k, o, v in step["until"])
    if "event" in step:
        return f"等待事件 {step['event']}"
    if "light" in step:
        v = step["light"]
        return {"save": "記住 Bulb 顏色", "restore": "Bulb 還原"}.get(v, f"Bulb → {v}") if isinstance(v, str) \
            else f"Bulb → rgb{tuple(v)}"
    if "ramp" in step:
        a, b = step["ramp"]
        return f"亮度 {round(a * 100)}% → {round(b * 100)}%"
    return "?"


def plan(name):
    label, steps = flows()[name]
    return label, [describe(s) + (" （條件）" if s.get("when") else "") for s in steps]


def holds(conds, ctx):
    """Same semantics as RULE_FN (used for step conditions)."""
    ns = {}
    exec(RULE_FN, ns)
    out = json.loads(ns["run"](json.dumps({"ctx": ctx, "rules": [[0, conds]]})))
    return 0 in out["true"]


def _save(rid, flow, source, status, steps, started):
    with st.database() as db:
        db.execute("INSERT OR REPLACE INTO auto_runs (id, flow, source, status, steps, started, updated) "
                   "VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (rid, flow, source, status, json.dumps(steps, ensure_ascii=False), started, time.time()))


def start(name, source="手動", sync=False):
    if name not in flows():
        return None
    with _lock:
        if any(r["flow"] == name for r in _running.values()):
            return None                       # same flow already running
        rid = uuid.uuid4().hex[:12]
        _running[rid] = {"stop": False, "flow": name}
    t = threading.Thread(target=run_flow, args=(rid, name, source), daemon=True)
    t.start()
    if sync:
        t.join()
    return rid


def stop(target):
    with _lock:
        hit = [k for k, r in _running.items() if target in (k, r["flow"], "all")]
        for k in hit:
            _running[k]["stop"] = True
    return len(hit)


def _sleep(rid, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if _running[rid]["stop"]:
            return False
        time.sleep(min(0.5, max(0, end - time.time())))
    return True


def _value(v):
    if v == "@home":
        import info
        return info.home_place()
    if v == "@train":
        return settings.get("AUTO_TRAIN")
    return v


def _do(rid, step):
    target, action = step["do"][:2]
    value = _value(step["do"][2]) if len(step["do"]) > 2 else None
    kw = step["do"][3] if len(step["do"]) > 3 else {}
    for attempt in (1, 2):
        cid = st.submit(action, channel(), target=target, value=value, **kw)
        end = time.time() + ACK_TIMEOUT
        while time.time() < end:
            with st.database() as db:
                r = db.execute("SELECT acknowledged FROM timer_commands WHERE id = ?", (cid,)).fetchone()
                ev = db.execute("SELECT body FROM timer_events WHERE request_id = ? AND received = 1 "
                                "ORDER BY rowid DESC LIMIT 1", (cid,)).fetchone()
            if r and r["acknowledged"]:
                text = json.loads(ev["body"]).get("text", "") if ev else ""
                return "ok", (text.splitlines() or [""])[0][:60] + ("（重試後）" if attempt == 2 else "")
            if not _sleep(rid, 0.5):
                return "stop", ""
    return "fail", f"{target} 沒有回應（已重試）"


def _wait_for(rid, test, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if test():
            return "ok"
        if not _sleep(rid, 2):
            return "stop"
    return "timeout"


def _light(color=None, brightness=None):
    ev = {}
    if color is not None:
        ev["light"] = color
    if brightness is not None:
        ev["brightness"] = round(max(0.0, min(1.0, brightness)), 2)
    announce("", **ev)


def run_flow(rid, name, source):
    label, steps = flows()[name]
    log = [[describe(s), "wait", ""] for s in steps]
    started = time.time()
    saved, mark = {}, started
    _save(rid, name, source, "running", log, started)
    flow_alias()
    status = "done"
    try:
        for i, s in enumerate(steps):
            if _running[rid]["stop"]:
                status = "stopped"
                break
            log[i][1] = "run"
            _save(rid, name, source, "running", log, started)
            if s.get("when") and not holds(s["when"], context()):
                log[i][1:] = ["skip", "條件不成立"]
                continue
            res, note = "ok", ""
            rule = source.split("：", 1)[1] if source.startswith("規則：") else label
            if "say" in s:
                announce(s["say"].replace("{rule}", rule))
            elif "notify" in s:
                st.submit("notify", channel(), target="pc", value=s["notify"].replace("{rule}", rule))
            elif "do" in s:
                mark = time.time()           # events caused by this command count
                res, note = _do(rid, s)
            elif "wait" in s:
                res = "ok" if _sleep(rid, s["wait"]) else "stop"
            elif "until" in s:
                res = _wait_for(rid, lambda: holds(s["until"], context()), s.get("timeout", 300))
            elif "event" in s:
                since = mark

                def seen():
                    with st.database() as db:
                        return db.execute("SELECT 1 FROM timer_events WHERE created > ? AND received = 1 "
                                          "AND json_extract(body, '$.kind') = ?", (since, s["event"])).fetchone()
                res = _wait_for(rid, seen, s.get("timeout", 300))
            elif "light" in s:
                v = s["light"]
                if v == "save":
                    try:
                        saved = json.loads((st.DATA / "bulb_state.json").read_text("utf-8"))
                    except (OSError, ValueError):
                        saved = {}
                    note = str(saved.get("color", ""))
                elif v == "restore":
                    if saved.get("color"):
                        _light(saved["color"], saved.get("brightness", 1.0))
                    else:
                        res, note = "skip", "沒有記住的顏色"
                else:
                    _light(v, s.get("brightness"))
            elif "ramp" in s:
                a, b = s["ramp"]
                n = max(1, s.get("steps", 3))
                for k in range(1, n + 1):
                    _light(None, a + (b - a) * k / n)
                    if k < n and not _sleep(rid, s.get("every", 2)):
                        res = "stop"
                        break
            if res == "stop":
                log[i][1] = "stop"
                status = "stopped"
                break
            log[i][1:] = [res, note]
            if res == "fail":
                status = "partial"
            if "light" in s or "ramp" in s or "say" in s or "notify" in s:
                time.sleep(1.2)              # one IoTtalk push per second: keep order visible
    except Exception as e:
        status = "error"
        print("[AutoEngine flow]", name, repr(e), flush=True)
    finally:
        with _lock:
            _running.pop(rid, None)
        _save(rid, name, source, status, log, started)
        flow_alias()
    marks = {"ok": "✓", "skip": "⏭", "fail": "✗", "timeout": "⌛", "stop": "■", "wait": "·", "run": "…"}
    word = {"done": "完成", "partial": "部分失敗", "stopped": "已停止", "error": "出錯"}[status]
    announce(f"🤖 流程「{label}」{word}（{source}）：" + " ".join(marks[x[1]] for x in log))
    return status


def recover():
    """A run left 'running' by a previous process is marked interrupted."""
    with st.database() as db:
        db.execute("UPDATE auto_runs SET status = 'interrupted' WHERE status = 'running'")


# ---------- one sentence -> rule (rule-based, no LLM) ----------

NUM = r"(\d+(?:\.\d+)?)"
METRICS = [  # (words, key) checked in order; longer phrases first
    (("30分後", "30分鐘後", "半小時後"), "co2_30m"),
    (("測站溫度", "戶外溫度", "新竹溫度", "新竹氣溫"), "hc_temp"), (("測站濕度", "戶外濕度", "新竹濕度"), "hc_hum"),
    (("co2", "二氧化碳", "co₂"), "co2"), (("戶外溫度", "室外溫度", "外面溫度"), "outdoor"),
    (("溫度", "室溫", "氣溫"), "temp"), (("濕度",), "humidity"), (("降雨機率", "降雨", "下雨機率"), "rain"),
    (("舒適度",), "comfort"), (("cpu",), "cpu"), (("記憶體", "ram"), "mem"), (("公車",), "bus"),
    (("別組數值", "別組"), "peer"),
    (("耗電", "瓦數", "用電", "功耗"), "watts"),
]
OPS_ZH = [(("以上", "至少", "不低於", ">="), ">="), (("以下", "最多", "不超過", "<="), "<="),
          (("超過", "大於", "高於", "多於", ">"), ">"), (("低於", "小於", "少於", "不到", "<"), "<"),
          (("等於", "=="), "==")]
FLOW_WORDS = [(("省電", "關螢幕"), "power_save"), (("通風", "開窗"), "air"), (("帶傘",), "rain_alert"), (("下班",), "leave"),
              (("早安",), "morning"), (("深度專注",), "deepwork")]


def _hour(s, part):
    h = int(s)
    if part in ("下午", "晚上") and h < 12:
        h += 12
    return h


def _part(part):
    """Conditions found in one clause, and whether anything was left unread.
    Recognisers cut what they match, so '早上7點到9點會下雨' gives both."""
    conds = []
    time_re = r"(早上|上午|下午|晚上)?(\d{1,2})(?:[點:](\d{1,2})?)?分?"
    m = re.search(time_re + r"(?:到|-|~|至)(早上|上午|下午|晚上)?(\d{1,2})(?:[點:](\d{1,2})?)?分?", part)
    if m:
        conds += [["hhmm", ">=", _hour(m.group(2), m.group(1)) * 100 + int(m.group(3) or 0)],
                  ["hhmm", "<", _hour(m.group(5), m.group(4) or m.group(1)) * 100 + int(m.group(6) or 0)]]
        part = part.replace(m.group(0), "")
    m = re.search(time_re + r"(以後|之後|後)", part)
    # "6點以後" is a time; "30分後" (no 點 / colon / 早上…) is the CO2 forecast key
    if m and (m.group(1) or "點" in m.group(0) or ":" in m.group(0)):
        conds.append(["hhmm", ">=", _hour(m.group(2), m.group(1)) * 100 + int(m.group(3) or 0)])
        part = part.replace(m.group(0), "")
    for words, cond in ((("平日", "週一到週五", "上班日"), ["weekday", "<=", 5]), (("週末", "假日"), ["weekday", ">=", 6]),
                        (("讀書", "專注"), ["mode", "==", "study"]), (("休息時", "在休息"), ["mode", "==", "break"]),
                        (("會下雨",), ["rain", ">=", 60]), (("不舒服", "不舒適"), ["comfort", "<", 60])):
        w = next((w for w in words if w in part), None)
        if w:
            conds.append(cond)
            part = part.replace(w, "")
    m = re.search(r"離開(?:電腦)?(?:超過)?" + NUM + r"?(分鐘|分|小時)?", part)
    if m:
        mins = float(m.group(1) or 5) * (60 if m.group(2) == "小時" else 1)
        conds.append(["idle", ">=", int(mins * 60)])
        part = part.replace(m.group(0), "")
    for words, key in METRICS:
        w = next((w for w in words if w in part), None)
        if not w:
            continue
        rest = part.replace(w, "", 1)
        n = re.search(NUM, re.sub(r"co[2₂]", "", rest))
        op = next((o for ws, o in OPS_ZH if any(x in rest for x in ws)), None)
        if n and op:
            v = float(n.group(1))
            conds.append([key, op, int(v) if v.is_integer() else v])
            part = ""
        break
    left = re.sub(r"[在的時候而我是了度分%°c\d]|時", "", part)
    return conds, left


def parse_rule(text):
    """'CO2 超過 1000 而且在讀書就提醒我通風' -> (rule dict or None, notes).
    Only known context keys, operators and flows come out; anything not
    understood is reported, never guessed into an action."""
    raw = re.sub(r"^\s*(新增)?規則\s*[:：]?\s*", "", str(text or "")[:100])
    t = raw.lower().replace(" ", "").replace("，", ",").replace("：", ":")
    cond_part, _, then = t.partition("就")
    if not then:
        return None, ["要有「…就…」，例：CO2 超過 1000 就提醒我通風"]
    cond_part = re.sub(r"^(如果|當|假如|要是)", "", cond_part)
    conds, notes = [], []
    for part in re.split(r"而且|並且|且|和|,|、|同時", cond_part):
        if not part:
            continue
        got, left = _part(part)
        conds += got
        if left or not got:
            notes.append(f"看不懂「{part}」")
    if notes:
        return None, notes
    if not conds:
        return None, ["沒有找到條件"]
    if len(conds) > 5:
        return None, ["條件最多 5 個"]
    flow = next((f for ws, f in FLOW_WORDS if any(w in then for w in ws)), "remind")
    head = re.sub(r"^(如果|當|假如|要是)", "", raw.split("就")[0]).strip()
    name = (f"{head}：{raw.split('就', 1)[1].strip()}" if flow == "remind" else f"{head}→{flows()[flow][0]}")[:40]
    return clean_rule({"name": name, "conds": conds, "flow": flow, "cooldown": 1800}), []


# ---------- ODF FlowCommand-O ----------

def execute(action, value):
    name, _, mode = str(value or "").partition(":")
    if action == "flow":
        if name not in flows():
            return "可用流程：" + "、".join(f"{k}（{v[0]}）" for k, v in flows().items())
        label, steps = plan(name)
        if mode == "dry":
            return f"🤖 {label}（預覽，未執行）：" + " → ".join(steps)
        if not start(name, "指令"):
            return f"🤖 流程「{label}」已在執行中"
        return f"🤖 流程「{label}」開始（{len(steps)} 步），完成後回報"
    if action == "stop":
        n = stop(name or "all")
        return f"🤖 已要求停止 {n} 個流程" if n else "🤖 沒有執行中的流程"
    if action in ("snooze", "disable"):
        rid = name
        rows = {r["id"]: r["name"] for r in rules()}
        if not rid.isdigit() or int(rid) not in rows:
            return "🤖 找不到這條規則"
        if action == "disable":
            set_rule(int(rid), enabled=False)
            return f"🤖 規則「{rows[int(rid)]}」已停用（Dashboard 自動化分頁可重新啟用）"
        sec = int(mode) if mode.isdigit() else 3600
        snooze(int(rid), sec)
        return f"🤖 規則「{rows[int(rid)]}」暫停 {sec // 60} 分鐘"
    if action == "rule_add":
        rule, notes = parse_rule(value)
        if not rule:
            return "🤖 沒有建立規則：" + "；".join(notes)
        rid = add_rule(rule)
        cond = " 且 ".join(f"{CTX[k][0]} {o} {v}" for k, o, v in rule["conds"])
        return (f"🤖 已新增規則 #{rid}「{rule['name']}」：{cond} → {flows()[rule['flow']][0]}"
                f"（IoTtalk Join 34 下一次判斷就生效）" + ("；" + "；".join(notes) if notes else ""))
    if action == "flows":
        return "🤖 流程：" + "；".join(f"{k}（{v[0]}，{len(v[1])} 步）" for k, v in flows().items())
    if action == "rules":
        st_ = read_state()
        hold = set(st_.get("true", []))
        fl = flows()
        lines = [f"{'🟢' if r['id'] in hold else '⚪'}{'' if r['enabled'] else '（停用）'} {r['name']} → "
                 f"{fl.get(r['flow'], (r['flow'],))[0]}" for r in rules()]
        when = time.strftime("%H:%M:%S", time.localtime(st_["t"])) if st_.get("t") else "尚未"
        return f"⚙️ 規則（IoTtalk 最近判斷 {when}）：\n" + "\n".join(lines)
    return f"不支援的自動化指令：{action}"


def receive_command(data):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, data, "auto")
        if not cmd:
            return
    try:
        text = execute(cmd["action"], cmd.get("value"))
    except Exception as e:
        text = f"自動化指令失敗：{e!r}"
    with st.database() as db:
        st.emit(db, cmd["id"], text, ack=True, source="auto")
    print("[AutoEngine Command]", cmd["action"], "->", text[:80], flush=True)
