"""Every slash command must pass Discord's limits, or the bot's sync fails at startup.

Builds the real command tree from bot.py (without logging in) and checks:
at most 100 commands, names <= 32, descriptions and choice names 1-100 characters.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
src = (ROOT / "bot.py").read_text("utf-8")
src = src[:src.rindex("if not TOKEN:")]          # everything except bot.run()
ns = {"__name__": "bot_check", "__file__": str(ROOT / "bot.py")}
exec(compile(src, "bot.py", "exec"), ns)
tree = ns["bot"].tree
cmds = tree.get_commands()
bad = []


def check(path, d):
    if not 1 <= len(d.get("description", "x")) <= 100:
        bad.append(f"{path} description {len(d['description'])}")
    if len(d.get("name", "")) > 32:
        bad.append(f"{path} name too long")
    for c in d.get("choices", []):
        if not 1 <= len(str(c["name"])) <= 100:
            bad.append(f"{path} choice {c['name']!r}")
    for o in d.get("options", []):
        check(f"{path}.{o['name']}", o)


for c in cmds:
    check(c.name, c.to_dict(tree))
assert len(cmds) <= 100, len(cmds)
assert not bad, bad
print(f"test_commands: PASS ({len(cmds)} commands)")
