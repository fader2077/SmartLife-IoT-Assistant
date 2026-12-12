"""SmartLife Web Dashboard (local only: http://127.0.0.1:5000).

Read side: smartlife.db + bulb_state.json + weather_state.json (polling).
Write side: whitelisted intents -> ui_requests table -> bot executes them
with the same controller as Discord/voice, so every action still goes
through IoTtalk. The dashboard never writes device state itself.

Run: py dashboard.py
"""

import json
from pathlib import Path
import time
import logging

from flask import Flask, jsonify, request, send_from_directory, abort

import smart_timer as st
import gps
import watchdog
import pc as pc_mod
import life
import discord_log

app = Flask(__name__, static_folder=None)   # /static served from web/static
WEB = st.BASE / "web"

from assistant import validate as valid   # one whitelist for web, voice, LLM

# the page polls /api/state every 2 s: keep request lines out of the log
logging.getLogger("werkzeug").setLevel(logging.WARNING)
app.config["MAX_CONTENT_LENGTH"] = 1_000_000      # biggest body: a 400 KB phone frame

# ---- web security (OWASP: secure headers, CSRF, DNS rebinding) ----
# SQL injection: every query in this project uses ? placeholders; user text
# is only ever a bound parameter (tests/test_dashboard_security.py checks it).
# XSS: the page escapes device / Discord text (core.js esc) and the CSP below
# allows no inline script, so injected markup could not run anyway.
import os
LOCAL_HOSTS = {"127.0.0.1:5000", "localhost:5000", "127.0.0.1", "localhost"} | set(
    filter(None, os.getenv("DASHBOARD_HOSTS", "").split(",")))
