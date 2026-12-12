"""Offline test of the AI agent's schedule parsing and job queue (no LLM, no network).
Run: py tests\\test_agent.py
"""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA = tmp / "test.db", tmp
st.init_db()
import agent
import assistant

now = time.mktime((2026, 12, 11, 7, 0, 0, 0, 0, -1))          # 07:00 local
r = agent.schedule("每3小時告訴我比特幣價格", "123", now=now)
assert "排程 #1" in r and "每 3 小時" in r and "告訴我比特幣價格" in r, r
r = agent.schedule("每天早上8點告訴我天氣", "123", now=now)
assert "每天 08:00" in r and "12/11 08:00" in r, r
assert "每天 20:30" in agent.schedule("每天晚上8點半跟我說電腦狀況", now=now)
assert "每 0.5 小時" not in agent.schedule("每半小時告訴我戶外溫度", now=now)   # 30 min shown in minutes
assert "最短" in agent.schedule("每5分鐘告訴我股價", now=now)
assert agent.schedule("明天臺北會下雨嗎？", now=now) is None                   # a normal question
assert agent.schedule("列出排程").count("#") == 4

# due: queued as InfoHub "ask" commands with the job id, next time moved on
assert agent.due(now + 3 * 3600 + 1) == 3          # 3 h job, 08:00 daily, 30 min job (20:30 not yet)
with st.database() as db:
    cmds = [json.loads(b) for (b,) in db.execute("SELECT body FROM timer_commands")]
assert {c["value"] for c in cmds} == {"告訴我比特幣價格", "告訴我天氣", "告訴我戶外溫度"}
assert all(c["target"] == "info" and c["action"] == "ask" and c["job"] for c in cmds)
assert agent.due(now + 3 * 3600 + 2) == 0          # not twice
j = {x["id"]: x for x in agent.jobs()}
assert j[2]["next_at"] == time.mktime((2026, 12, 12, 8, 0, 0, 0, 0, -1))

assert "已取消 1" in agent.schedule("取消排程 1") and len(agent.jobs()) == 3
assert "已取消 3" in agent.schedule("取消全部排程") and agent.schedule("我的排程") == "⏰ 目前沒有排程"

# Dashboard / Discord question: whitelisted text, control characters refused
assert assistant.validate({"intent": "info", "action": "ask", "value": "明天會下雨嗎"})
assert not assistant.validate({"intent": "info", "action": "ask", "value": "a\x00b"})
# chat history sent inside the IoTtalk command: last 6 turns, short, malformed dropped
h = agent.clean_history([["user", "x" * 900], ["system", "hack"], ["assistant", 3], "bad"] + [["assistant", "ok"]] * 8)
assert len(h) == 6 and all(r == "assistant" for r, _ in h)
h = agent.clean_history([["user", "x" * 900]])
assert h == [("user", "x" * 400)] and agent.clean_history(None) == []
assert set(agent.INFO_TOOLS) <= {n for n, _, _ in agent.TOOLS}
# chats: a blank chat is reused by "新對話"; a chat with messages is not
a1 = agent.chat_new(); assert agent.chat_new() == a1
with st.database() as db:
    agent._chat_tables(db)
    db.execute("INSERT INTO agent_msgs (chat, role, text, cmd, meta, ts) VALUES (?, 'user', 'hi', '', '{}', 0)", (a1,))
assert agent.chat_new() != a1 and len(agent.chats()) == 2
assert agent.chat_edit(a1, delete=True) == 1 and len(agent.chats()) == 1
print("test_agent PASS")
