"""AutoEngine offline: IoTtalk rule function, edge firing, flow runner.
Run: py tests\\test_automation.py
"""
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st
real_sleep = time.sleep

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA, st.BASE = tmp / "test.db", tmp, tmp
st.init_db()
import automation as au
au.STATE = tmp / "auto_state.json"
au.channel = lambda: "42"
au.ACK_TIMEOUT = 1
au.init()
au.init()                                                   # seeding happens once
assert len(au.rules()) == len(au.DEFAULT_RULES)

# the exact function uploaded to IoTtalk Join 34
ns = {}
exec(au.RULE_FN, ns)
run = ns["run"]
out = json.loads(run(json.dumps({"t": 5, "ctx": {"co2": 1200, "mode": "study", "hhmm": 730, "app": "Code.exe"},
                                 "rules": [[1, [["co2", ">", 1000], ["mode", "==", "study"]]],
                                           [2, [["co2", ">", 1000], ["mode", "==", "break"]]],
                                           [3, [["rain", ">=", 60]]],              # missing key -> false
                                           [4, [["hhmm", ">=", 700], ["hhmm", "<", 900]]],
                                           [5, [["app", "==", "code.exe"]]],         # case-insensitive
                                           [6, [["app", ">", 3]]]]})))
assert out == {"t": 5, "true": [1, 4, 5], "n": 6}, out
assert run(None) is None and run("not json") is None

# seed versions: a newer version adds only its own rules, once
(tmp / ".auto_seeded").write_text("1")
with st.database() as db:
    db.execute("DELETE FROM auto_rules WHERE id > 4")
au.init()
assert [r["name"] for r in au.rules()][-3:-1] == ["CO₂ 預測 30 分後超標", "室內不舒適"]
au.init()
assert len(au.rules()) == 7

# pose context: only events that came back through IoTtalk (received = 1)
now = time.time()
with st.database() as db:
    for i, (kind, rec) in enumerate([("head_down", 1), ("look_away", 1), ("head_down", 0),
                                     ("away", 1), ("pose_score", 1)]):
        extra = {"state": "PRESENT", "score": 72} if kind == "pose_score" else {}
        db.execute("INSERT INTO timer_events (id, body, created, received, source) VALUES (?, ?, ?, ?, ?)",
                   (f"p{i}", json.dumps({"source": "pose", "kind": kind, **extra}), now - 30, rec, "pose"))
c = au.pose_context(now)
assert c == {"distract_10m": 2, "pose": "PRESENT", "pose_score": 72}, c
assert au.pose_context(now + 700) == {"distract_10m": 0}
assert "refocus" in au.flows() and "head_down" in au.EVENTS

# Join 37 comfort function (uploaded as-is): order temperature, humidity, CO2
ns = {}
exec(au.COMFORT_FN, ns)
cf = ns["run"]
assert cf(25, 60, 450) == "Comfort_314833008: 100"
assert cf(33, 80, 450) == "Comfort_314833008: 61"            # THI 30.9 -> hot and humid
assert cf(25, 60, 1600) == "Comfort_314833008: 60"           # CO2 penalty capped at 40
assert cf(25, None, 400) is None and cf(25) is None

# trend / forecast / anomaly from M2 history
base = 1_000_000.0
pts = [(base + 60 * i, 400.0) for i in range(300)] + [(base + 60 * (300 + i), 400 + 10 * i) for i in range(30)]
slope, last, z = au.trend(pts, pts[-1][0])
assert abs(slope * 600 - 100) < 1 and last == 690 and z > 3
assert au.trend(pts[:4], pts[3][0]) is None
with st.database() as db:
    db.execute("CREATE TABLE IF NOT EXISTS weather_history (ts REAL, metric TEXT, value REAL)")
    now0 = time.time()
    db.executemany("INSERT INTO weather_history VALUES (?, 'co2', ?)",
                   [(now0 - 60 * (60 - i), 500 + 5 * i) for i in range(60)])
a = au.analytics(now0)
assert a["co2_trend"] == 50 and a["co2_30m"] == 945, a          # 795 + 150
with st.database() as db:
    db.execute("DELETE FROM weather_history")