CSP = ("default-src 'self'; script-src 'self'; "
       "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


def phone_route():
    return request.path == "/phone" or request.path.startswith("/api/phone/")


@app.before_request
def guard():
    # phone routes come through Tailscale with their own token (phone_ok)
    if phone_route():
        return None
    # DNS rebinding: a web page re-pointing its own domain at 127.0.0.1 would
    # send its own Host header; only the local names are served
    if request.host not in LOCAL_HOSTS:
        abort(403)
    # CSRF: another site's page may POST to 127.0.0.1; browsers always send
    # Origin on cross-site POSTs, so a foreign Origin is refused
    if request.method == "POST":
        origin = request.headers.get("Origin")
        if origin and origin.split("://", 1)[-1] != request.host:
            abort(403)
        if not request.is_json:
            abort(415)                     # no form / text/plain "simple" requests
    return None


@app.after_request
def headers(resp):
    if not phone_route():                  # the phone page needs camera / location
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["Permissions-Policy"] = "camera=(), microphone=(self), geolocation=()"   # mic: question box only
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    if request.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    elif request.path == "/":                # new builds show up on a plain reload
        resp.headers["Cache-Control"] = "no-cache"
    return resp


def read_json(name):
    try:
        return json.loads((st.DATA / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


DIST = WEB / "dist"            # React + Tailwind build (web/app, `npm run build`)


@app.get("/")
def index():
    if (DIST / "index.html").is_file():
        return send_from_directory(DIST, "index.html")
    return send_from_directory(WEB, "dashboard.html")


@app.get("/classic")
def classic():
    """The previous plain-JS Dashboard, kept for comparison."""
    return send_from_directory(WEB, "dashboard.html")


@app.get("/assets/<path:name>")
def built_asset(name):
    return send_from_directory(DIST / "assets", name)


@app.get("/static/<path:name>")
def static_file(name):
    return send_from_directory(WEB / "static", name)


def pomodoro():
    """{"k": round, "n": rounds} while a /pomodoro cycle runs, else None."""
    import summary
    v = summary.kv_get("pomodoro")
    p = json.loads(v) if v else None
    return {"k": p["k"], "n": p["n"]} if p else None


@app.get("/fun_out/<name>")
def fun_image(name):
    # FunHub images only (drawn locally); no other folder is served
    if not name.endswith(".png") or "/" in name or "\\" in name:
        abort(404)
    return send_from_directory(st.BASE / "fun_out", name)


@app.get("/api/pose/photo/<int:pid>/<kind>")
def pose_photo(pid, kind):
    # JPEG stored by pose.snapshot() in SQLite (raw frame or skeleton)
    if kind not in ("raw", "pose"):
        abort(404)
    with st.database() as db:
        r = db.execute(f"SELECT {kind} FROM pose_photos WHERE id = ?", (pid,)).fetchone()
    if not r or not r[0]:
        abort(404)
    return app.response_class(r[0], mimetype="image/jpeg")


@app.get("/fun_card")
def fun_card():
    # picture of one card in the gacha pool (drawn locally, cached); only pool names
    n = request.args.get("n", "")
    import funhub
    stars = next((s for s, names in funhub.pool().items() if n in names), None)
    if stars is None:
        abort(404)
    p = funhub.card_art(n, stars)
    return send_from_directory(p.parent, p.name)


@app.post("/api/gacha/upload")
def gacha_upload():
    """Admin page: a character picture for a new card. Checked as an image,
    downscaled, saved as PNG under gacha_custom/ (git-ignored); the card itself
    is added by the admin_card_add command (through IoTtalk)."""
    import hashlib
    import io
    import funhub
    from PIL import Image
    import base64
    import binascii
    data = str((request.get_json(silent=True) or {}).get("data", ""))   # JSON only (CSRF guard)
    try:
        raw = base64.b64decode(data.split(",", 1)[-1][:12 * 1024 * 1024], validate=True)
    except (binascii.Error, ValueError):
        abort(400)
    if not raw or len(raw) > 8 * 1024 * 1024:
        abort(400)
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception:
        abort(400)
    im = im.convert("RGBA")
    im.thumbnail((1024, 1024))
    name = hashlib.sha1(raw).hexdigest()[:16] + ".png"
    funhub.CUSTOM_DIR.mkdir(parents=True, exist_ok=True)
    im.save(funhub.CUSTOM_DIR / name)
    return jsonify({"file": name})


def gacha_pool(g):
    """Every card by rarity with how many the user owns, and the real rates."""
    import funhub
    bag = (g or {}).get("bag", {})
    banners = funhub.gacha_state().get("banners", {}) if g else {}
    ad = funhub.admin()
    rules = {k: {"name": r["name"], "base5": ad.get("base5", r["base5"]), "base4": ad.get("base4", r["base4"]), "soft": r["soft"],
                 "hard5": r["hard5"], "hard4": r["hard4"],
                 "left": r["hard5"] - banners.get(k, {}).get("p5", 0),
                 "guar": banners.get(k, {}).get("guar", False)} for k, r in funhub.RULES.items()}
    return {"cards": {str(k): [[n, bag.get(n, 0)] for n in v] for k, v in sorted(funhub.pool().items(), reverse=True)},
            "rules": rules, "up": funhub.featured(), "pulls": (g or {}).get("pulls", 0),
            "admin": {**funhub.admin(), "custom": [c["name"] for c in funhub.custom_cards()]}}


def fun_state(db):
    """Latest FunHub reply delivered through IoTtalk, quiz and gacha state."""
    import summary
    r = db.execute("SELECT body FROM timer_events WHERE source = 'fun' AND "
                   "json_extract(body, '$.text') != '' AND received = 1 "
                   "ORDER BY rowid DESC LIMIT 1").fetchone()
    pic = db.execute("SELECT body FROM timer_events WHERE source = 'fun' AND "
                     "json_extract(body, '$.files') IS NOT NULL AND received = 1 "
                     "ORDER BY rowid DESC LIMIT 1").fetchone()
    img = [p for p in json.loads(pic["body"]).get("files") or []
           if p.endswith(".png")] if pic else []
    fun = {"text": json.loads(r["body"])["text"],
           "image": Path(img[0]).name if img else None} if r else None
    g = json.loads(summary.kv_get("gacha") or "null")
    q = json.loads(summary.kv_get("quiz") or "null")
    return {"fun": fun,
            "gacha": {"tickets": g.get("tickets", 0)} if g else None,
            "gacha_pool": gacha_pool(g),
            "quiz": q.get("shown") if q and q.get("day") == time.strftime("%Y-%m-%d") else None}


@app.get("/api/state")
def state():
    now = time.time()
    weather = {k: {"value": v.get("value"),
                   "age": round(now - v.get("timestamp", 0))}
               for k, v in read_json("weather_state.json").items()}
    with st.database() as db:
        job = db.execute("SELECT mode, due, paused_left FROM timer_jobs "
                         "WHERE id = 'focus'").fetchone()
        todos = [dict(r) for r in db.execute(
            "SELECT id, title FROM todos WHERE done = 0 ORDER BY id LIMIT 10")]
        events = [dict(source=r["source"], time=r["created"],
                       text=json.loads(r["body"]).get("text", ""))
                  for r in db.execute(
                      "SELECT source, created, body FROM timer_events "
                      "WHERE json_extract(body, '$.text') != '' "
                      "ORDER BY rowid DESC LIMIT 25")]
        last_seen = {r["source"]: round(now - r["t"]) for r in db.execute(
            "SELECT source, MAX(created) t FROM timer_events GROUP BY source")}
        music = db.execute(
            "SELECT body FROM timer_events WHERE source = 'music' AND "
            "json_extract(body, '$.text') LIKE '%🎵%' "
            "ORDER BY rowid DESC LIMIT 1").fetchone()
        trip = db.execute("SELECT MAX(id) FROM trips").fetchone()[0]
        pts = [[r["lat"], r["lng"]] for r in db.execute(
            "SELECT lat, lng FROM gps_points WHERE trip_id = ? ORDER BY ts",
            (trip,))] if trip else []
        voice_busy = {r["a"]: r["created"] for r in db.execute(
            "SELECT json_extract(body, '$.action') a, MAX(created) created "
            "FROM timer_commands WHERE json_extract(body, '$.target') = 'voice' "
            "AND acknowledged = 0 AND created > ? GROUP BY a", (now - 30,))}
        # silent PoseMonitor heartbeats (score every 30 s) -> 10-minute trend
        pose_trend = [[round(r["created"]), r["s"]] for r in db.execute(
            "SELECT created, json_extract(body, '$.score') s FROM timer_events "
            "WHERE source = 'pose' AND json_extract(body, '$.kind') = "
            "'pose_score' AND created > ? ORDER BY rowid", (now - 600,))]
        photo = db.execute("SELECT id, created, source, status FROM pose_photos "
                           "ORDER BY id DESC LIMIT 1").fetchone()
        # silent PCAgent heartbeat, only once IoTtalk delivered it (received)
        pc = db.execute(
            "SELECT body, created FROM timer_events WHERE source = 'pc' AND "
            "json_extract(body, '$.kind') = 'pc_stats' AND received = 1 "
            "ORDER BY rowid DESC LIMIT 1").fetchone()
        media = db.execute(
            "SELECT body FROM timer_events WHERE source = 'pc' AND "
            "json_extract(body, '$.text') LIKE '🎵%' ORDER BY rowid DESC LIMIT 1").fetchone()
        funs = fun_state(db)
        stext = db.execute(
            "SELECT body FROM timer_events WHERE source = 'scene' AND "
            "json_extract(body, '$.text') != '' AND received = 1 "
            "ORDER BY rowid DESC LIMIT 1").fetchone()
        lpic = db.execute(
            "SELECT body FROM timer_events WHERE source = 'pc' AND "
            "json_extract(body, '$.files') IS NOT NULL AND received = 1 "
            "ORDER BY rowid DESC LIMIT 1").fetchone()
        mk = db.execute(
            "SELECT body FROM timer_events WHERE source = 'market' AND "
            "json_extract(body, '$.kind') = 'market_stats' AND received = 1 "
            "ORDER BY rowid DESC LIMIT 1").fetchone()
        mtext = db.execute(
            "SELECT body FROM timer_events WHERE source = 'market' AND "
            "json_extract(body, '$.text') != '' AND received = 1 "
            "ORDER BY rowid DESC LIMIT 1").fetchone()
        mpic = db.execute(
            "SELECT body FROM timer_events WHERE source = 'market' AND "
            "json_extract(body, '$.files') IS NOT NULL AND received = 1 "
            "ORDER BY rowid DESC LIMIT 1").fetchone()
        itext = db.execute(
            "SELECT body FROM timer_events WHERE source = 'info' AND "
            "json_extract(body, '$.text') != '' AND received = 1 "
            "ORDER BY rowid DESC LIMIT 1").fetchone()
        recent = db.execute(
            "SELECT body FROM timer_events WHERE created > ? "
            "ORDER BY rowid DESC LIMIT 1", (now - 6,)).fetchone()
    # assistant avatar state (spritesheet rows in web/dashboard.html)
    last = json.loads(recent["body"]) if recent else {}
    alerts = list(watchdog.problems(now).values())
    if "listen" in voice_busy:
        avatar = "waiting"
    elif "speak" in voice_busy:
        avatar = "waving"
    elif pc and now - pc["created"] < 150 and \
            json.loads(pc["body"])["stats"].get("cpu", 0) >= 85:
        avatar = "hot"                         # SmartPet: CPU busy -> sweating
    elif last.get("kind") == "pc_break":
        avatar = "tired"                       # long continuous use -> rest
    elif "失敗" in last.get("text", "") or last.get("kind") == "stale":
        avatar = "failed"
    elif last.get("kind") in ("study_done", "break_done", "sleep",
                              "fence_enter"):
        avatar = "jumping"
    elif last:
        avatar = "review"
    else:
        avatar = "idle"
    fix = gps.last_fix()
    if fix:
        last_seen["gps"] = round(now - fix["ts"])
    m2 = [v["age"] for v in weather.values()]
    if m2:
        last_seen["m2"] = min(m2)
    return jsonify({
        "now": now,
        "avatar": avatar,
        "alerts": alerts,
        "bulb": read_json("bulb_state.json"),
        "weather": weather,
        "timer": {"mode": job["mode"], "paused": job["paused_left"] is not None,
                  "remaining": round(job["paused_left"]) if job["paused_left"]
                  is not None else max(0, round(job["due"] - now))} if job else None,
        "todos": todos,
        "music": json.loads(music["body"])["text"] if music else None,
        "pose_score": pose_trend[-1][1] if pose_trend and
                      now - pose_trend[-1][0] < 90 else None,
        "pose_trend": pose_trend,
        "pose_photo": dict(photo) if photo else None,
        "pc": json.loads(pc["body"])["stats"] if pc and
              now - pc["created"] < 150 else None,
        "pc_idle_apps": json.loads(pc["body"]).get("idle_apps", []) if pc and
                        now - pc["created"] < 150 else [],
        "pc_week": json.loads(pc["body"]).get("week", []) if pc else [],
        "pomodoro": pomodoro(),
        "today": json.loads(pc["body"]).get("today") if pc else None,
        # None = no calendar configured; [] = nothing today/tomorrow
        "agenda": json.loads(pc["body"]).get("agenda") if pc else None,
        "pc_usage": pc_mod.usage_today(),
        "media": json.loads(media["body"])["text"] if media else None,
        **funs,
        "scene_text": json.loads(stext["body"])["text"] if stext else None,
        "life_today": life.by_category(time.strftime("%Y-%m-%d")),
        "life_image": Path(json.loads(lpic["body"])["files"][0]).name if lpic else None,
        "discord_log": discord_log.recent(25),
        "market": {k: json.loads(mk["body"]).get(k) for k in ("prices", "time")} if mk else None,
        "market_text": json.loads(mtext["body"])["text"] if mtext else None,
        "market_image": Path(json.loads(mpic["body"])["files"][0]).name if mpic else None,
        "info_text": json.loads(itext["body"])["text"] if itext else None,
        "info_table": json.loads(itext["body"]).get("table") if itext else None,
        "derived": read_json("outdoor_state.json"),     # IoTtalk Join 30 / 31 results
        "events": events,
        "last_seen": last_seen,
        "location": fix,
        "trip": pts,
        "route": gps.google_route() if len(pts) > 1 else None,
    })


@app.post("/api/action")
def action():
    body = request.get_json(silent=True) or {}
    if body.get("intent") == "text":
        # free text: the bot parses it like a voice sentence (rules, then LLM)
        text = str(body.get("text", "")).strip()[:100]
        intent = {"intent": "text", "text": text} if text else None
    else:
        intent = valid(body)
    if not intent:
        abort(400)
    with st.database() as db:
        db.execute("INSERT INTO ui_requests (intent, created) VALUES (?, ?)",
                   (json.dumps(intent, ensure_ascii=False), time.time()))
    return jsonify({"queued": intent})


# =================================
# Phone GPS page (reached through Tailscale HTTPS; token required)
# =================================

import os
import hmac
from dotenv import load_dotenv

load_dotenv(st.BASE / ".env")
PHONE_TOKEN = os.getenv("PHONE_TOKEN", "")


def phone_ok():
    sent = request.headers.get("X-Phone-Token") or request.args.get("token", "")
    return bool(PHONE_TOKEN) and hmac.compare_digest(sent, PHONE_TOKEN)


@app.get("/api/chats")
def chat_list():
    import agent
    return jsonify(agent.chats())


@app.post("/api/chats")
def chat_change():
    """{} new chat | {id, title} rename | {id, delete: true}"""
    import agent
    body = request.get_json(silent=True) or {}
    if "id" not in body:
        return jsonify({"id": agent.chat_new()})
    try:
        cid = int(body["id"])
    except (TypeError, ValueError):
        abort(400)
    return jsonify({"changed": agent.chat_edit(cid, body.get("title"), bool(body.get("delete")))})


@app.get("/api/chats/<int:cid>")
def chat_messages(cid):
    import agent
    return jsonify(agent.messages(cid))


@app.post("/api/chats/<int:cid>")
def chat_send(cid):
    """A chat message: InfoHub "ask" command through IoTtalk (Join 28 / 29).
    channel: where a schedule made in the chat posts its runs (the bot's channel)."""
    import agent
    text = str((request.get_json(silent=True) or {}).get("text", ""))
    with st.database() as db:
        last = db.execute("SELECT channel FROM timer_commands WHERE channel != '' "
                          "ORDER BY created DESC LIMIT 1").fetchone()
    rid = agent.chat_send(cid, text, os.getenv("SMARTLIFE_CHANNEL_ID") or (last["channel"] if last else ""))
    return jsonify({"queued": rid}) if rid else (jsonify({"error": "empty or no such chat"}), 400)


@app.get("/api/iottalk")
def iottalk_view():
    """Project wiring + live Monitor values (server side login, see iottalk_live)."""
    import iottalk_live as il
    try:
        topo = il.topology()
        return jsonify({**topo, "live": il.live(), "demo": il.demo, "sim_guard": il.sim_active()})
    except Exception as e:                       # IoTtalk down: say so, keep the page alive
        return jsonify({"error": type(e).__name__, "demo": il.demo}), 503


@app.get("/api/auto")
def auto_view():
    """AutoEngine: rules, IoTtalk's latest verdict + context, flows, recent runs."""
    import automation as au
    import habits
    au.init()
    # not jsonify: it sorts keys, and the context / flow order matters on screen
    return app.response_class(json.dumps({
        "now": time.time(), "ctx": au.CTX, "ops": au.OPS,
        "flows": {k: au.plan(k) for k in au.flows()}, "rules": au.rules(),
        "custom": au.custom_flows(), "menu": {"do": {k: v[0] for k, v in au.DO_MENU.items()}, "events": au.EVENTS},
        "habits": habits.suggestions(),
        "state": au.read_state(), "runs": au.runs(5)}, ensure_ascii=False), mimetype="application/json")


@app.post("/api/auto/flow")
def auto_flow():
    """Save a custom flow (validated: fixed step kinds, DO_MENU actions only),
    or delete one by id (rules that used it are disabled)."""
    import automation as au
    au.init()
    body = request.get_json(silent=True) or {}
    fid = body.get("id")
    if fid is not None:
        try:
            fid = int(fid)
        except (TypeError, ValueError):
            abort(400)
        if body.get("delete"):
            return jsonify({"changed": au.delete_flow(fid)})
    f = au.clean_flow(body)
    if not f:
        abort(400)
    saved = au.save_flow(f, fid)
    if not saved:
        abort(404)
    return jsonify({"id": saved, "key": f"c{saved}"})


@app.post("/api/auto/habit")
def auto_habit():
    """Adopt (-> rule) or dismiss a habit suggestion by key."""
    import habits
    body = request.get_json(silent=True) or {}
    key = str(body.get("key", ""))[:60]
    if body.get("dismiss"):
        habits.dismiss(key)
        return jsonify({"dismissed": True})
    rid = habits.adopt(key)
    return jsonify({"id": rid}) if rid else (jsonify({"error": "not found"}), 404)


@app.post("/api/auto/parse")
def auto_parse():
    """One sentence -> rule preview (not saved; the form shows it for review)."""
    import automation as au
    rule, notes = au.parse_rule(str((request.get_json(silent=True) or {}).get("text", ""))[:100])
    return jsonify({"rule": rule, "notes": notes})


@app.post("/api/auto/rule")
def auto_rule():
    """Add a rule (validated: known context keys, operators and flows only),
    or enable / disable / delete one by id. Running flows goes through
    /api/action -> bot -> IoTtalk like every other command."""
    import automation as au
    au.init()
    body = request.get_json(silent=True) or {}
    if "id" in body:
        try:
            rid = int(body["id"])
        except (TypeError, ValueError):
            abort(400)
        if "snooze" in body:
            try:
                return jsonify({"changed": au.snooze(rid, int(body["snooze"]))})
            except (TypeError, ValueError):
                abort(400)
        n = au.set_rule(rid, enabled=bool(body.get("enabled")), delete=bool(body.get("delete")))
        return jsonify({"changed": n})
    rule = au.clean_rule(body)
    if not rule:
        abort(400)
    return jsonify({"id": au.add_rule(rule)})


@app.get("/api/remote")
def remote_view():
    import remote
    return jsonify(remote.view())


@app.get("/api/peer")
def peer_view():
    """Cross-group device SmartLifeLink: what we publish, what other groups sent."""
    import peerlink
    return jsonify(peerlink.view())


@app.get("/api/power")
def power_api():
    """PC watts, today / month kWh and cost, 24 h chart, what Joins 53 / 54 computed."""
    import power
    return jsonify(power.report())


@app.get("/api/agent/jobs")
def agent_jobs():
    """AI schedules (created by saying / typing "每 3 小時告訴我…")."""
    import agent
    return jsonify([{"id": j["id"], "when": agent._when(j), "question": j["question"],
                     "next": time.strftime("%m/%d %H:%M", time.localtime(j["next_at"]))} for j in agent.jobs()])


@app.post("/api/voice")
def voice_question():
    """Recorded question (base64 audio from the browser, JSON only for the CSRF
    guard) -> ffmpeg 16 kHz mono WAV -> local faster-whisper (.venv-voice,
    stt.py) -> {"text"}. Audio stays in a temp folder and is deleted right away;
    the text is then sent as an InfoHub "ask" through IoTtalk by the page."""
    import base64
    import binascii
    import shutil
    import subprocess
    import tempfile
    data = str((request.get_json(silent=True) or {}).get("data", ""))
    try:
        raw = base64.b64decode(data.split(",", 1)[-1][:8 * 1024 * 1024], validate=True)
    except (binascii.Error, ValueError):
        abort(400)
    if not raw or len(raw) > 5 * 1024 * 1024:
        abort(400)
    tmp = Path(tempfile.mkdtemp())
    try:
        (tmp / "in.bin").write_bytes(raw)
        conv = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp / "in.bin"),
                               "-t", "30", "-ac", "1", "-ar", "16000", str(tmp / "q.wav")], capture_output=True, timeout=30)
        if conv.returncode:
            abort(400)
        r = subprocess.run([str(st.BASE / ".venv-voice" / "Scripts" / "python.exe"), str(st.BASE / "stt.py"),
                            str(tmp / "q.wav")], capture_output=True, timeout=120, cwd=st.BASE)
        text = json.loads(r.stdout.decode("utf-8").strip().splitlines()[-1])["text"] if r.returncode == 0 else ""
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return jsonify({"text": text[:200]})


