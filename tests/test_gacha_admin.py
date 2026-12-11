"""Offline gacha admin page test (temp DB, temp pictures).
Run: py tests\\test_gacha_admin.py
"""
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st

tmp = Path(tempfile.mkdtemp())
st.DB, st.DATA, st.BASE = tmp / "test.db", tmp, tmp
st.init_db()
import funhub as f
import assistant
from PIL import Image

# tickets: add, take away, never below 0
assert "+12" in f.admin_tickets("12")[0] and f.gacha_state()["tickets"] == 12
f.admin_tickets("-100")
assert f.gacha_state()["tickets"] == 0
f.admin_tickets("20")

# rates: percent in, checked, reset
assert "5★ 100.0%" in f.admin_rates("100,0,100")[0]
assert "不超過" in f.admin_rates("80,30,50")[0]
g = {"p5": 0, "p4": 0, "guar": False}
assert f.roll(g, random.Random(1))[0] == 5 and g["guar"] is False     # 100% 5★, 100% UP
f.admin_rates("reset")
assert "base5" not in f.admin()

# own card: picture -> same frame as the built-in cards
f.CUSTOM_DIR.mkdir(parents=True, exist_ok=True)
Image.new("RGB", (400, 600), (200, 30, 60)).save(f.CUSTOM_DIR / "0123456789abcdef.png")
text, files, _ = f.admin_card_add("5|測試角色|0123456789abcdef.png")
assert "測試角色" in text and Path(files[0]).is_file()
art = Image.open(files[0])
assert art.size == (f.CARD_W, f.CARD_H)
assert art.getpixel((f.CARD_W // 2, 180))[:3] != art.getpixel((f.CARD_W // 2, 30))[:3]   # picture in the middle
assert "測試角色" in f.pool()[5]
assert "要先上傳" in f.admin_card_add("5|沒圖|ffffffffffffffff.png")[0]
assert "內建卡" in f.admin_card_add("4|一杯水|0123456789abcdef.png")[0]

# UP fixed to the own card; forced results come out in order and keep pity sane
assert "測試角色" in f.admin_featured("測試角色")[0] and f.featured() == "測試角色"
assert "不是" in f.admin_featured("一杯水")[0]
assert "依序" in f.admin_force("一杯水|測試角色|除錯大師")[0]
assert "沒有" in f.admin_force("不存在的卡")[0]
text, _, _ = f.gacha("hsr:10", rng=random.Random(3))
bag = f.gacha_state()["bag"]
assert bag.get("測試角色") == 1 and bag.get("除錯大師", 0) >= 1 and f.admin()["force"] == []
assert f.gacha_state()["tickets"] == 10

# delete: only own cards; removes it from UP and the queue
assert "只能刪" in f.admin_card_del("一杯水")[0]
f.admin_force("測試角色")
assert "已從卡池移除" in f.admin_card_del("測試角色")[0]
assert "測試角色" not in f.pool()[5] and f.admin()["force"] == [] and "featured" not in f.admin()

# whitelist: Dashboard intents accepted, junk refused
ok = lambda a, v: assistant.validate({"intent": "fun", "action": a, "value": v})
assert ok("admin_rates", "5,20,100") and ok("admin_tickets", "-5") and ok("admin_force", "a|b")
assert ok("admin_card_add", "5|名字|0123456789abcdef.png")
assert not ok("admin_card_add", "6|名字|x.png") and not ok("admin_rates", "1;2;3")
print("test_gacha_admin PASS")
