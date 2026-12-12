"""SmartTimer: study/break timer, reminders, water, alarm, todos.

Data flow (all processes share smartlife.db on this PC):

  Discord /study  -> submit()            -> timer_commands
  TimerBridge IDF TimerCommand-I  <- next_command()
      IoTtalk Join: TimerCommand-I -> TimerControl-O
  SmartTimer  ODF TimerControl-O  -> receive_command() -> timer_jobs + timer_events
  SmartTimer  IDF TimerEvent-I    <- next_event()  (also fires due jobs)
      IoTtalk Join: TimerEvent-I -> TimerNotify-O
  TimerBridge ODF TimerNotify-O   -> receive_event() -> received = 1
  Bot notify_loop                 -> pending_events() -> Discord + bulb_state.json

An event only reaches Discord after it has travelled through IoTtalk
(received = 1 is set only by the TimerBridge ODF callback).

Split hosts (bot + TimerBridge in the cloud, MusicPlayer / PoseMonitor /
VoiceAssistant on the PC): each side has its own smartlife.db and IoTtalk is
the only link. A command or event that is not in the local DB is accepted
only if it carries a valid HMAC (SMARTLIFE_LINK_KEY, same value on both hosts)
and is fresh; it is then inserted locally so duplicates are still dropped.
Without the key only the single-host path works (same as before).

This module must not import discord at top level: the DA processes import it.
"""

import os
import re
import hmac
import json
import hashlib
import time
import uuid
import math
import sqlite3
import asyncio

from pathlib import Path
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager


BASE = Path(__file__).resolve().parent
DATA = Path(os.getenv("SMARTLIFE_DATA", BASE))   # state files (Docker volume)
DB = DATA / "smartlife.db"
TZ = timezone(timedelta(hours=8))  # Asia/Taipei, no DST

COMMAND_TTL = 120   # seconds a command may wait for IoTtalk before being dropped
EVENT_TTL = 300     # seconds an event may wait for IoTtalk before being dropped
try:    # DA processes are started without the bot's environment
    from dotenv import load_dotenv
    load_dotenv(BASE / ".env")
except ImportError:
    pass
LINK_KEY = os.getenv("SMARTLIFE_LINK_KEY", "").encode()
LIGHTS = {
    "blue": ([0, 0, 255], 1.0),
    "green": ([0, 255, 0], 1.0),
    "white": ([255, 255, 255], 1.0),
    "off": (None, 0.0),
}