@app.get("/api/stations")
def stations_list():
    """County -> township -> [[id, name]] for every CWA station (written by the station DA)."""
    try:
        return app.response_class((st.BASE / "hsinchuws314833008" / "groups.json").read_text("utf-8"),
                                  mimetype="application/json")
    except OSError:
        return jsonify({})


@app.post("/api/station")
def station_select():
    """Outdoor weather station: TimerCommand-I -> Join 46 -> StationSelect-O.
    {"name": "屏東"} picks the main station; {"compare": ["恆春", "墾丁"]} (0-3) the compared ones."""
    body = request.get_json(silent=True) or {}
    if "compare" in body:
        names = body["compare"] if isinstance(body["compare"], list) else []
        value = ",".join(str(x).strip()[:20] for x in names[:3] if str(x).strip())
        return jsonify({"queued": st.submit("compare", "", target="station", label="station", value=value)})
    name = str(body.get("name", "")).strip()[:20]
    if not name:
        abort(400)
    return jsonify({"queued": st.submit("select", "", target="station", label="station", value=name)})


@app.post("/api/remote")
def remote_set():
    """Virtual remote (Remote_control IDFs Knob1 / Knob2 / Switch1): only
    brightness / volume 0-100 and light 0/1 are accepted."""
    import remote
    body = request.get_json(silent=True) or {}
    s = remote.set_controls({k: body[k] for k in ("brightness", "volume", "light") if k in body})
    if s is None:
        abort(400)
    return jsonify(s)