# one sentence -> rule (rule-based; unknown words are reported, never guessed)
P = au.parse_rule
r, _ = P("如果早上7點到9點會下雨就提醒我帶傘")
assert r["conds"] == [["hhmm", ">=", 700], ["hhmm", "<", 900], ["rain", ">=", 60]] and r["flow"] == "rain_alert"
assert P("CO2 超過 1000 而且在讀書就通風")[0]["conds"] == [["co2", ">", 1000], ["mode", "==", "study"]]
assert P("30分鐘後 CO2 超過 900 就通風")[0]["conds"] == [["co2_30m", ">", 900]]
assert P("平日 晚上6點以後 就下班")[0]["conds"] == [["hhmm", ">=", 1800], ["weekday", "<=", 5]]
r, _ = P("溫度超過30度就提醒我開冷氣")
assert r["flow"] == "remind" and r["name"] == "溫度超過30度：提醒我開冷氣" and r["conds"] == [["temp", ">", 30]]
assert P("CPU 高於 90 且離開電腦 10 分鐘就提醒我")[0]["conds"] == [["cpu", ">", 90], ["idle", ">=", 600]]
assert P("溫度很高就提醒我") == (None, ["看不懂「溫度很高」"])
assert P("今天天氣好嗎")[0] is None and P("rm -rf / 就 shell")[0] is None
import assistant
assert assistant.parse("如果 CO2 超過 1000 就提醒我通風")["intent"] == "auto_rule"
assert assistant.parse("現在溫度多少")["intent"] == "weather"
n0 = len(au.rules())
assert "已新增規則" in au.execute("rule_add", "濕度 70% 以上就提醒我除濕") and len(au.rules()) == n0 + 1
assert "沒有建立規則" in au.execute("rule_add", "隨便說說") and len(au.rules()) == n0 + 1
with st.database() as db:
    db.execute("DELETE FROM auto_rules WHERE name LIKE '濕度%'")

# Dashboard validation
assert au.clean_rule({"name": "x", "conds": [["co2", ">", "900"]], "flow": "air"})["conds"] == [["co2", ">", 900]]
assert au.clean_rule({"name": "x", "conds": [["co2", "~", 1]], "flow": "air"}) is None
assert au.clean_rule({"name": "x", "conds": [["rm", ">", 1]], "flow": "air"}) is None
assert au.clean_rule({"name": "x", "conds": [["co2", ">", 1]], "flow": "shell"}) is None
assert au.clean_rule({"name": "x", "conds": [["app", ">", "abc"]], "flow": "air"}) is None
assert au.clean_rule({"name": "x", "conds": [["app", "==", "code.exe"]], "flow": "air"})

# context snapshot from local state
now = time.time()
(tmp / "weather_state.json").write_text(json.dumps({"co2": {"value": 1234.5, "timestamp": now},
                                                     "temperature": {"value": 20, "timestamp": now - 999}}))
au.info_home = None
c = au.context(now)
assert c["co2"] == 1234.5 and "temp" not in c and c["mode"] == "idle" and 0 <= c["hhmm"] <= 2359
p = json.loads(au.payload(now))
assert [r[0] for r in p["rules"]] == [r["id"] for r in au.rules() if r["enabled"]] and len(p["rules"]) == 5   # disabled not sent

# verdicts: fire on the false -> true edge, then cooldown
started = []
au.start = lambda name, source="", sync=False: started.append(name) or "0123456789ab"
assert au.receive_verdict([json.dumps({"t": now, "true": [1], "n": 3})], now) == ["CO₂ 偏高又在讀書"]
assert au.receive_verdict([json.dumps({"t": now, "true": [1], "n": 3})], now + 20) == []      # still true
assert au.receive_verdict([json.dumps({"t": now, "true": [], "n": 3})], now + 40) == []
assert au.receive_verdict([json.dumps({"t": now, "true": [1], "n": 3})], now + 60) == []      # cooldown
assert au.receive_verdict([json.dumps({"t": now, "true": [1]})], now + 4000) == []           # stale
assert au.receive_verdict([json.dumps({"t": now + 4000, "true": [1]})], now + 4000) == ["CO₂ 偏高又在讀書"]
assert started == ["air", "air"] and au.read_state()["true"] == [1]
# the notice carries Discord buttons the bot accepts (stop run, snooze, disable)
with st.database() as db:
    ev = json.loads(db.execute("SELECT body FROM timer_events WHERE source = 'auto' ORDER BY rowid DESC LIMIT 1").fetchone()[0])
