"""SmartLifeLink: the public IoTtalk device other groups join (docs/INTERFACE.md).

IDF (ours, simple types so any group can use them without parsing JSON):
  FocusMode-I_314833008  int     0 idle, 1 study, 2 break
  Comfort-I_314833008    int     room comfort 0-100 (Join 37 on M2 data)
  LifeEvent-I_314833008  string  STUDY / BREAK / IDLE / AWAY / BACK / POSTURE
ODF (theirs -> us):
  PeerMessage-O_314833008  string  -> Discord + Dashboard
  PeerValue-O_314833008    float   -> Dashboard + automation context key "peer"

Values come from automation.context(), the same snapshot AutoEngine sends.
Numbers are resent every HEARTBEAT s so a group that joins later gets one;
events only on change. Incoming text is untrusted: trimmed, mentions
defused, one Discord notice per text per REPEAT_GAP s (a partner IDF may
push the same string every second).

The DA owns the state (in memory, one lock: IDFs run in the main loop, ODFs
in the MQTT thread) and writes STATE for other processes, which only read it.
"""
import math
import os
import threading
import time
from contextlib import contextmanager

import smart_timer as st
from remote import _read, _write, _channel

STATE = st.DATA / "peer_state.json"
HEARTBEAT = 10
REPEAT_GAP = 60
LOOPBACK = 30                # s: our own LifeEvent coming back (self-test Join 41)
MAX_TEXT = 120
MODES = {"study": 1, "break": 2}

_ctx = {"t": 0, "c": {}}
_sent = {}                   # df -> (value, time)
_lock = threading.Lock()
_mem = {}


@contextmanager
def _state(write=True):
    with _lock:
        if _mem.get("path") != STATE:            # first use (or a test changed STATE)
            _mem.clear()
            _mem.update(path=STATE, s=_read(STATE))
        yield _mem["s"]
        if write:
            _write(STATE, _mem["s"])


def context(now):
    if now - _ctx["t"] >= 1:                  # three IDFs per second share one snapshot
        import automation
        _ctx["c"], _ctx["t"] = automation.context(now), now
    return _ctx["c"]


def _out(df, value, now):
    old = _sent.get(df)
    if value is None or (old and old[0] == value and now - old[1] < HEARTBEAT):
        return None
    _sent[df] = (value, now)
    with _state() as s:
        s.setdefault("out", {})[df] = {"value": value, "t": now}
    return value


def focus_mode(now=None):
    now = time.time() if now is None else now
    return _out("FocusMode", MODES.get(context(now).get("mode"), 0), now)


def comfort(now=None):
    now = time.time() if now is None else now
    v = context(now).get("comfort")
    return _out("Comfort", None if v is None else int(round(v)), now)


def life_event(now=None):
    """Event name when the timer mode or the pose state changes."""
    now = time.time() if now is None else now
    c = context(now)
    with _state() as s:
        prev = s.get("last")
        mode = {"study": "STUDY", "break": "BREAK"}.get(c.get("mode"), "IDLE")
        pose = c.get("pose") or (prev or {}).get("pose")      # no pose heartbeat: keep the last one
        s["last"] = {"mode": mode, "pose": pose}
        ev = None
        if prev and mode != prev["mode"]:
            ev = mode
        elif prev and pose != prev["pose"]:
            if pose == "AWAY":
                ev = "AWAY"
            elif pose == "POSTURE_WARNING":
                ev = "POSTURE"
            elif prev["pose"] == "AWAY":
                ev = "BACK"
        if ev:
            s.setdefault("out", {})["LifeEvent"] = {"value": ev, "t": now}
    return ev


def _value(data):
    return data[0] if isinstance(data, (list, tuple)) and data else data


def receive_message(data, now=None):
    now = time.time() if now is None else now
    text = " ".join(str(_value(data) or "").split())[:MAX_TEXT]
    if not text:
        return
    text = text.replace("@", "＠")            # no @everyone / role pings from outside
    with _state() as s:
        mine = s.get("out", {}).get("LifeEvent", {})
        loop = mine.get("value") == text and now - mine.get("t", 0) < LOOPBACK
        old = s.get("message", {})
        notified = old.get("notified", 0) if old.get("text") == text else 0
        send = not loop and now - notified > REPEAT_GAP
        s["message"] = {"text": text, "t": now, "loopback": loop,
                        "notified": now if send else notified}
    if send:
        with st.database() as db:
            ch = os.getenv("SMARTLIFE_CHANNEL_ID") or _channel(db)
            if ch:
                st.notify_direct(db, ch, f"🤝 別組經 IoTtalk 傳來：{text}", "peer", kind="peer_message")
    print("[Peer message]", text, "(loopback)" if loop else "", flush=True)


def receive_value(data, now=None):
    now = time.time() if now is None else now
    try:
        v = float(_value(data))
    except (TypeError, ValueError):
        return
    if not math.isfinite(v):
        return
    with _state() as s:
        s["value"] = {"value": round(v, 3), "t": now}
    print("[Peer value]", v, flush=True)


def peer_value(now=None, max_age=600):
    """For automation.context() (any process): the latest number from another group."""
    now = time.time() if now is None else now
    v = _read(STATE).get("value", {})
    return v.get("value") if now - v.get("t", 0) < max_age else None


def view():
    return _read(STATE)
