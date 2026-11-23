"""Phone GPS trips through IoTtalk.

  Phone opens https://class.iottalk.tw/da/GPS/ (platform Cyber Device, user
  grants location permission) -> IDF Geolocation [lat, lng]
  -> IoTtalk Join (ODF function formats "lat,lng") -> TripLogger ODF
  Location-O_314833008 -> receive_location(): filter, trip points, distance
  (Haversine), geofence ENTER/EXIT -> Discord notice via notify_loop.

Trip control (/trip_*) and queries are local SQLite reads/writes in the bot.
Coordinates are only shown in ephemeral replies; nothing is posted publicly.
Points without user permission are never guessed: no fix -> no data.
"""

import json
import math
import time
from datetime import datetime

import smart_timer as st

MAX_SPEED = 50.0      # m/s; faster jumps are GPS glitches
MIN_STEP = 5.0        # m; smaller moves are jitter, not distance
EXIT_FACTOR = 1.2     # hysteresis: leave at 1.2 x radius
WEB = st.BASE / "web"


def init_db():
    with st.database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS trips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner TEXT, channel TEXT,
            start REAL, end REAL,
            distance_m REAL DEFAULT 0,
            status TEXT DEFAULT 'ACTIVE'
        );
        CREATE TABLE IF NOT EXISTS gps_points (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_id INTEGER, lat REAL, lng REAL, ts REAL,
            source TEXT DEFAULT 'iottalk'
        );
        CREATE TABLE IF NOT EXISTS gps_state (
            key TEXT PRIMARY KEY, value TEXT
        );
        CREATE TABLE IF NOT EXISTS phone_fixes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            body TEXT, created REAL, sent INTEGER DEFAULT 0
        );
        """)


MAX_ACCURACY = 150.0   # m; coarser phone fixes are dropped
PHONE_FIX_TTL = 60     # s; fixes older than this are not pushed to IoTtalk


def queue_phone_fix(lat, lng, accuracy):
    """Phone page -> local queue; the PhoneGPS DA pushes it to IoTtalk."""
    body = f"{float(lat):.7f},{float(lng):.7f},{float(accuracy):.1f}"
    if not parse(body):
        return False
    with st.database() as db:
        db.execute("INSERT INTO phone_fixes (body, created) VALUES (?, ?)",
                   (body, time.time()))
    return True


def next_phone_fix():
    """PhoneGPS IDF: oldest fresh unsent fix (marked sent when handed out)."""
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT id, body FROM phone_fixes WHERE sent = 0 "
                         "AND created > ? ORDER BY id LIMIT 1",
                         (time.time() - PHONE_FIX_TTL,)).fetchone()
        if not row:
            return None
        db.execute("UPDATE phone_fixes SET sent = 1 WHERE id = ?", (row["id"],))
        db.execute("DELETE FROM phone_fixes WHERE created < ?",
                   (time.time() - 3600,))
        return row["body"]


init_db()


def haversine(a, b):
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2 +
         math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2)
    return 2 * 6371000 * math.asin(math.sqrt(h))


def parse(data):
    """'lat,lng' string or [lat, lng] (any nesting from DAI) -> tuple/None."""
    try:
        if isinstance(data, (list, tuple)) and len(data) == 1:
            data = data[0]
        if isinstance(data, str):
            data = data.split(",")
        lat, lng = float(data[0]), float(data[1])
        # optional 3rd field: accuracy in metres (own phone page)
        if len(data) > 2 and not float(data[2]) <= MAX_ACCURACY:
            return None
    except (TypeError, ValueError, IndexError):
        return None
    if not (math.isfinite(lat) and math.isfinite(lng)):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    if lat == 0 and lng == 0:          # platform page sends 0,0 before a fix
        return None
    return lat, lng


def _get(db, key):
    row = db.execute("SELECT value FROM gps_state WHERE key = ?",
                     (key,)).fetchone()
    return json.loads(row["value"]) if row else None


def _set(db, key, value):
    if value is None:
        db.execute("DELETE FROM gps_state WHERE key = ?", (key,))
    else:
        db.execute("INSERT OR REPLACE INTO gps_state VALUES (?, ?)",
                   (key, json.dumps(value)))


def receive_location(data, now=None, source="iottalk"):
    """TripLogger ODF callback. Returns a short log string."""
    fix = parse(data)
    if not fix:
        return "ignored"
    now = now or time.time()

    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        last = _get(db, "last")
        step = 0.0
        if last:
            step = haversine((last["lat"], last["lng"]), fix)
            dt = now - last["ts"]
            if dt > 0 and step / dt > MAX_SPEED:
                return f"jump filtered ({step:.0f} m in {dt:.0f} s)"
        _set(db, "last", {"lat": fix[0], "lng": fix[1], "ts": now,
                          "source": source})

        trip = db.execute(
            "SELECT * FROM trips WHERE status = 'ACTIVE'").fetchone()
        if trip:
            db.execute("""INSERT INTO gps_points (trip_id, lat, lng, ts, source)
                          VALUES (?, ?, ?, ?, ?)""",
                       (trip["id"], *fix, now, source))
            if step >= MIN_STEP:
                db.execute("UPDATE trips SET distance_m = distance_m + ? "
                           "WHERE id = ?", (step, trip["id"]))

        fence = _get(db, "fence")
        if fence:
            d = haversine((fence["lat"], fence["lng"]), fix)
            inside = fence["inside"]
            if inside and d > fence["radius"] * EXIT_FACTOR:
                text = f"🏃 離開地理圍欄（距中心約 {d:.0f} m）"
            elif not inside and d < fence["radius"]:
                text = "🏠 進入地理圍欄（回到設定地點附近）"
            else:
                text = None
            if text:
                fence["inside"] = not inside
                _set(db, "fence", fence)
                st.notify_direct(db, fence["channel"], text, "gps",
                                 kind="fence_exit" if inside else "fence_enter")
    return f"ok {fix[0]:.5f},{fix[1]:.5f}"


# =================================
# Queries used by the bot (local SQLite)
# =================================

def last_fix():
    with st.database() as db:
        return _get(db, "last")


def trip_start(owner, channel):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM trips WHERE status='ACTIVE'").fetchone():
            return None
        return db.execute("INSERT INTO trips (owner, channel, start) "
                          "VALUES (?, ?, ?)",
                          (str(owner), str(channel), time.time())).lastrowid


def trip_stop():
    with st.database() as db:
        trip = db.execute(
            "SELECT * FROM trips WHERE status = 'ACTIVE'").fetchone()
        if not trip:
            return None
        db.execute("UPDATE trips SET status = 'DONE', end = ? WHERE id = ?",
                   (time.time(), trip["id"]))
        return trip_summary(db, trip["id"])


def trip_summary(db, trip_id):
    t = db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    n = db.execute("SELECT COUNT(*) FROM gps_points WHERE trip_id = ?",
                   (trip_id,)).fetchone()[0]
    end = t["end"] or time.time()
    start = datetime.fromtimestamp(t["start"], st.TZ)
    return (f"行程 #{t['id']}（{start:%m/%d %H:%M}，"
            f"{'進行中' if t['status'] == 'ACTIVE' else '已結束'}）："
            f"{t['distance_m']:.0f} m、{int(end - t['start']) // 60} 分鐘、"
            f"{n} 個定位點")


def trip_status():
    with st.database() as db:
        trip = db.execute(
            "SELECT id FROM trips WHERE status = 'ACTIVE'").fetchone()
        return trip_summary(db, trip["id"]) if trip else None


def trip_history(limit=5):
    with st.database() as db:
        ids = [r["id"] for r in db.execute(
            "SELECT id FROM trips ORDER BY id DESC LIMIT ?", (limit,))]
        return [trip_summary(db, i) for i in ids]


def write_map(trip_id=None):
    """Leaflet + OpenStreetMap HTML of one trip (latest by default)."""
    with st.database() as db:
        if trip_id is None:
            row = db.execute("SELECT MAX(id) FROM trips").fetchone()
            trip_id = row[0]
        pts = [[r["lat"], r["lng"]] for r in db.execute(
            "SELECT lat, lng FROM gps_points WHERE trip_id = ? ORDER BY ts",
            (trip_id,))]
    if not pts:
        return None
    WEB.mkdir(exist_ok=True)
    path = WEB / "trip_map.html"
    path.write_text(f"""<!doctype html><meta charset="utf-8">