assert "規則成立" in ev["text"] and [b[1] for b in ev["buttons"]][-2:] == ["snooze:1:3600", "disable:1"], ev["buttons"]
assert all(st.BUTTON_CMD.fullmatch(b[1]) for b in ev["buttons"])
# snooze blocks the next rising edge; execute() is what the button sends through IoTtalk
au.receive_verdict([json.dumps({"t": now + 4000, "true": []})], now + 4000)
assert "暫停 60 分鐘" in au.execute("snooze", "1:3600")
au.receive_verdict([json.dumps({"t": time.time(), "true": [1]})], time.time())
assert started == ["air", "air"]
au.snooze(1, 0)
assert "已停用" in au.execute("disable", "1") and not au.rules()[0]["enabled"]
assert "找不到" in au.execute("snooze", "999:60")
au.set_rule(1, enabled=True)
assert au.receive_verdict(["garbage"], now) == []
del au.start
import importlib
au = importlib.reload(au)
au.STATE, au.channel, au.ACK_TIMEOUT = tmp / "auto_state.json", (lambda: "42"), 1
au.context = lambda now=None, need=(): {"rain": 80, "co2": 700, "hhmm": 1200}


# a fake IoTtalk + device: acks every command except music, answers timer study with study_done
def device(stop):
    while not stop.is_set():
        with st.database() as db:
            for r in db.execute("SELECT id, body FROM timer_commands WHERE processed = 0").fetchall():
                cmd = json.loads(r["body"])
                db.execute("UPDATE timer_commands SET processed = 1 WHERE id = ?", (r["id"],))
                if cmd["target"] == "music":
                    continue
                st.emit(db, r["id"], f"{cmd['target']} {cmd['action']} ok", ack=True, source=cmd["target"])
                db.execute("UPDATE timer_commands SET acknowledged = 1 WHERE id = ?", (r["id"],))
                if cmd["action"] == "study":
                    st.emit(db, r["id"], "", source="timer", kind="study_done")
            db.execute("UPDATE timer_events SET received = 1")
        real_sleep(0.05)


stop = threading.Event()
threading.Thread(target=device, args=(stop,), daemon=True).start()
(tmp / "bulb_state.json").write_text(json.dumps({"color": [1, 2, 3], "brightness": 0.7}))
au.time.sleep = lambda s: None if s > 0.6 else real_sleep(0.01)         # fast waits (global time module)
au.FLOWS["t"] = ("測試", [
    {"say": "hi"}, {"light": "save"}, {"light": [9, 9, 9]}, {"ramp": [1.0, 0.0], "steps": 2, "every": 0},
    {"do": ("info", "weather", "@home")}, {"do": ("music", "stop")},
    {"notify": "rain", "when": [["rain", ">=", 60]]}, {"notify": "dry", "when": [["rain", "<", 60]]},
    {"until": [["co2", "<", 800]], "timeout": 5}, {"do": ("timer", "study", None, {"seconds": 3})},
    {"event": "study_done", "timeout": 5}, {"light": "restore"}])
au.start("t", "test", sync=True)
r = au.runs(1)[0]
assert r["status"] == "partial", r                                  # music never answered
assert [s[1] for s in r["steps"]] == ["ok", "ok", "ok", "ok", "ok", "fail", "ok", "skip", "ok", "ok", "ok", "ok"], r
assert "info weather ok" in r["steps"][4][2]
with st.database() as db:
    evs = [json.loads(b) for (b,) in db.execute("SELECT body FROM timer_events WHERE source = 'auto' ORDER BY rowid")]
    cmds = [json.loads(b) for (b,) in db.execute("SELECT body FROM timer_commands WHERE json_extract(body,'$.action') != 'notice' ORDER BY rowid")]
lights = [(e.get("light"), e.get("brightness")) for e in evs if e.get("light") or e.get("brightness") is not None]
assert lights == [([9, 9, 9], None), (None, 0.5), (None, 0.0), ([1, 2, 3], 0.7)], lights
assert [c["target"] for c in cmds].count("music") == 2                      # retried once
assert [c["value"] for c in cmds if c["target"] == "pc"] == ["rain"]       # dry skipped
assert "部分失敗" in evs[-1]["text"] and "✗" in evs[-1]["text"]

