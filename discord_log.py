"""Record every message the bot really posts to a Discord channel.

Wraps discord.abc.Messageable.send once (channel posts: IoTtalk event
replies, alerts, Dashboard echoes). Ephemeral slash-command answers are only
visible to the caller and are not logged. Stored locally in SQLite table
discord_log (text, attachment file names, Discord message id), shown on the
Dashboard so the Discord side of every IoTtalk flow is visible and recordable
without opening the Discord app (no server list, DMs or other channels).
"""
import time
from pathlib import Path

import smart_timer as st

KEEP = 500


def init(db):
    db.execute("CREATE TABLE IF NOT EXISTS discord_log (id INTEGER PRIMARY KEY, "
               "ts REAL, channel TEXT, message_id TEXT, text TEXT, files TEXT)")


def record(channel_id, message_id, text, files=()):
    with st.database() as db:
        init(db)
        db.execute("INSERT INTO discord_log (ts, channel, message_id, text, files) "
                   "VALUES (?, ?, ?, ?, ?)",
                   (time.time(), str(channel_id), str(message_id), text or "",
                    "|".join(Path(f).name for f in files)))
        db.execute("DELETE FROM discord_log WHERE id <= (SELECT MAX(id) FROM discord_log) - ?",
                   (KEEP,))


def recent(limit=30):
    with st.database() as db:
        init(db)
        return [dict(r) for r in db.execute(
            "SELECT ts, text, files FROM discord_log ORDER BY id DESC LIMIT ?", (limit,))]


def install():
    import discord
    if getattr(discord.abc.Messageable.send, "_smartlife", False):
        return
    original = discord.abc.Messageable.send

    async def send(self, content=None, **kw):
        msg = await original(self, content, **kw)
        try:
            files = [f.filename for f in kw.get("files") or []] + \
                    ([kw["file"].filename] if kw.get("file") else [])
            record(getattr(msg.channel, "id", ""), msg.id, msg.content, files)
        except Exception as e:                     # logging never breaks a post
            print("[Discord Log]", repr(e), flush=True)
        return msg
    send._smartlife = True
    discord.abc.Messageable.send = send