@app.get("/api/settings")
def settings_view():
    import settings
    return app.response_class(json.dumps(settings.view(), ensure_ascii=False), mimetype="application/json")


@app.post("/api/settings")
def settings_save():
    """Only known keys, each validated (settings.validate); all or nothing."""
    import settings
    errors = settings.save(request.get_json(silent=True))
    return (jsonify({"errors": errors}), 400) if errors else jsonify({"saved": True})


@app.get("/api/districts")
def districts():
    """Township names for the 資訊 tab's district list (county must be one of 22)."""
    import info
    try:
        return jsonify(info.districts(request.args.get("county", "")))
    except Exception:
        return jsonify([])


_drift = {"busy": False}


@app.get("/api/iottalk/drift")
def iottalk_drift():
    """Latest comparison of the IoTtalk project with iottalk/project_baseline.json."""
    import iottalk_snapshot as snap
    return jsonify({**read_json("iottalk_drift.json"), "busy": _drift["busy"],
                    "has_baseline": snap.BASELINE.exists()})


@app.post("/api/iottalk/drift")
def iottalk_drift_run():
    """Run the comparison now (about a minute, in the background)."""
    import threading
    import iottalk_snapshot as snap
    if _drift["busy"]:
        return jsonify({"started": False})
    _drift["busy"] = True

    def job():
        try:
            snap.check()
        except Exception as e:
            print("[Drift]", repr(e), flush=True)
        finally:
            _drift["busy"] = False
    threading.Thread(target=job, daemon=True).start()
    return jsonify({"started": True})