# stop request, one run per flow, command path
au.FLOWS["slow"] = ("慢", [{"wait": 30}, {"say": "never"}])
au.time.sleep = real_sleep
rid = au.start("slow", "test")
time.sleep(0.2)
assert au.start("slow", "test") is None and au.stop("slow") == 1
for _ in range(50):
    if not au._running:
        break
    time.sleep(0.1)
assert au.runs(1)[0]["status"] == "stopped" and au.runs(1)[0]["steps"][1][1] == "wait"
assert "預覽" in au.execute("flow", "leave:dry") and "可用流程" in au.execute("flow", "nope")
assert "已在執行" not in au.execute("flow", "demo:dry")
assert "規則" in au.execute("rules", "") and "沒有執行中" in au.execute("stop", "")
_, steps = au.plan("leave")
assert steps[5].endswith("（條件）") and "亮度 100% → 10%" in steps

# custom flows: validation clamps values and only allows DO_MENU actions
bad = [{"name": "x", "steps": [{"do": "rm -rf"}]}, {"name": "x", "steps": [{"exec": "x"}]},
       {"name": "", "steps": [{"say": "a"}]}, {"name": "x", "steps": []},
       {"name": "x", "steps": [{"light": "abc"}]}, {"name": "x", "steps": [{"event": "boom"}]},
       {"name": "x", "steps": [{"until": [["nope", ">", 1]]}]}, {"name": "x", "steps": [{"say": "a"}] * 21},
       {"name": "x", "steps": [{"say": "a", "when": [["co2", ">", "high"]]}]}]
assert all(au.clean_flow(b) is None for b in bad)
f = au.clean_flow({"name": " 晚安 ", "steps": [
    {"light": [300, -5, 10], "brightness": 2}, {"wait": 99999}, {"do": "music_stop"},
    {"ramp": [1, 0], "steps": 50, "every": 0}, {"say": "晚安", "when": [["hhmm", ">=", "2200"]]},
    {"event": "study_done", "timeout": 1}]})
assert f["name"] == "晚安" and f["steps"][0] == {"light": [255, 0, 10], "brightness": 1.0}
assert f["steps"][1] == {"wait": 3600} and f["steps"][3] == {"ramp": [1.0, 0.0], "steps": 10, "every": 1}
assert f["steps"][4]["when"] == [["hhmm", ">=", 2200]] and f["steps"][5]["timeout"] == 10
fid = au.save_flow(f)
key = f"c{fid}"
assert key in au.flows() and au.plan(key)[1][2] == "停止本機音樂"
assert au.flows()[key][1][2]["do"] == ("music", "stop")
assert au.save_flow(f, 999) is None and au.save_flow({**f, "name": "晚安2"}, fid) == fid
rule = au.clean_rule({"name": "用自訂流程", "conds": [["co2", ">", 1]], "flow": key})
assert rule and au.clean_rule({"name": "x", "conds": [["co2", ">", 1]], "flow": "c999"}) is None
rid = au.add_rule(rule)
assert au.delete_flow(fid) == 1 and key not in au.flows()
assert not next(r for r in au.rules() if r["id"] == rid)["enabled"]       # its rule is disabled
assert "用自訂流程 → " + key in au.execute("rules", "")                     # dangling flow still listed

# live status as IoTtalk DF aliases: only on change, never blocking
sent = []
import requests
requests.get = lambda url, params=None, timeout=None: sent.append((url, params["name"])) or \
    type("R", (), {"raise_for_status": lambda self: None})()
au.ALIAS = ("https://srv", "dev")
au.set_alias("Context-I_314833008", "CO₂ 800・待命")
au.set_alias("Context-I_314833008", "CO₂ 800・待命")
time.sleep(0.3)
assert sent == [("https://srv/set_alias/dev/Context-I_314833008/alias", "Context-I_314833008｜CO₂ 800・待命")], sent
import iottalk_rebind
assert iottalk_rebind.feature(sent[0][1]) == "Context-I_314833008"
au.ALIAS = None
stop.set()
print("PASS test_automation")
