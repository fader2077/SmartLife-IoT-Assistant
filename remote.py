"""Virtual remote on IoTtalk's official Remote_control device model.

  Dashboard "遙控器" card -> POST /api/remote -> remote_state.json
  RemoteControl DA (DM Remote_control, device remotecontrol314833008):
      IDF Knob1 (Bulb brightness 0-1), Knob2 (system volume 0-1),
      Switch1 (light on/off) - sent only when the Dashboard changes them
  IoTtalk Join 39: the three IDFs in one Join, join function REMOTE_FN packs
      them into "Remote_314833008: {...}" -> WeatherReceiver ODF
      message-o-314833008-v2 -> receive() below
  receive(): brightness / on-off as a silent Bot light event (the Bot is the
      only bulb_state writer, DiscordBridge -> IoTtalk -> Bulb); volume set
      with the Windows mixer (desktop.volume).

Also the CO2 jump of Join 38 (M2 CO2 joined in "variant" mode, so IoTtalk
hands the IDF function the change since the previous sample) is described
here as AIRJUMP_FN; the result goes through info.receive_derived.
"""
import json
import os
import time

import smart_timer as st

STATE = st.DATA / "remote_state.json"
APPLIED = st.DATA / "remote_applied.json"
FIELDS = ("knob1", "knob2", "switch1")

# IoTtalk join function of Join 39 (argument order Knob1, Knob2, Switch1).
REMOTE_FN = '''def run(*args):
    # SmartLife remote: Knob1 = Bulb brightness, Knob2 = volume, Switch1 = light
    import json
    if len(args) < 3:
        return None
    out = {}
    try:
        if args[0] is not None:
            out["b"] = round(max(0.0, min(1.0, float(args[0]))), 2)
        if args[1] is not None:
            out["v"] = int(round(max(0.0, min(1.0, float(args[1]))) * 100))
        if args[2] is not None:
            out["on"] = 1 if float(args[2]) >= 0.5 else 0
    except (TypeError, ValueError):
        return None
    if not out:
        return None
    return "Remote_314833008: " + json.dumps(out, sort_keys=True)
'''

# IoTtalk IDF function of Join 38 (CO2_314833008 in variant mode).
AIRJUMP_FN = '''def run(*args):
    # SmartLife: CO2 change since the previous M2 sample (Join set to variant)
    if not args or args[0] is None:
        return None
    try:
        d = float(args[0])
    except (TypeError, ValueError):
        return None
    if abs(d) < 15:
        return None
    return "AirJump_314833008: {:.1f}".format(d)
'''


def _read(path):
    try:
        return json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), "utf-8")
    for i in range(10):                      # Windows: replace fails while being read
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05 * (i + 1))


def set_controls(body):
    """Dashboard input: brightness / volume 0-100, light 0/1 (any subset).
    Returns the new state or None when nothing valid was given."""
    s = _read(STATE)
    changed = False
    for key, field, scale in (("brightness", "knob1", 100), ("volume", "knob2", 100),
                              ("light", "switch1", 1)):
        if key in body:
            try:
                v = max(0, min(scale, int(body[key]))) / scale
            except (TypeError, ValueError):
                return None
            s[field] = int(v) if field == "switch1" else round(v, 2)
            changed = True
    if not changed:
        return None
    s["seq"] = s.get("seq", 0) + 1
    s["t"] = time.time()
    _write(STATE, s)
    return s


_sent = {}   # IDF -> seq last pushed (in the DA process)


def idf(field):
    """IDF value: after any Dashboard change, every IDF sends its current
    value once (so the join function always has all three inputs)."""
    s = _read(STATE)
    seq = s.get("seq")
    if seq is None or _sent.get(field) == seq or s.get(field) is None:
        return None
    _sent[field] = seq
    return s[field]


def receive(value):
    """WeatherReceiver got the Join 39 result. Applies only what changed."""
    try:
        cmd = json.loads(value)
    except ValueError:
        return
    if not isinstance(cmd, dict):
        return
    last = _read(APPLIED)
    out = []
    b, on = cmd.get("b"), cmd.get("on")
    level = None
    if on == 0:
        level = 0.0
    elif isinstance(b, (int, float)) and (on in (None, 1)):
        level = max(0.0, min(1.0, float(b)))
    if level is not None and level != last.get("level"):
        with st.database() as db:
            ch = os.getenv("SMARTLIFE_CHANNEL_ID") or _channel(db)
            if ch:
                st.notify_direct(db, ch, "", "remote", brightness=level, kind="remote")
        last["level"] = level
        out.append(f"bulb {level}")
    v = cmd.get("v")
    if isinstance(v, int) and v != last.get("volume"):
        try:
            import desktop
            desktop.volume(v)
            last["volume"] = v
            out.append(f"volume {v}")
        except Exception as e:                # no audio device: keep the DA alive
            out.append(f"volume failed {e!r}")
    last["t"] = time.time()
    last["cmd"] = cmd
    _write(APPLIED, last)
    print("[Remote]", cmd, "->", out or "no change", flush=True)


def _channel(db):
    r = db.execute("SELECT channel FROM timer_commands WHERE channel != '' "
                   "ORDER BY created DESC LIMIT 1").fetchone()
    return r["channel"] if r else ""


def view():
    return {"state": _read(STATE), "applied": _read(APPLIED)}
