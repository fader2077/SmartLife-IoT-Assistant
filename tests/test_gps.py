"""Offline GPS test: parsing, filters, Haversine, trips, geofence, delete.
Coordinates here are synthetic demo values (source='demo'), not a real place.
Run: py tests\\test_gps.py
"""
import sys
import json
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

st.DB = Path(tempfile.mkdtemp()) / "test.db"
st.init_db()
import gps
gps.WEB = Path(tempfile.mkdtemp())
gps.init_db()

# Haversine: 0.001 deg latitude ~ 111 m
assert abs(gps.haversine((10, 100), (10.001, 100)) - 111.2) < 1

# parsing: string, list, nested, invalid, 0,0
assert gps.parse("10.5,100.25") == (10.5, 100.25)
assert gps.parse([[10.5, 100.25]]) == (10.5, 100.25)
assert gps.parse([10.5, 100.25]) == (10.5, 100.25)
for bad in ("0,0", "abc", "95,10", ["nan", 1], None, []):
    assert gps.parse(bad) is None, bad

t = 1000.0
R = lambda lat, lng, dt=10: gps.receive_location(f"{lat},{lng}", t + dt, "demo")

assert gps.trip_start(1, 42) == 1
assert gps.trip_start(1, 42) is None, "only one active trip"
assert R(10, 100, 0).startswith("ok")
assert R(10.0000, 100.00002, 5).startswith("ok")        # ~2 m jitter
assert R(10.001, 100, 20).startswith("ok")               # ~111 m
assert "jump" in R(11, 100, 30)                           # 111 km in 10 s
s = gps.trip_status()
assert "111 m" in s and "3 個定位點" in s, s
assert "111 m" in gps.trip_stop()
assert gps.trip_status() is None
assert gps.write_map(1).exists()
url = gps.google_route(1)
assert url.startswith("https://www.google.com/maps/dir/?api=1") and \
    "origin=10.000000,100.000000" in url and "waypoints=" in url, url

# geofence: centre = last fix, exit beyond 1.2 x radius, enter inside radius
assert gps.set_fence(42, 100)
R(10.0025, 100, 100)                                     # ~167 m -> EXIT
R(10.0012, 100, 200)                                     # ~22 m from centre (10.001) -> ENTER
rows = st.pending_events()
texts = [json.loads(r["body"])["text"] for r in rows]
assert any("離開" in x for x in texts) and any("進入" in x for x in texts), texts
assert all(r["channel"] == "42" for r in rows)
assert st.next_command() is None, "notices must not enter the command queue"

# own phone page queue: accuracy filter, order, TTL
assert gps.parse("10,100,30") == (10.0, 100.0)
assert gps.parse("10,100,500") is None, "too coarse"
assert gps.queue_phone_fix(10.1, 100.1, 12) and not gps.queue_phone_fix(10, 100, 900)
assert gps.queue_phone_fix(10.2, 100.2, 12)
assert gps.next_phone_fix().startswith("10.1000000,100.1000000")
assert gps.next_phone_fix().startswith("10.2000000")
assert gps.next_phone_fix() is None, "each fix pushed once"

gps.delete_all()
assert gps.last_fix() is None and gps.trip_history() == []
print("PASS test_gps")