@app.post("/api/iottalk/sim")
def iottalk_sim():
    """Start the scripted Simulation demo (fixed steps; nothing user-supplied)."""
    import iottalk_live as il
    return jsonify({"started": il.sim_demo()})


@app.get("/api/weather_history")
def weather_history():
    """Last 24 h of M2 readings, averaged into 10-minute buckets."""
    now = time.time()
    out = {"temperature": [], "humidity": [], "co2": []}
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS weather_history "
                   "(ts REAL, metric TEXT, value REAL)")
        for r in db.execute(
                "SELECT metric, CAST(ts / 600 AS INT) * 600 b, AVG(value) v "
                "FROM weather_history WHERE ts > ? GROUP BY metric, b "
                "ORDER BY b", (now - 86400,)):
            if r["metric"] in out:
                out[r["metric"]].append([r["b"], round(r["v"], 2)])
    return jsonify({"now": now, "series": out})


@app.get("/phone")
def phone_page():
    if not phone_ok():
        abort(403)
    return send_from_directory(WEB, "phone.html")


@app.post("/api/phone/fix")
def phone_fix():
    if not phone_ok():
        abort(403)
    d = request.get_json(silent=True) or {}
    try:
        ok = gps.queue_phone_fix(d["lat"], d["lng"], d.get("accuracy", 0))
    except (KeyError, TypeError, ValueError):
        abort(400)
    return jsonify({"queued": ok})


