"""Offline FunHub test (temp DB and output folder; no network except none).
Run: py tests\\test_funhub.py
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

assert len(f.deck()) == 78 and len({c[0] for c in f.deck()}) == 78

# daily tarot: one card per day, image drawn, optional Bulb colour
t1, files, light = f.tarot("daily:bulb")
t2, _, _ = f.tarot("daily")
assert "今日塔羅" in t1 and "同一張" in t2 and Path(files[0]).is_file()
assert t1.split("**")[1] == t2.split("**")[1]
assert isinstance(light, list) and len(light) == 3
t3, files3, light3 = f.tarot("three")
assert "過去" in t3 and "未來" in t3 and light3 is None and Path(files3[0]).is_file()

# horoscope: official link only, deterministic fun card
assert "/horoscope_set" in f.horoscope("")[0]
assert "已設定為 獅子座" in f.horoscope_set("獅子座")[0]
h = f.horoscope("")[0]
assert "daily_4.php?iAstro=4" in h and "幸運色" in h and "娛樂" in h
assert f.horoscope("")[0] == h                       # same all day
assert "星座請輸入" in f.horoscope_set("貓")[0]
text, _, rgb = f.lucky("bulb")
assert "幸運色" in text and len(rgb) == 3 and f.lucky("nobulb")[2] is None

# meme
assert Path(f.meme("論文又被退|沒關係 再投一次")[1][0]).is_file()
assert Path(f.meme("cpu")[1][0]).is_file()
assert f.meme("|")[1] is None

# gacha: tickets from study rewards, pity like the usual 90 / 10 rule
assert "不夠" in f.gacha("1")[0]
assert "1 張" in f.reward("study")[0]
text, files, _ = f.gacha("1")
assert ("抽卡結果" in text or "出金" in text) and Path(files[0]).is_file()
g = {"p5": 0, "p4": 0}
unlucky = random.Random(0)
unlucky.random = lambda: 0.999999                    # never wins by chance
stars = [f.roll(g, unlucky)[0] for _ in range(90)]
assert stars[89] == 5 and 5 not in stars[:89], stars
assert all(stars[k] == 4 for k in range(9, 89, 10)), stars
assert "收藏" in f.bag()[0]

# Wuthering Waves rules: hard pity at 80; 50:50 lost -> next 5★ is the rate-up
w = {"p5": 0, "p4": 0}
stars = [f.roll(w, unlucky, "wuwa")[0] for _ in range(80)]
assert stars[79] == 5 and 5 not in stars[:79], stars
assert w["guar"] is True                                   # unlucky rng lost the 50:50
assert f.roll({"p5": 79, "p4": 0, "guar": True}, unlucky, "wuwa") == (5, f.featured())
assert f.featured_chance("hsr", 90, 0, True) > 0.999999 and f.featured_chance("wuwa", 80, 0, True) > 0.999999
assert 0.5 < f.featured_chance("hsr", 90) < 0.65               # 5★ certain, UP about half
assert f.worst_case("hsr") == 180 and f.worst_case("wuwa", 30, True) == 50
f.reward("study"); text = f.gacha("wuwa:1")[0]
assert "鳴潮式" in text and "UP" in text
g = f.gacha_state()
assert set(g["banners"]) == {"hsr", "wuwa"} and "p5" not in g      # each rule keeps its own pity
assert assistant.validate({"intent": "fun", "action": "gacha", "value": "wuwa:10"})
assert assistant.validate({"intent": "fun", "action": "gacha", "value": "x:10"}) is None
# card art: one picture per card, cached; the ten-pull sheet is built from them
art = f.card_art("論文之神", 5)
assert art.is_file() and f.card_art("論文之神", 5) == art
from PIL import Image
assert Image.open(art).size == (f.CARD_W, f.CARD_H)
assert Image.open(f.save(f.gacha_image([(5, "論文之神"), (3, "沒有這張")]), "t")).size[0] > 2 * 180

# dashboard / LLM whitelist
v = assistant.validate
assert v({"intent": "fun", "action": "tarot", "value": "daily:bulb"})
assert v({"intent": "fun", "action": "meme", "value": "a|b"})
assert v({"intent": "fun", "action": "reward", "value": ""}) is None   # no free tickets
assert v({"intent": "fun", "action": "gacha", "value": "100"}) is None
# daily quiz: one question per day, one answer per day, score kept
fake = lambda: {"q": "What does CPU stand for?", "category": "Computers",
                "choices": ["A1", "Central Processing Unit", "C3", "D4"], "answer": "B"}
q1 = f.quiz(fetch=fake)[0]
assert "CPU" in q1 and "B. Central Processing Unit" in q1
assert f.quiz(fetch=lambda: 1 / 0)[0].startswith(q1.split("\n")[0])   # cached all day
assert "A、B、C 或 D" in f.answer("E")[0]
assert "答對" in f.answer("b")[0] and "已經答過" in f.answer("A")[0]
assert "1/1" in f.answer.__globals__["summary"].kv_get("quiz_score").replace('"right": 1, "total": 1', "1/1")
assert v({"intent": "fun", "action": "answer", "value": "C"})
assert v({"intent": "fun", "action": "answer", "value": "E"}) is None
print("test_funhub: PASS")
