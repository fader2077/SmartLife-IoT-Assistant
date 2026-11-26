"""Offline Discord log test: wrapped send records text and attachments.
Run: py tests\\test_discord_log.py
"""
import asyncio
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "test.db", tmp
st.init_db()
import discord
import discord_log


class Msg:
    def __init__(self, content):
        self.content, self.id = content, 123
        self.channel = type("C", (), {"id": 42})()


async def fake_send(self, content=None, **kw):
    return Msg(content)

discord.abc.Messageable.send = fake_send
discord_log.install()
discord_log.install()                                   # idempotent


class Chan(discord.abc.Messageable):
    async def _get_channel(self):
        return self


f = discord.File(__file__, filename="tarot.png")
asyncio.run(Chan().send("🔮 今日塔羅", files=[f]))
asyncio.run(Chan().send("💹 BTC"))
rows = discord_log.recent()
assert [r["text"] for r in rows] == ["💹 BTC", "🔮 今日塔羅"], rows
assert rows[1]["files"] == "tarot.png" and rows[0]["files"] == ""
print("test_discord_log: PASS")