@app.get("/api/phone/state")
def phone_state():
    """What came back through IoTtalk (TripLogger), for the live map."""
    if not phone_ok():
        abort(403)
    now = time.time()
    with st.database() as db:
        trip = db.execute("SELECT * FROM trips WHERE status = 'ACTIVE'"
                          ).fetchone()
        tid = trip["id"] if trip else db.execute(
            "SELECT MAX(id) FROM trips").fetchone()[0]
        pts = [[r["lat"], r["lng"]] for r in db.execute(
            "SELECT lat, lng FROM gps_points WHERE trip_id = ? ORDER BY ts",
            (tid,))] if tid else []
        notices = [json.loads(r["body"])["text"] for r in db.execute(
            "SELECT body FROM timer_events WHERE source = 'gps' "
            "ORDER BY rowid DESC LIMIT 3")]
    fix = gps.last_fix()
    return jsonify({
        "fix": fix, "age": round(now - fix["ts"]) if fix else None,
        "trip": {"id": trip["id"], "distance_m": round(trip["distance_m"]),
                 "minutes": int(now - trip["start"]) // 60} if trip else None,
        "points": pts, "notices": notices,
        "route": gps.google_route(tid) if len(pts) > 1 else None,
    })


# ---- phone camera -> PoseMonitor (frames kept in memory only) ----
import threading

_frame = {"jpg": None, "ts": 0.0}
_frame_cv = threading.Condition()
FRAME_MAX = 400_000        # bytes per JPEG
FRAME_STALE = 10           # s without frames -> close the stream


@app.post("/api/phone/frame")
def phone_frame():
    if not phone_ok():
        abort(403)
    data = request.get_data(cache=False)
    if not data.startswith(b"\xff\xd8") or len(data) > FRAME_MAX:
        abort(400)
    with _frame_cv:
        _frame["jpg"], _frame["ts"] = data, time.time()
        _frame_cv.notify_all()
    return ("", 204)


@app.get("/api/phone/mjpeg")
def phone_mjpeg():
    """MJPEG stream for OpenCV (PoseMonitor POSE_CAMERA=phone). Ends when the
    phone stops sending, so the monitor reports the camera as lost."""
    if not phone_ok():
        abort(403)

    def gen():
        last = 0.0
        while True:
            with _frame_cv:
                _frame_cv.wait_for(lambda: _frame["ts"] > last, timeout=FRAME_STALE)
                if _frame["ts"] <= last:
                    return
                jpg, last = _frame["jpg"], _frame["ts"]
            yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                   + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n")

    from flask import Response
    return Response(gen(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.post("/api/phone/trip")
def phone_trip():
    if not phone_ok():
        abort(403)
    action = (request.get_json(silent=True) or {}).get("action")
    with st.database() as db:
        last = db.execute("SELECT channel FROM timer_commands "
                          "ORDER BY created DESC LIMIT 1").fetchone()
    channel = os.getenv("SMARTLIFE_CHANNEL_ID") or (last["channel"] if last else 0)
    if action == "start":
        return jsonify({"trip": gps.trip_start("phone", channel)})
    if action == "stop":
        return jsonify({"summary": gps.trip_stop()})
    abort(400)


if __name__ == "__main__":
    # Local only: shows location and controls devices; never bind publicly
    # 127.0.0.1 on the host; Docker sets DASHBOARD_HOST=0.0.0.0 and publishes
    # the port to 127.0.0.1 only (see docker-compose.yml)
    app.run(host=os.getenv("DASHBOARD_HOST", "127.0.0.1"), port=5000,
            debug=False)