<title>SmartLife Trip #{trip_id}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#m{{height:100%;margin:0}}</style><div id="m"></div>
<script>
const pts = {json.dumps(pts)};
const m = L.map('m');
L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',
  {{maxZoom: 19, attribution: '&copy; OpenStreetMap contributors'}}).addTo(m);
const line = L.polyline(pts, {{color: 'blue'}}).addTo(m);
L.marker(pts[0]).addTo(m).bindPopup('起點');
L.marker(pts[pts.length - 1]).addTo(m).bindPopup('終點');
m.fitBounds(line.getBounds().pad(0.2));
</script>""", encoding="utf-8")
    return path


def google_route(trip_id=None, max_waypoints=8):
    """Google Maps URL (no API key) drawing the latest trip as a walking
    route: start, up to 8 evenly sampled waypoints, end."""
    with st.database() as db:
        if trip_id is None:
            trip_id = db.execute("SELECT MAX(id) FROM trips").fetchone()[0]
        pts = [(r["lat"], r["lng"]) for r in db.execute(
            "SELECT lat, lng FROM gps_points WHERE trip_id = ? ORDER BY ts",
            (trip_id,))]
    if len(pts) < 2:
        return None
    fmt = lambda p: f"{p[0]:.6f},{p[1]:.6f}"
    mid = pts[1:-1]
    step = max(1, math.ceil(len(mid) / max_waypoints))
    way = "|".join(fmt(p) for p in mid[::step][:max_waypoints])
    url = (f"https://www.google.com/maps/dir/?api=1&travelmode=walking"
           f"&origin={fmt(pts[0])}&destination={fmt(pts[-1])}")
    return url + (f"&waypoints={way}" if way else "")


def set_fence(channel, radius):
    with st.database() as db:
        last = _get(db, "last")
        if not last:
            return False
        _set(db, "fence", {"lat": last["lat"], "lng": last["lng"],
                           "radius": radius, "inside": True,
                           "channel": str(channel)})
        return True


def clear_fence():
    with st.database() as db:
        _set(db, "fence", None)


def delete_all():
    with st.database() as db:
        db.execute("DELETE FROM gps_points")
        db.execute("DELETE FROM trips")
        _set(db, "last", None)
        _set(db, "fence", None)
    (WEB / "trip_map.html").unlink(missing_ok=True)


# =================================
# Discord Slash Commands
# =================================

def register_gps(bot):
    import asyncio
    import discord
    from discord import app_commands

    async def reply(i, text):
        # Location data: always ephemeral (only the requester sees it)
        await i.response.send_message(text, ephemeral=True)

    @bot.tree.command(name="location", description="查詢手機最新定位（僅自己可見）")
    async def location(i: discord.Interaction):
        f = await asyncio.to_thread(last_fix)
        if not f:
            await reply(i, "尚未收到手機定位。請用手機開啟 "
                           "https://class.iottalk.tw/da/GPS/ 並允許定位權限。")
            return
        age = int(time.time() - f["ts"])
        await reply(i, f"📍 {f['lat']:.5f}, {f['lng']:.5f}（{age} 秒前，"
                       f"來源 {f['source']}）\n"
                       f"Google Maps：https://www.google.com/maps/search/"
                       f"?api=1&query={f['lat']:.6f},{f['lng']:.6f}")

    @bot.tree.command(name="trip_start", description="開始記錄行程")
    async def start(i: discord.Interaction):
        tid = await asyncio.to_thread(trip_start, i.user.id, i.channel_id)
        await reply(i, f"🚩 行程 #{tid} 開始記錄。" if tid
                    else "已有進行中的行程，請先 /trip_stop。")

    @bot.tree.command(name="trip_stop", description="結束行程並顯示距離")
    async def stop(i: discord.Interaction):
        s = await asyncio.to_thread(trip_stop)
        await reply(i, f"🏁 {s}" if s else "目前沒有進行中的行程。")

    @bot.tree.command(name="trip_status", description="目前行程狀態")
    async def status(i: discord.Interaction):
        s = await asyncio.to_thread(trip_status)
        await reply(i, s or "目前沒有進行中的行程。")

    @bot.tree.command(name="trip_history", description="最近行程與地圖檔")
    async def history(i: discord.Interaction):
        rows = await asyncio.to_thread(trip_history)
        path = await asyncio.to_thread(write_map)
        route = await asyncio.to_thread(google_route)
        await reply(i, ("\n".join(rows) or "尚無行程紀錄。") +
                    (f"\n🗺️ 最新行程地圖（本機檔案）：{path}" if path else "") +
                    (f"\n🧭 Google Maps 路線：{route}" if route else ""))

    @bot.tree.command(name="geofence_set",
                      description="以目前手機位置為中心設定地理圍欄（公尺）")
    async def fence(i: discord.Interaction,
                    radius: app_commands.Range[int, 30, 5000] = 100):
        ok = await asyncio.to_thread(set_fence, i.channel_id, radius)
        await reply(i, f"🏠 地理圍欄已設定：目前位置半徑 {radius} m。" if ok
                    else "尚未收到手機定位，無法設定圍欄。")

    @bot.tree.command(name="geofence_clear", description="取消地理圍欄")
    async def fence_clear(i: discord.Interaction):
        await asyncio.to_thread(clear_fence)
        await reply(i, "地理圍欄已取消。")

    @bot.tree.command(name="trip_delete", description="刪除所有行程與定位紀錄")
    async def delete(i: discord.Interaction):
        await asyncio.to_thread(delete_all)
        await reply(i, "🗑️ 已刪除所有行程、定位點、最後位置與圍欄設定。")