@contextmanager
def database():
    # 15 s: about 20 processes share this file; 5 s ran out while one was busy
    conn = sqlite3.connect(DB, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def wal():
    """WAL journal (stored in the file, so once is enough): readers no longer
    block a writer. In the default rollback journal one process reading the
    84 MB file held every other process's write back ("database is locked",
    2026-12-11). Fails harmlessly while another process holds a lock; the
    next init_db tries again."""
    try:
        conn = sqlite3.connect(DB, timeout=15)
        try:
            return conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return None


def init_db():
    wal()
    with database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS timer_commands (
            id TEXT PRIMARY KEY,
            body TEXT NOT NULL,
            channel TEXT NOT NULL,
            label TEXT,
            created REAL,
            processed INTEGER DEFAULT 0,
            acknowledged INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS timer_events (
            id TEXT PRIMARY KEY,
            request_id TEXT,
            body TEXT,
            created REAL,
            received INTEGER DEFAULT 0,
            notified INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS timer_jobs (
            id TEXT PRIMARY KEY,
            request_id TEXT,
            mode TEXT,
            due REAL,
            repeat_seconds INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS ui_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            intent TEXT NOT NULL,
            created REAL,
            done INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner TEXT,
            title TEXT,
            done INTEGER DEFAULT 0,
            created_at REAL,
            completed_at REAL
        );

        -- PoseMonitor photos (only on an explicit snapshot command)
        CREATE TABLE IF NOT EXISTS pose_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created REAL,
            source TEXT,
            status TEXT,
            metrics TEXT,
            raw BLOB,
            pose BLOB
        );
        """)
        # Migration: events from more than one device (timer, music)
        cols = [r[1] for r in db.execute("PRAGMA table_info(timer_events)")]
        if "source" not in cols:
            db.execute("ALTER TABLE timer_events "
                       "ADD COLUMN source TEXT DEFAULT 'timer'")
        if "last_sent" not in cols:   # round-robin resend in next_event
            db.execute("ALTER TABLE timer_events ADD COLUMN last_sent REAL")
        ccols = [r[1] for r in db.execute("PRAGMA table_info(timer_commands)")]
        if "last_sent" not in ccols:  # round-robin resend in next_command
            db.execute("ALTER TABLE timer_commands ADD COLUMN last_sent REAL")
        # Migration: PAUSED state (remaining seconds; due parked far away)
        jcols = [r[1] for r in db.execute("PRAGMA table_info(timer_jobs)")]
        if "paused_left" not in jcols:
            db.execute("ALTER TABLE timer_jobs ADD COLUMN paused_left REAL")


init_db()


# =================================
# Discord -> TimerBridge -> IoTtalk
# =================================

def _mac(body):
    msg = json.dumps({k: v for k, v in body.items() if k != "sig"},
                     sort_keys=True, ensure_ascii=False)
    return hmac.new(LINK_KEY, msg.encode(), hashlib.sha256).hexdigest()


def sign(body):
    """Add an HMAC so the other host can trust it (no-op without a key)."""
    if LINK_KEY:
        body["sig"] = _mac(body)
    return body


def verified(body, ts_key, ttl):
    """Remote message: valid signature and timestamp within ttl."""
    try:
        return bool(LINK_KEY) and hmac.compare_digest(
            str(body.get("sig", "")), _mac(body)) and \
            abs(time.time() - float(body[ts_key])) <= ttl
    except (KeyError, TypeError, ValueError):
        return False


def ensure_command(db, rid, channel, target):
    """Local stand-in for a command that was created on the other host, so
    pending_events() can join it and the watchdog does not see it as stuck."""
    db.execute("""INSERT OR IGNORE INTO timer_commands
                  (id, body, channel, label, created, processed, acknowledged)
                  VALUES (?, ?, ?, '', ?, 1, 1)""",
               (rid, json.dumps({"id": rid, "target": target,
                                 "action": "remote"}),
                str(channel or os.getenv("SMARTLIFE_CHANNEL_ID") or ""),
                time.time()))


def submit(action, channel, seconds=0, due=0, label="", target="timer",
           **extra):
    """Queue a command for TimerBridge IDF. target selects the device
    (timer = SmartTimer, music = MusicPlayer); both ODFs see every command
    and ignore the ones not addressed to them."""
    rid = uuid.uuid4().hex

    body = json.dumps(sign({
        "id": rid,
        "target": target,
        "action": action,
        "seconds": seconds,
        "due": due,
        "channel": str(channel),
        "ts": time.time(),
        **extra
    }), ensure_ascii=False)

    with database() as db:
        db.execute("""
            INSERT INTO timer_commands
            (id, body, channel, label, created)
            VALUES (?, ?, ?, ?, ?)
        """, (rid, body, str(channel), label, time.time()))

    return rid


def next_command():
    """Command for the TimerBridge IDF. Round-robin over unacknowledged ones
    (never-sent first, then least recently sent), like next_event: a device
    that is offline must not hold every other device's commands back until
    COMMAND_TTL (seen 2026-11-26: three DAs down made a fourth look dead)."""
    now = time.time()
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""
            SELECT id, body FROM timer_commands
            WHERE acknowledged = 0 AND processed = 0
            AND created > ?
            ORDER BY last_sent IS NOT NULL, last_sent, rowid LIMIT 1
        """, (now - COMMAND_TTL,)).fetchone()
        if row:
            db.execute("UPDATE timer_commands SET last_sent = ? WHERE id = ?",
                       (now, row["id"]))

    return row["body"] if row else None


def decode(data):
    try:
        raw = data[0] if isinstance(data, (list, tuple)) else data
        value = json.loads(raw)
        return value if isinstance(value, dict) else None
    except (ValueError, TypeError, IndexError):
        return None


# =================================
# SmartTimer: jobs and events
# =================================

event_hooks = []   # async fn(event, row) called by the bot for each event


class _Silent(Exception):
    pass


def emit(db, rid, text, light=None, ack=False, source="timer", files=None,
         **extra):
    """files: local image paths the bot attaches (same PC; never via IoTtalk).
    extra: additional JSON fields (e.g. transcript for the voice assistant)."""
    eid = uuid.uuid4().hex
    now = time.time()
    row = db.execute("SELECT channel FROM timer_commands WHERE id = ?",
                     (rid,)).fetchone()

    body = json.dumps(sign({
        "event_id": eid,
        "request_id": rid,
        "source": source,
        "text": text,
        "light": light,
        "ack": ack,
        "timestamp": now,
        "channel": row["channel"] if row else "",
        **({"files": files} if files else {}),
        **extra
    }), ensure_ascii=False)

    db.execute("""
        INSERT INTO timer_events (id, request_id, body, created, source)
        VALUES (?, ?, ?, ?, ?)
    """, (eid, rid, body, now, source))


def anchor(db, channel, source):
    """A finished command row that only carries the Discord channel for
    device-initiated events (never pushed to IoTtalk)."""
    rid = uuid.uuid4().hex
    db.execute("""INSERT INTO timer_commands
                  (id, body, channel, label, created, processed, acknowledged)
                  VALUES (?, ?, ?, '', ?, 1, 1)""",
               (rid, json.dumps({"id": rid, "target": source,
                                 "action": "notice"}), str(channel),
                time.time()))
    return rid


def notify_direct(db, channel, text, source, **extra):
    """Discord notice for data that already arrived through IoTtalk (e.g. a
    GPS fix delivered to an ODF): anchor + event marked received."""
    rid = anchor(db, channel, source)
    emit(db, rid, text, source=source, **extra)
    db.execute("UPDATE timer_events SET received = 1 WHERE request_id = ?",
               (rid,))


def claim_command(db, data, target):
    """Validate a command delivered by IoTtalk. Returns it (inside the
    caller's transaction) if it is new, fresh, untampered and addressed to
    target; otherwise None.
    A health "ping" (watchdog) is answered here with a silent ack event, so
    every device proves the full IoTtalk round trip without its own code."""
    cmd = _claim(db, data, target)
    if cmd and cmd.get("action") == "ping":
        emit(db, cmd["id"], "", ack=True, source=target, kind="pong")
        return None
    return cmd


def _claim(db, data, target):
    cmd = decode(data)
    if not cmd or cmd.get("target", "timer") != target:
        return None

    row = db.execute("""
        SELECT * FROM timer_commands WHERE id = ?
    """, (cmd.get("id"),)).fetchone()

    if not row:
        # Created on the other host: trust only a signed, fresh command
        if not isinstance(cmd.get("id"), str) or \
                not verified(cmd, "ts", COMMAND_TTL):
            return None
        ensure_command(db, cmd["id"], cmd.get("channel"), target)
        return cmd
    if row["processed"]:
        return None
    if time.time() - row["created"] > COMMAND_TTL:
        return None
    if json.loads(row["body"]) != cmd:
        return None

    db.execute("UPDATE timer_commands SET processed = 1 WHERE id = ?",
               (cmd["id"],))
    return cmd


# AutoEngine notice buttons: stop a flow run, snooze or disable a rule
BUTTON_CMD = re.compile(r"stop:[0-9a-f]{12}|snooze:\d{1,6}:\d{1,6}|disable:\d{1,6}")

PAUSED_DUE = 1e18          # due of a paused focus job: never fires


def set_job(db, jid, rid, mode, due, repeat=0):
    db.execute("""
        INSERT OR REPLACE INTO timer_jobs
        (id, request_id, mode, due, repeat_seconds)
        VALUES (?, ?, ?, ?, ?)
    """, (jid, rid, mode, due, repeat))


def receive_command(data):
    now = time.time()

    with database() as db:
        db.execute("BEGIN IMMEDIATE")

        # Rejects unknown, duplicate, stale, tampered or non-timer commands
        cmd = claim_command(db, data, "timer")
        if not cmd:
            return

        rid = cmd["id"]
        action = cmd["action"]
        seconds = int(cmd["seconds"])

        if action in ("study", "break"):
            old = db.execute("""
                SELECT mode FROM timer_jobs WHERE id = 'focus'
            """).fetchone()
            set_job(db, "focus", rid, action, now + seconds)
            name = "專注" if action == "study" else "休息"
            m, s = divmod(seconds, 60)
            text = f"{name}模式開始：{m} 分 {s} 秒"
            if old:
                text += "（已取代先前的計時器）"
            emit(db, rid, text,
                 "blue" if action == "study" else "green", True)

        elif action == "stop":
            gone = db.execute(
                "DELETE FROM timer_jobs WHERE id = 'focus'"
            ).rowcount
            emit(db, rid, "計時已停止" if gone else "目前沒有計時器",
                 "white" if gone else None, True,
                 kind="stopped" if gone else None)

        elif action == "pause":
            job = db.execute("SELECT * FROM timer_jobs WHERE id = 'focus'"
                             ).fetchone()
            if not job:
                emit(db, rid, "目前沒有計時器可以暫停", ack=True)
            elif job["paused_left"] is not None:
                emit(db, rid, "計時器已經是暫停狀態", ack=True)
            else:
                left = max(0, job["due"] - now)
                db.execute("UPDATE timer_jobs SET paused_left = ?, due = ? "
                           "WHERE id = 'focus'", (left, PAUSED_DUE))
                m, s = divmod(math.ceil(left), 60)
                emit(db, rid, f"⏸️ 計時已暫停，剩 {m:02d}:{s:02d}（/resume 繼續）",
                     ack=True, kind="paused")

        elif action == "resume":
            job = db.execute("SELECT * FROM timer_jobs WHERE id = 'focus'"
                             ).fetchone()
            if not job or job["paused_left"] is None:
                emit(db, rid, "目前沒有暫停中的計時器", ack=True)
            else:
                db.execute("UPDATE timer_jobs SET due = ?, paused_left = NULL "
                           "WHERE id = 'focus'", (now + job["paused_left"],))
                m, s = divmod(math.ceil(job["paused_left"]), 60)
                name = "專注" if job["mode"] == "study" else "休息"
                emit(db, rid, f"▶️ {name}計時繼續，剩 {m:02d}:{s:02d}",
                     ack=True, kind="resumed")

        elif action == "timer":
            job = db.execute("""
                SELECT * FROM timer_jobs WHERE id = 'focus'
            """).fetchone()

            if job and job["paused_left"] is not None:
                m, s = divmod(math.ceil(job["paused_left"]), 60)
                emit(db, rid, f"計時暫停中：剩餘 {m:02d}:{s:02d}（/resume 繼續）",
                     ack=True)
            elif job:
                remaining = max(0, math.ceil(job["due"] - now))
                m, s = divmod(remaining, 60)
                name = "專注" if job["mode"] == "study" else "休息"
                emit(db, rid, f"{name}中：剩餘 {m:02d}:{s:02d}",
                     ack=True)
            else:
                emit(db, rid, "目前沒有專注或休息計時器",
                     ack=True)

        elif action == "remind":
            set_job(db, rid, rid, "reminder", now + seconds)
            emit(db, rid, f"提醒已設定：{seconds // 60} 分鐘後",
                 ack=True)

        elif action == "water":
            if seconds == 0:
                db.execute("""
                    DELETE FROM timer_jobs WHERE id = 'water'
                """)
                emit(db, rid, "喝水提醒已停止", ack=True)
            else:
                set_job(db, "water", rid, "water",
                        now + seconds, seconds)
                emit(db, rid,
                     f"定時喝水提醒已啟動：每 {seconds // 60} 分鐘",
                     ack=True)

        elif action == "alarm":
            due = float(cmd["due"])
            set_job(db, rid, rid, "alarm", due)
            when = datetime.fromtimestamp(due, TZ)
            emit(db, rid,
                 f"鬧鐘已設定：{when:%m/%d %H:%M}（台灣時間）",
                 ack=True)

        elif action == "sleep":
            # Stop focus/break and water; keep alarms and reminders
            db.execute("""
                DELETE FROM timer_jobs WHERE id IN ('focus', 'water')
            """)
            emit(db, rid, "睡前模式：已關燈、停止計時與喝水提醒。晚安！",
                 "off", True, kind="sleep")

        else:
            emit(db, rid, "不支援的計時指令", ack=True)

    print("[Timer Command]", action, rid, flush=True)


def fire_due_jobs(db, now):
    jobs = db.execute("""
        SELECT * FROM timer_jobs WHERE due <= ?
    """, (now,)).fetchall()

    for job in jobs:
        rid = job["request_id"]
        mode = job["mode"]

        if mode == "study":
            emit(db, rid, "⏰ 專注時間結束，建議休息！", "green", kind="study_done")
        elif mode == "break":
            emit(db, rid, "⏰ 休息時間結束！", "white", kind="break_done")
        elif mode == "water":
            emit(db, rid, "💧 喝水時間到了！")
        elif mode == "alarm":
            emit(db, rid, "⏰ 鬧鐘時間到了！")
        else:
            emit(db, rid, "🔔 自訂提醒時間到了！")

        repeat = job["repeat_seconds"]

        if repeat:
            db.execute("""
                UPDATE timer_jobs SET due = ? WHERE id = ?
            """, (now + repeat, job["id"]))
        else:
            db.execute("""
                DELETE FROM timer_jobs WHERE id = ?
            """, (job["id"],))


def next_event(source="timer"):
    now = time.time()

    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if source == "timer":
            fire_due_jobs(db, now)

        # Round-robin over events not yet received (new ones first), so one
        # lost event cannot block the queue. On split hosts received never
        # becomes 1 here, so each event is resent until EVENT_TTL and the
        # other side drops the duplicates.
        # ponytail: ~1 push/s shared by all pending events; add an IoTtalk
        # ack ODF if a device ever produces many events per second.
        row = db.execute("""
            SELECT id, body FROM timer_events
            WHERE received = 0 AND created > ? AND source = ?
            ORDER BY last_sent IS NOT NULL, last_sent, rowid LIMIT 1
        """, (now - EVENT_TTL, source)).fetchone()
        if row:
            db.execute("UPDATE timer_events SET last_sent = ? WHERE id = ?",
                       (now, row["id"]))

    return row["body"] if row else None


# =================================
# IoTtalk -> TimerBridge -> Discord
# =================================

def receive_event(data):
    event = decode(data)

    if not event:
        return

    eid = event.get("event_id")

    with database() as db:
        db.execute("BEGIN IMMEDIATE")

        row = db.execute("""
            SELECT * FROM timer_events WHERE id = ?
        """, (eid,)).fetchone()

        if not row:
            # Created on the other host: trust only a signed, fresh event
            if not isinstance(eid, str) or \
                    not isinstance(event.get("request_id"), str) or \
                    not verified(event, "timestamp", EVENT_TTL):
                return
            src = str(event.get("source", "timer"))
            ensure_command(db, event["request_id"], event.get("channel"), src)
            db.execute("""
                INSERT INTO timer_events
                (id, request_id, body, created, source, received)
                VALUES (?, ?, ?, ?, ?, 1)
            """, (eid, event["request_id"], json.dumps(event,
                  ensure_ascii=False), time.time(), src))
        elif row["received"] or json.loads(row["body"]) != event:
            return
        else:
            db.execute("""
                UPDATE timer_events SET received = 1
                WHERE id = ?
            """, (eid,))

        if event.get("ack"):
            db.execute("""
                UPDATE timer_commands
                SET acknowledged = 1, processed = 1 WHERE id = ?
            """, (event["request_id"],))

    print("[Timer Event]", event["text"], flush=True)


def pending_events():
    with database() as db:
        return db.execute("""
            SELECT e.id, e.body, c.channel, c.label
            FROM timer_events e
            JOIN timer_commands c ON e.request_id = c.id
            WHERE e.received = 1 AND e.notified = 0
            ORDER BY e.rowid
            LIMIT 10
        """).fetchall()


def mark_notified(eid):
    with database() as db:
        db.execute("""
            UPDATE timer_events SET notified = 1 WHERE id = ?
        """, (eid,))


# =================================
# Todos (local SQLite, no IoTtalk device needed)
# =================================

def todo_add(owner, title):
    with database() as db:
        return db.execute("""
            INSERT INTO todos (owner, title, created_at)
            VALUES (?, ?, ?)
        """, (str(owner), title[:100], time.time())).lastrowid


def todo_list(owner):
    with database() as db:
        return db.execute("""
            SELECT id, title FROM todos
            WHERE owner = ? AND done = 0
            ORDER BY id LIMIT 15
        """, (str(owner),)).fetchall()


def todo_done(owner, task_id):
    with database() as db:
        return db.execute("""
            UPDATE todos SET done = 1, completed_at = ?
            WHERE id = ? AND owner = ? AND done = 0
        """, (time.time(), task_id, str(owner))).rowcount


def todo_delete(owner, task_id):
    with database() as db:
        return db.execute("""
            DELETE FROM todos WHERE id = ? AND owner = ?
        """, (task_id, str(owner))).rowcount


def parse_alarm(clock, now=None):
    """'HH:MM' -> next Asia/Taipei datetime; ValueError if malformed."""
    t = datetime.strptime(clock.strip(), "%H:%M")
    now = now or datetime.now(TZ)
    target = now.replace(hour=t.hour, minute=t.minute,
                         second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target


# =================================
# Discord Slash Commands
# =================================

def register_timer(bot, state, save_state):
    import discord
    from discord import app_commands
    from discord.ext import tasks

    # Optional restriction; unset = everyone in the guild may use it
    owner = os.getenv("SMARTLIFE_OWNER_ID")
    channel_id = os.getenv("SMARTLIFE_CHANNEL_ID")
    owner = int(owner) if owner else None
    channel_id = int(channel_id) if channel_id else None

    if owner is None or channel_id is None:
        print("[SmartTimer] 未設定 SMARTLIFE_OWNER_ID / "
              "SMARTLIFE_CHANNEL_ID，計時指令不限使用者與頻道")

    async def allowed(i):
        if (owner and i.user.id != owner) or (
            channel_id and i.channel_id != channel_id
        ):
            await i.response.send_message(
                "此功能僅限專題指定使用者與頻道。",
                ephemeral=True
            )
            return False
        return True

    async def send(i, action, seconds=0, due=0, label=""):
        if not await allowed(i):
            return

        await asyncio.to_thread(
            submit, action, i.channel_id, seconds, due, label
        )

        await i.response.send_message(
            "已送出命令至 IoTtalk，等待 SmartTimer 回應…",
            ephemeral=True
        )

    @bot.tree.command(name="study", description="開始專注模式（藍燈）")
    @app_commands.describe(demo_seconds="Demo 用秒數，>0 時取代 minutes")
    async def study(
        i: discord.Interaction,
        minutes: app_commands.Range[int, 1, 180] = 25,
        demo_seconds: app_commands.Range[int, 0, 60] = 0
    ):
        await send(i, "study", demo_seconds or minutes * 60)

    @bot.tree.command(name="break", description="開始休息模式（綠燈）")
    @app_commands.describe(demo_seconds="Demo 用秒數，>0 時取代 minutes")
    async def rest(
        i: discord.Interaction,
        minutes: app_commands.Range[int, 1, 60] = 5,
        demo_seconds: app_commands.Range[int, 0, 60] = 0
    ):
        await send(i, "break", demo_seconds or minutes * 60)

    @bot.tree.command(name="timer", description="查看剩餘時間")
    async def timer(i: discord.Interaction):
        await send(i, "timer")

    @bot.tree.command(name="pause", description="暫停專注或休息計時")
    async def pause(i: discord.Interaction):
        await send(i, "pause")

    @bot.tree.command(name="resume", description="繼續暫停中的計時")
    async def resume(i: discord.Interaction):
        await send(i, "resume")

    @bot.tree.command(name="stop", description="停止專注或休息")
    async def stop(i: discord.Interaction):
        await send(i, "stop")

    @bot.tree.command(name="remind", description="設定自訂提醒")
    async def remind(
        i: discord.Interaction,
        minutes: app_commands.Range[int, 1, 1440],
        message: str
    ):
        await send(i, "remind", minutes * 60, label=message[:160])

    @bot.tree.command(name="water", description="喝水提醒間隔（分鐘），0 為停止")
    async def water(
        i: discord.Interaction,
        minutes: app_commands.Range[int, 0, 240] = 60
    ):
        await send(i, "water", minutes * 60)

    @bot.tree.command(name="alarm", description="設定鬧鐘 HH:MM（台灣時間）")
    async def alarm(i: discord.Interaction, clock: str):
        try:
            target = parse_alarm(clock)
        except ValueError:
            await i.response.send_message(
                "請使用 HH:MM，例如 07:30。", ephemeral=True
            )
            return

        await send(i, "alarm", due=target.timestamp(),
                   label=f"鬧鐘 {clock.strip()}")

    @bot.tree.command(name="sleep", description="睡前模式：關燈、停止計時，顯示待辦")
    async def sleep_mode(i: discord.Interaction):
        if not await allowed(i):
            return

        await asyncio.to_thread(submit, "sleep", i.channel_id)
        rows = await asyncio.to_thread(todo_list, i.user.id)
        todo = "\n".join(f"#{r['id']} {r['title']}" for r in rows)

        await i.response.send_message(
            "已送出睡前模式命令至 IoTtalk。\n"
            + (f"明日待辦：\n{todo}" if todo else "目前沒有未完成待辦。")
            + "\n鬧鐘與提醒保留。",
            ephemeral=True
        )

    @bot.tree.command(name="todo_add", description="新增待辦")
    async def todo_add_cmd(i: discord.Interaction, title: str):
        if not await allowed(i):
            return
        tid = await asyncio.to_thread(todo_add, i.user.id, title)
        await i.response.send_message(f"已新增待辦 #{tid}")

    @bot.tree.command(name="todo_list", description="查詢待辦")
    async def todo_list_cmd(i: discord.Interaction):
        if not await allowed(i):
            return
        rows = await asyncio.to_thread(todo_list, i.user.id)
        text = "\n".join(
            f"#{r['id']} {r['title']}" for r in rows
        ) or "目前沒有未完成待辦。"
        await i.response.send_message(text, ephemeral=True)

    @bot.tree.command(name="todo_done", description="完成待辦")
    async def todo_done_cmd(i: discord.Interaction, task_id: int):
        if not await allowed(i):
            return
        n = await asyncio.to_thread(todo_done, i.user.id, task_id)
        await i.response.send_message(
            f"已完成待辦 #{task_id}" if n else "找不到該待辦"
        )

    @bot.tree.command(name="todo_delete", description="刪除待辦")
    async def todo_delete_cmd(i: discord.Interaction, task_id: int):
        if not await allowed(i):
            return
        n = await asyncio.to_thread(todo_delete, i.user.id, task_id)
        await i.response.send_message(
            f"已刪除待辦 #{task_id}" if n else "找不到該待辦"
        )

    # Buttons under a device notice (AutoEngine: stop the flow, snooze or
    # disable the rule). Only whitelisted command shapes become buttons; a
    # click is sent back through IoTtalk like any other command. custom_id
    # carries the command, so buttons keep working after a bot restart.
    def buttons(spec):
        if not isinstance(spec, list):
            return discord.utils.MISSING
        view = discord.ui.View(timeout=None)
        for label, cmd in spec[:5]:
            if isinstance(label, str) and isinstance(cmd, str) and BUTTON_CMD.fullmatch(cmd):
                view.add_item(discord.ui.Button(label=label[:40], custom_id="sl:auto:" + cmd,
                                                style=discord.ButtonStyle.secondary))
        return view if view.children else discord.utils.MISSING

    @bot.listen("on_interaction")
    async def button_click(i):
        cid = (i.data or {}).get("custom_id", "") if i.type == discord.InteractionType.component else ""
        if not cid.startswith("sl:auto:") or not BUTTON_CMD.fullmatch(cid[8:]):
            return
        if not await allowed(i):
            return
        action, _, value = cid[8:].partition(":")
        await asyncio.to_thread(submit, action, i.channel_id, target="auto", value=value)
        await i.response.send_message("已送出命令至 IoTtalk，等待 AutoEngine 回應…", ephemeral=True)
        try:                                        # one click per notice
            view = discord.ui.View.from_message(i.message)
            for b in view.children:
                b.disabled = True
            await i.message.edit(view=view)
        except discord.HTTPException:
            pass

    @tasks.loop(seconds=1)
    async def notify_loop():
        for row in await asyncio.to_thread(pending_events):
            try:
                event = json.loads(row["body"])
                for hook in event_hooks:
                    try:
                        await hook(event, row)
                    except Exception as e:
                        print("[Event Hook Error]", repr(e))
                light = event.get("light")

                # Stale events must not change the bulb again
                rgb = isinstance(light, list) and len(light) == 3
                if (rgb or isinstance(light, str) and light in LIGHTS) and (
                    time.time() - event["timestamp"] < COMMAND_TTL
                ):
                    # named scene light, or [r, g, b] from FunHub (lucky colour)
                    color, level = (([max(0, min(255, int(c))) for c in light], 1.0)
                                    if rgb else LIGHTS[light])
                    if color:
                        state["color"] = color
                    state["brightness"] = level
                    save_state()
                # AutoEngine fades: brightness alone (0-1), or with a colour
                b = event.get("brightness")
                if isinstance(b, (int, float)) and not isinstance(b, bool) and (
                    time.time() - event["timestamp"] < COMMAND_TTL
                ):
                    state["brightness"] = max(0.0, min(1.0, float(b)))
                    save_state()

                if not event.get("text") and not event.get("files") \
                        or event.get("quiet") or not row["channel"]:
                    raise _Silent()   # e.g. TTS done ack, Dashboard chat: nothing to post

                cid = int(row["channel"])
                channel = bot.get_channel(cid) or \
                    await bot.fetch_channel(cid)

                text = event["text"]
                if row["label"] and not event.get("ack"):
                    text += "\n" + row["label"]

                # Only files inside the project folder are attached
                files = [discord.File(p) for p in event.get("files", [])
                         if Path(p).resolve().is_relative_to(BASE)
                         and Path(p).is_file()]
                await channel.send(
                    text,
                    files=files,
                    view=buttons(event.get("buttons")),
                    allowed_mentions=discord.AllowedMentions.none()
                )

            except _Silent:
                pass
            except Exception as e:
                print("[Timer Notify Error]", repr(e))

            # Mark even on failure: no retry storm every second
            await asyncio.to_thread(mark_notified, row["id"])

    @bot.listen("on_ready")
    async def start_timer_notifications():
        # on_ready fires again after reconnect; start the loop only once
        if not notify_loop.is_running():
            notify_loop.start()
