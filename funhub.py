"""FunHub: entertainment and study gamification as an IoTtalk device.

  Discord /tarot /horoscope /lucky_color /meme /gacha /cat
      -> smart_timer.submit(target="fun") -> TimerBridge IDF TimerCommand-I
      -> IoTtalk Join -> FunHub ODF FunRequest-O -> receive_command()
  FunHub IDF FunResult-I -> IoTtalk Join -> TimerBridge ODF TimerNotify-O
      -> Bot -> Discord (text + locally drawn PNG) / Bulb colour

Images are drawn here with Pillow and attached by the bot from the project
folder; only JSON goes through IoTtalk. Everything is for fun: tarot,
horoscope and luck never predict real events. Horoscope text belongs to
click108 (reprinting needs their written permission), so only the official
link is given. Study rewards: each finished study timer -> 1 gacha ticket
(SmartTimer event -> IoTtalk -> Bot -> IoTtalk -> FunHub).
"""

import hashlib
import json
import os
import random
import secrets
import time
from datetime import datetime
from pathlib import Path

import smart_timer as st
import summary

ACTIONS = {"tarot", "horoscope", "horoscope_set", "lucky", "meme", "gacha",
           "bag", "reward", "cat", "quiz", "answer",
           "admin_rates", "admin_force", "admin_featured", "admin_tickets", "admin_card_add", "admin_card_del"}
DISCLAIMER = "（娛樂用途，不代表真實預測）"


def out_dir():
    p = Path(st.BASE) / "fun_out"            # bot attaches only project files
    p.mkdir(exist_ok=True)
    for old in sorted(p.glob("*.png"))[:-50]:
        old.unlink(missing_ok=True)
    return p


def font(size, bold=True):
    from PIL import ImageFont
    for f in (("msjhbd.ttc" if bold else "msjh.ttc"), "msjh.ttc"):
        path = Path(os.getenv("WINDIR", r"C:\Windows")) / "Fonts" / f
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size=size)      # CI (no CJK font): boxes only


def kv_json(k, default):
    try:
        return json.loads(summary.kv_get(k) or "null") or default
    except ValueError:
        return default


# ---------- tarot ----------

MAJOR = [  # name, upright, reversed, colour
    ("愚者", "新的開始、冒險、自由", "魯莽、猶豫不前", (255, 220, 80)),
    ("魔術師", "行動力、資源齊備、創造", "分心、能力沒有發揮", (200, 60, 60)),
    ("女祭司", "直覺、沉靜、內在知識", "忽略直覺、資訊不明", (70, 90, 200)),
    ("皇后", "豐盛、滋養、創意", "過度依賴、停滯", (90, 180, 90)),
    ("皇帝", "結構、紀律、領導", "固執、控制過度", (180, 40, 40)),
    ("教皇", "傳統、學習、指導", "打破常規、質疑權威", (200, 160, 60)),
    ("戀人", "選擇、關係、價值一致", "猶豫、價值衝突", (255, 120, 160)),
    ("戰車", "意志、前進、勝利", "失去方向、衝過頭", (60, 60, 160)),
    ("力量", "勇氣、耐心、溫柔的堅持", "自我懷疑、急躁", (240, 170, 40)),
    ("隱士", "獨處、反思、專心研究", "孤立、逃避", (120, 120, 140)),
    ("命運之輪", "轉機、循環、好運", "時機未到、反覆", (160, 90, 200)),
    ("正義", "公平、因果、理性判斷", "偏頗、逃避責任", (80, 140, 200)),
    ("吊人", "換個角度、暫停、等待", "拖延、白白犧牲", (60, 150, 170)),
    ("死神", "結束與轉化、斷捨離", "抗拒改變", (90, 90, 90)),
    ("節制", "平衡、調和、適度", "失衡、過量", (120, 200, 220)),
    ("惡魔", "誘惑、執著、拖延成癮", "掙脫束縛", (120, 20, 40)),
    ("高塔", "突變、打破舊框架", "延遲的改變", (230, 90, 30)),
    ("星星", "希望、療癒、靈感", "失去信心", (100, 180, 255)),
    ("月亮", "不確定、想像、潛意識", "迷霧散去", (150, 150, 220)),
    ("太陽", "成功、喜悅、活力", "短暫低潮、過度樂觀", (255, 200, 40)),
    ("審判", "覺醒、復盤、重生", "自我批判、錯過時機", (220, 220, 255)),
    ("世界", "完成、圓滿、階段達成", "差一步、未竟之事", (60, 180, 120)),
]
SUITS = [("權杖", "行動與熱情", (230, 110, 40)), ("聖杯", "情感與人際", (60, 120, 220)),
         ("寶劍", "思考與溝通", (150, 160, 180)), ("錢幣", "金錢與實務", (200, 170, 50))]
RANKS = [("王牌", "新的開始"), ("二", "抉擇與規劃"), ("三", "初步成果與合作"),
         ("四", "穩定與休息"), ("五", "衝突與挑戰"), ("六", "和諧與前進"),
         ("七", "堅持與考驗"), ("八", "快速變化與專注"), ("九", "接近完成"),
         ("十", "圓滿與負擔"), ("侍者", "學習與消息"), ("騎士", "行動與追求"),
         ("皇后", "成熟的關懷"), ("國王", "掌控與領導")]
ROMAN = ["0", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI",
         "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI"]


def deck():
    """78 cards: (name, upright, reversed, colour, numeral)."""
    cards = [(n, u, r, c, ROMAN[i]) for i, (n, u, r, c) in enumerate(MAJOR)]
    for suit, theme, colour in SUITS:
        for rank, meaning in RANKS:
            cards.append((f"{suit}{rank}", f"{theme}：{meaning}",
                          f"{theme}：{meaning}受阻或過度，需要調整", colour, suit))
    return cards


def draw(n, rng=None):
    rng = rng or secrets.SystemRandom()
    return [(c, rng.random() < 0.3) for c in rng.sample(deck(), n)]


def card_image(card, rev, label=""):
    from PIL import Image, ImageDraw
    name, _, _, colour, numeral = card
    img = Image.new("RGB", (300, 500), (250, 246, 236))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((10, 10, 290, 490), 18, outline=colour, width=8)
    d.rounded_rectangle((34, 90, 266, 380), 12, fill=colour)
    cx, cy = 150, 235                               # simple sun / star emblem
    d.ellipse((cx - 60, cy - 60, cx + 60, cy + 60), outline=(255, 255, 255), width=6)
    for k in range(12):
        import math
        a = k * math.pi / 6
        d.line((cx + 70 * math.cos(a), cy + 70 * math.sin(a),
                cx + 95 * math.cos(a), cy + 95 * math.sin(a)), fill=(255, 255, 255), width=5)
    d.text((150, 50), numeral, font=font(34), fill=(60, 50, 40), anchor="mm")
    d.text((150, 425), name, font=font(40), fill=(60, 50, 40), anchor="mm")
    if rev:
        img = img.rotate(180)
    out = Image.new("RGB", (300, 560), (250, 246, 236))
    out.paste(img, (0, 0))
    ImageDraw.Draw(out).text((150, 530), label + ("逆位" if rev else "正位"),
                             font=font(26, False), fill=(90, 80, 70), anchor="mm")
    return out


def save(img, tag):
    p = out_dir() / f"{time.strftime('%Y%m%d-%H%M%S')}_{tag}_{secrets.token_hex(3)}.png"
    img.save(p)
    return str(p)


def tarot(value):
    from PIL import Image
    mode = "three" if str(value).startswith("three") else "daily"
    bulb = str(value).endswith(":bulb")
    if mode == "daily":
        day = datetime.now().strftime("%Y-%m-%d")
        saved = kv_json("tarot_daily", {})
        if saved.get("day") == day:
            card, rev = next(c for c in deck() if c[0] == saved["card"]), saved["rev"]
            again = "（今天已經抽過，同一張）"
        else:
            (card, rev), = draw(1)
            summary.kv_set("tarot_daily", json.dumps(
                {"day": day, "card": card[0], "rev": rev}, ensure_ascii=False))
            again = ""
        text = (f"🔮 今日塔羅：**{card[0]}**（{'逆位' if rev else '正位'}）{again}\n"
                f"{card[2] if rev else card[1]}。{DISCLAIMER}")
        files = [save(card_image(card, rev), "tarot")]
        return text, files, list(card[3]) if bulb else None
    cards = draw(3)
    labels = ["過去", "現在", "未來"]
    img = Image.new("RGB", (920, 560), (250, 246, 236))
    for k, (c, rev) in enumerate(cards):
        img.paste(card_image(c, rev, labels[k] + "・"), (10 + k * 305, 0))
    text = "🔮 三張牌：" + "；".join(
        f"{labels[k]} **{c[0]}**（{'逆' if rev else '正'}）{c[2] if rev else c[1]}"
        for k, (c, rev) in enumerate(cards)) + "。" + DISCLAIMER
    return text, [save(img, "tarot3")], None


# ---------- horoscope (official link) + lucky colour ----------

SIGNS = ["牡羊", "金牛", "雙子", "巨蟹", "獅子", "處女",
         "天秤", "天蠍", "射手", "摩羯", "水瓶", "雙魚"]
COLOURS = [("紅色", (255, 40, 40)), ("橘色", (255, 140, 0)), ("黃色", (255, 210, 0)),
           ("綠色", (0, 200, 80)), ("青色", (0, 200, 200)), ("藍色", (40, 90, 255)),
           ("紫色", (150, 60, 230)), ("粉紅色", (255, 110, 180)), ("白色", (255, 255, 255)),
           ("暖黃色", (255, 190, 90))]
TIPS = ["先做最難的那一題", "整理桌面再開始", "番茄鐘兩輪就休息", "今天適合寫程式除錯",
        "記得喝水", "把待辦拆成小步驟", "早點睡比熬夜有效", "跟同學討論會有靈感"]


def sign_of(value):
    v = str(value or "").replace("座", "").strip()
    return v if v in SIGNS else None


def link(sign):
    n = SIGNS.index(sign)
    return f"https://astro.click108.com.tw/daily_{n}.php?iAstro={n}"


def luck(seed):
    """Deterministic per (day, seed): same answer all day."""
    h = int(hashlib.sha256(f"{datetime.now():%Y-%m-%d}|{seed}".encode()).hexdigest(), 16)
    colour = COLOURS[h % len(COLOURS)]
    return colour, h // 7 % 9 + 1, TIPS[h // 97 % len(TIPS)], 60 + h // 13 % 41


def horoscope(value):
    sign = sign_of(value) or sign_of(summary.kv_get("astro_sign"))
    if not sign:
        return "♈ 先用 /horoscope_set 設定星座（例如 獅子）。", None, None
    (cname, _), num, tip, score = luck(sign)
    return (f"✨ {sign}座 今日運勢（科技紫微網官方）：{link(sign)}\n"
            f"SmartLife 小卡：幸運色 {cname}、幸運數字 {num}、讀書運 {score} 分、"
            f"建議：{tip}。{DISCLAIMER}"), None, None


def horoscope_set(value):
    sign = sign_of(value)
    if not sign:
        return "星座請輸入：" + "、".join(SIGNS) + "。", None, None
    summary.kv_set("astro_sign", sign)
    return f"♈ 已設定為 {sign}座。", None, None


def lucky(value):
    seed = sign_of(summary.kv_get("astro_sign")) or "smartlife"
    (cname, rgb), num, tip, _ = luck(seed)
    bulb = str(value) != "nobulb"
    return (f"🎨 今日幸運色：{cname}，幸運數字 {num}。" +
            ("Bulb 已切換成幸運色。" if bulb else "") + DISCLAIMER), None, \
        (list(rgb) if bulb else None)


# ---------- meme ----------

PRESETS = {"cpu": ("我的電腦", "正在渡劫"), "study": ("說好讀 25 分鐘", "結果滑了 2 小時"),
           "bug": ("改了一行", "多了十個 Bug"), "paper": ("論文又被退", "沒關係 再投一次")}


def meme_image(top, bottom, seed=None):
    from PIL import Image, ImageDraw
    rng = random.Random(seed)
    tpl = sorted((Path(st.BASE) / "meme_templates").glob("*.[pj][np]g")) \
        if (Path(st.BASE) / "meme_templates").is_dir() else []
    if tpl:                                          # user's own licensed images
        img = Image.open(rng.choice(tpl)).convert("RGB")
        img.thumbnail((800, 800))
    else:                                            # drawn background
        a, b = rng.choice(COLOURS)[1], rng.choice(COLOURS)[1]
        img = Image.new("RGB", (700, 700))
        d = ImageDraw.Draw(img)
        for y in range(700):
            t = y / 699
            d.line((0, y, 700, y), fill=tuple(int(a[k] * (1 - t) + b[k] * t) for k in range(3)))
        d.ellipse((250, 250, 450, 450), fill=(255, 230, 120), outline=(40, 40, 40), width=6)
        d.arc((290, 330, 410, 420), 20, 160, fill=(40, 40, 40), width=8)
        d.ellipse((300, 300, 325, 325), fill=(40, 40, 40))
        d.ellipse((375, 300, 400, 325), fill=(40, 40, 40))
    d = ImageDraw.Draw(img)
    w, h = img.size
    for text, y, anchor in ((top, 20, "ma"), (bottom, h - 20, "md")):
        size = max(24, min(72, int(w * 1.6 / max(1, len(text)))))
        d.text((w // 2, y), text, font=font(size), fill="white", anchor=anchor,
               stroke_width=max(2, size // 12), stroke_fill="black")
    return img


def meme(value):
    v = str(value or "")
    if v.split(":")[0] in PRESETS:
        top, bottom = PRESETS[v.split(":")[0]]
        if v.startswith("cpu:"):
            bottom += f"（CPU {v.split(':', 1)[1]}）"
    else:
        top, _, bottom = v.partition("|")
    top, bottom = top.strip()[:40], bottom.strip()[:40]
    if not (top or bottom):
        return "梗圖：/meme top:上排文字 bottom:下排文字，或 preset。", None, None
    return "😂 梗圖完成：", [save(meme_image(top, bottom), "meme")], None


# ---------- study gacha (Star Rail / Wuthering Waves style rules, original cards) ----------

POOL = {5: ["論文之神", "零 Bug 傳說", "期末全勝", "凌晨三點的靈感"],
        4: ["除錯大師", "咖啡鍊金術士", "番茄鐘騎士", "準時下班的人",
            "GitHub 綠格收藏家", "IoTtalk 接線員"],
        3: ["一杯水", "便利貼", "橡皮擦", "充電線", "耳機", "書籤", "螢光筆", "草稿紙"]}
# Character event banner rules. Star Rail: published 0.6% / 90 hard pity / 50:50,
# soft pity from 74 is the community-measured curve. Wuthering Waves: published
# 0.8% / 80 hard pity / 50:50; soft pity from 66 is approximate (not published).
RULES = {
    "hsr": {"name": "星穹式", "game": "崩壞：星穹鐵道", "base5": 0.006, "soft": 74, "step": 0.06,
            "hard5": 90, "base4": 0.051, "hard4": 10, "cost": 160, "cur": "星瓊", "ticket": "星軌專票"},
    "wuwa": {"name": "鳴潮式", "game": "鳴潮", "base5": 0.008, "soft": 66, "step": 0.04,
             "hard5": 80, "base4": 0.06, "hard4": 10, "cost": 160, "cur": "星聲", "ticket": "浮金波紋"},
}
BASE5, BASE4, SOFT, HARD5, HARD4 = 0.006, 0.051, 74, 90, 10      # Star Rail rules (default)


def pool():
    p = Path(st.BASE) / "gacha_pool.json"           # optional, user-provided
    try:
        data = json.loads(p.read_text("utf-8"))
        base = {int(k): list(v) for k, v in data.items() if v}
    except (OSError, ValueError):
        base = POOL
    out = {k: list(v) for k, v in base.items()}
    for c in custom_cards():                        # cards added in the admin page
        if c["name"] not in out.setdefault(c["stars"], []):
            out[c["stars"]].append(c["name"])
    return out


# ---------- admin ("後台"): the owner sets rates, the next results, the UP card,
# tickets and their own cards. Local, single user; every change still travels
# Dashboard -> TimerCommand-I -> IoTtalk Join 22 -> FunRequest-O like a pull. ----------

CUSTOM_DIR = Path(st.DATA) / "gacha_custom"       # uploaded pictures (git-ignored)


def custom_cards():
    return [c for c in kv_json("gacha_custom", []) if c.get("stars") in (3, 4, 5) and c.get("name")]


def admin():
    a = kv_json("gacha_admin", {})
    a.setdefault("force", [])
    return a


def save_admin(a):
    summary.kv_set("gacha_admin", json.dumps(a, ensure_ascii=False))


def admin_rates(value):
    """'5★%,4★%,UP%' e.g. '5,20,100' (percent); 'reset' = the published rules."""
    a = admin()
    if str(value).strip() == "reset":
        for k in ("base5", "base4", "up"):
            a.pop(k, None)
        save_admin(a)
        return "🛠️ 機率已恢復原本規則", None, None
    try:
        b5, b4, up = (float(x) / 100 for x in str(value).split(","))
    except ValueError:
        return "🛠️ 格式：5★%,4★%,UP%（例 5,20,100）", None, None
    if not (0 <= b5 <= 1 and 0 <= b4 <= 1 and b5 + b4 <= 1 and 0 <= up <= 1):
        return "🛠️ 機率要在 0–100%，且 5★＋4★ 不超過 100%", None, None
    a.update(base5=b5, base4=b4, up=up)
    save_admin(a)
    return f"🛠️ 機率改為 5★ {b5:.1%}、4★ {b4:.1%}、出 5★ 時 UP {up:.0%}（保底規則照舊）", None, None


def admin_force(value):
    """Next results in order: 'name|name|...'; 'clear' empties the queue."""
    a = admin()
    if str(value).strip() in ("", "clear"):
        a["force"] = []
        save_admin(a)
        return "🛠️ 已清空指定結果", None, None
    names = {n for v in pool().values() for n in v}
    want = [x.strip() for x in str(value).split("|") if x.strip()]
    bad = [x for x in want if x not in names]
    if bad:
        return f"🛠️ 卡池裡沒有：{'、'.join(bad)}", None, None
    a["force"] = (a["force"] + want)[:50]
    save_admin(a)
    return f"🛠️ 接下來 {len(a['force'])} 抽依序是：{'、'.join(a['force'][:10])}{'…' if len(a['force']) > 10 else ''}", None, None


def admin_featured(value):
    a = admin()
    name = str(value or "").strip()
    if not name:
        a.pop("featured", None)
        save_admin(a)
        return f"🛠️ UP 恢復每週輪替（本週 {featured()}）", None, None
    if name not in pool()[5]:
        return f"🛠️ UP 必須是 5★ 卡：{name} 不是", None, None
    a["featured"] = name
    save_admin(a)
    return f"🛠️ UP 改為 ★★★★★ {name}", None, None


def admin_tickets(value):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return "🛠️ 抽數要是整數（可負數）", None, None
    g = gacha_state()
    g["tickets"] = max(0, min(99999, g["tickets"] + n))
    summary.kv_set("gacha", json.dumps(g, ensure_ascii=False))
    return f"🛠️ 抽卡券 {n:+d}，現在 {g['tickets']} 張", None, None


def admin_card_add(value):
    """'stars|name|picture file' (picture uploaded through the Dashboard first)."""
    try:
        stars, name, pic = str(value).split("|")
        stars, name = int(stars), name.strip()
    except ValueError:
        return "🛠️ 格式：星數|名稱|圖片", None, None
    if stars not in (3, 4, 5) or not 1 <= len(name) <= 14 or not (CUSTOM_DIR / pic).is_file():
        return "🛠️ 星數 3–5、名稱 1–14 字，且要先上傳圖片", None, None
    if any(name in v for v in pool().values()) and name not in {c["name"] for c in custom_cards()}:
        return f"🛠️ 已有同名的內建卡：{name}", None, None
    cards = [c for c in custom_cards() if c["name"] != name] + [{"name": name, "stars": stars, "img": pic}]
    summary.kv_set("gacha_custom", json.dumps(cards, ensure_ascii=False))
    return f"🛠️ 新卡加入卡池：{'★' * stars} {name}", [str(card_art(name, stars))], None


def admin_card_del(value):
    name = str(value or "").strip()
    cards = custom_cards()
    if name not in {c["name"] for c in cards}:
        return f"🛠️ 只能刪自己加的卡：{name}", None, None
    summary.kv_set("gacha_custom", json.dumps([c for c in cards if c["name"] != name], ensure_ascii=False))
    a = admin()
    a["force"] = [x for x in a["force"] if x != name]
    if a.get("featured") == name:
        a.pop("featured")
    save_admin(a)
    return f"🛠️ 已從卡池移除：{name}（收藏紀錄保留）", None, None


def featured(when=None):
    """This week's rate-up 5★ (changes every Monday, like a banner rotation),
    unless the admin page fixed one."""
    five = pool()[5]
    fixed = admin().get("featured")
    if fixed in five:
        return fixed
    return five[(when or datetime.now()).isocalendar()[1] % len(five)]


def rate5(rule, n):
    """Chance that pull number n since the last 5★ is a 5★."""
    r = RULES[rule]
    base = admin().get("base5", r["base5"])
    return 1.0 if n >= r["hard5"] else min(1.0, base + max(0, n - r["soft"] + 1) * r["step"])


def roll(g, rng, rule="hsr"):
    """One pull; mutates pity counters in g (p5, p4, guar). -> (stars, name)."""
    r = RULES[rule]
    a = admin()
    g["p5"] += 1
    g["p4"] += 1
    if a["force"]:                                    # admin: the next result is fixed
        name = a["force"].pop(0)
        save_admin(a)
        stars = next((k for k, v in pool().items() if name in v), 3)
        if stars >= 4:
            g["p4"] = 0
        if stars == 5:
            g["p5"] = 0
            g["guar"] = name != featured()
        return stars, name
    p = rate5(rule, g["p5"])
    base4 = a.get("base4", r["base4"])
    if rng.random() < p:
        stars = 5
    elif g["p4"] >= r["hard4"] or rng.random() < base4 / (1 - p):
        stars = 4
    else:
        stars = 3
    if stars >= 4:
        g["p4"] = 0
    if stars < 5:
        return stars, rng.choice(pool()[stars])
    g["p5"] = 0
    up, five = featured(), pool()[5]
    if g.get("guar") or rng.random() < a.get("up", 0.5) or len(five) == 1:
        g["guar"] = False
        return 5, up
    g["guar"] = True                                  # lost the 50:50, next 5★ is the rate-up
    return 5, rng.choice([x for x in five if x != up])


def featured_chance(rule, pulls, pity=0, guar=False, copies=1):
    """Exact chance of getting the rate-up 5★ `copies` times within `pulls` pulls."""
    r = RULES[rule]
    # state: (pulls since last 5★, guaranteed, copies got) -> probability
    states, done = {(pity, guar, 0): 1.0}, 0.0
    for _ in range(pulls):
        nxt = {}
        for (p, gu, c), w in states.items():
            q = rate5(rule, p + 1)
            if q < 1:
                nxt[(p + 1, gu, c)] = nxt.get((p + 1, gu, c), 0) + w * (1 - q)
            win = 1.0 if gu else 0.5
            for ww, ng, nc in ((win, False, c + 1), (1 - win, True, c)):
                if ww == 0:
                    continue
                if nc >= copies:
                    done += w * q * ww
                else:
                    nxt[(0, ng, nc)] = nxt.get((0, ng, nc), 0) + w * q * ww
        states = nxt
    return done


def worst_case(rule, pity=0, guar=False, copies=1):
    h = RULES[rule]["hard5"]
    return (h - pity) + (0 if guar else h) + (copies - 1) * 2 * h


def banner_state(g, rule):
    b = g.setdefault("banners", {})
    if rule == "hsr" and "hsr" not in b:            # older saves kept Star Rail pity at the top level
        b["hsr"] = {"p5": g.pop("p5", 0), "p4": g.pop("p4", 0), "guar": False}
    s = b.setdefault(rule, {"p5": 0, "p4": 0, "guar": False})
    g.pop("p5", None), g.pop("p4", None)
    return s


# ---------- card art (original: gradient, glow, rays and a colour emoji, drawn with Pillow) ----------

ART = {"論文之神": "📜", "零 Bug 傳說": "🛡️", "期末全勝": "🏆", "凌晨三點的靈感": "💡",
       "除錯大師": "🔍", "咖啡鍊金術士": "☕", "番茄鐘騎士": "🍅", "準時下班的人": "🏃",
       "GitHub 綠格收藏家": "🌱", "IoTtalk 接線員": "🔌",
       "一杯水": "💧", "便利貼": "🗒️", "橡皮擦": "🧽", "充電線": "🔋", "耳機": "🎧",
       "書籤": "🔖", "螢光筆": "🖍️", "草稿紙": "📝"}
TONE = {5: ((255, 214, 102), (196, 92, 22), (255, 236, 170)),     # top, bottom, frame
        4: ((176, 132, 255), (58, 34, 120), (214, 190, 255)),
        3: ((110, 176, 255), (24, 52, 110), (170, 210, 255))}
CARD_W, CARD_H = 300, 420


def card_art(name, stars):
    """One card picture (cached on disk). Unknown names get a sparkle."""
    import math
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    stars = stars if stars in TONE else 3
    pic = next((CUSTOM_DIR / c["img"] for c in custom_cards() if c["name"] == name), None)
    pic = pic if pic and pic.is_file() else None
    key = hashlib.sha1(f"v3|{name}|{stars}|{pic and pic.name}".encode()).hexdigest()[:16]
    path = Path(st.DATA) / "gacha_art" / f"{key}.png"
    if path.exists():
        return path
    top, bottom, frame = TONE[stars]
    img = Image.new("RGBA", (CARD_W, CARD_H))
    d = ImageDraw.Draw(img)
    for y in range(CARD_H):                                   # vertical gradient
        t = y / CARD_H
        d.line([(0, y), (CARD_W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    cx, cy = CARD_W // 2, 190
    glow = Image.new("RGBA", img.size)
    g = ImageDraw.Draw(glow)
    if stars >= 4:                                            # light rays
        for k in range(16 if stars == 5 else 10):
            a = k * 2 * math.pi / (16 if stars == 5 else 10)
            g.polygon([(cx, cy), (cx + 260 * math.cos(a - .08), cy + 260 * math.sin(a - .08)),
                       (cx + 260 * math.cos(a + .08), cy + 260 * math.sin(a + .08))], fill=(255, 255, 255, 70 if stars == 5 else 46))
    g.ellipse((cx - 95, cy - 95, cx + 95, cy + 95), fill=(255, 255, 255, 120))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(14)))
    rng = random.Random(key)                                  # sparkles, same every time
    for _ in range(18 if stars == 5 else 8):
        x, y, r = rng.randint(14, CARD_W - 14), rng.randint(50, 330), rng.choice((2, 3, 4))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 200))
    emo = ImageFont.truetype(str(Path(os.getenv("WINDIR", r"C:\Windows")) / "Fonts" / "seguiemj.ttf"), 109) \
        if (Path(os.getenv("WINDIR", r"C:\Windows")) / "Fonts" / "seguiemj.ttf").exists() else None
    if pic:                                                   # uploaded character, same frame
        from PIL import ImageOps
        box = (22, 58, CARD_W - 22, 312)
        size = (box[2] - box[0], box[3] - box[1])
        art = ImageOps.fit(Image.open(pic).convert("RGBA"), size, Image.LANCZOS, centering=(0.5, 0.3))
        soft = Image.new("L", size)
        ImageDraw.Draw(soft).rounded_rectangle((6, 6, size[0] - 7, size[1] - 7), 18, fill=255)
        soft = soft.filter(ImageFilter.GaussianBlur(5))       # soft edge into the card colour
        alpha = Image.composite(art.getchannel("A"), Image.new("L", size), soft)
        art.putalpha(alpha)
        img.alpha_composite(art, box[:2])
        for _ in range(6 if stars == 5 else 3):               # a few sparkles over the picture
            x, y, r = rng.randint(30, CARD_W - 30), rng.randint(70, 300), rng.choice((2, 3))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 220))
    elif emo:
        layer = Image.new("RGBA", (220, 220))
        ImageDraw.Draw(layer).text((110, 110), ART.get(name, "✨").replace("️", ""), font=emo, embedded_color=True, anchor="mm")
        layer = layer.resize((200, 200), Image.LANCZOS)
        img.alpha_composite(layer, (cx - 100, cy - 100))
    d.text((cx, 34), "★" * stars, font=font(30), fill="white", anchor="mm", stroke_width=3, stroke_fill=bottom)
    d.rounded_rectangle((16, 318, CARD_W - 16, 398), 14, fill=(16, 16, 30, 200))
    a, sp, b = name.rpartition(" ")
    lines = [name] if len(name) <= 7 else [a, b] if sp else [name[:7], name[7:14]]
    for k, line in enumerate(lines):
        d.text((cx, 358 + (k - (len(lines) - 1) / 2) * 30), line, font=font(26), fill="white", anchor="mm")
    mask = Image.new("L", img.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, CARD_W - 1, CARD_H - 1), 22, fill=255)
    out = Image.new("RGBA", img.size)
    out.paste(img, mask=mask)
    ImageDraw.Draw(out).rounded_rectangle((3, 3, CARD_W - 4, CARD_H - 4), 20, outline=frame, width=6)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
    return path


def gacha_state():
    g = kv_json("gacha", {})
    for k, v in (("tickets", 0), ("bag", {}), ("pulls", 0)):
        g.setdefault(k, v)
    banner_state(g, "hsr")
    return g


def gacha_image(results):
    from PIL import Image
    cols = min(5, len(results))
    rows = (len(results) + cols - 1) // cols
    w, h = CARD_W * 3 // 5, CARD_H * 3 // 5                    # 180 x 252 per card
    width = max(cols, 4) * (w + 20) + 20                       # single pull: landscape, card centred
    left = (width - (cols * (w + 20) + 20)) // 2
    img = Image.new("RGB", (width, rows * (h + 20) + 20), (18, 18, 32))
    for k, (stars, name) in enumerate(results):
        card = Image.open(card_art(name, stars)).resize((w, h), Image.LANCZOS)
        img.paste(card, (left + 20 + k % cols * (w + 20), 20 + k // cols * (h + 20)), card)
    return img


def gacha(value, rng=None):
    """value: '1' / '10' / 'wuwa:10' / 'hsr:1' (rules: Star Rail or Wuthering Waves style)."""
    rule, _, count = str(value).rpartition(":")
    rule = rule if rule in RULES else "hsr"
    n = 10 if count == "10" else 1
    g = gacha_state()
    if g["tickets"] < n:
        return (f"🎫 抽卡券不夠：有 {g['tickets']} 張，需要 {n} 張。"
                "完成一次讀書計時（/study）可得 1 張。"), None, None
    rng = rng or secrets.SystemRandom()
    g["tickets"] -= n
    b = banner_state(g, rule)
    results = [roll(b, rng, rule) for _ in range(n)]
    g["pulls"] += n
    for _, name in results:
        g["bag"][name] = g["bag"].get(name, 0) + 1
    summary.kv_set("gacha", json.dumps(g, ensure_ascii=False))
    best = max(s for s, _ in results)
    r, up = RULES[rule], featured()
    text = (f"【{r['name']}・UP {up}】" + ("🌟 出金了！" if best == 5 else "🎰 抽卡結果：") +
            "、".join(f"{'★' * s}{name}" for s, name in sorted(results, reverse=True)[:5]) +
            ("…" if n > 5 else "") +
            f"\n剩 {g['tickets']} 張券；距離保底 5★ 還有 {r['hard5'] - b['p5']} 抽"
            + ("，下一個 5★ 必定是 UP（大保底）。" if b["guar"] else "，下一個 5★ 有 50% 是 UP。"))
    return text, [save(gacha_image(results), "gacha")], None


def bag(value=None):
    g = gacha_state()
    if not g["bag"]:
        return f"🎒 背包是空的；抽卡券 {g['tickets']} 張。", None, None
    star = {n: s for s, names in pool().items() for n in names}
    items = sorted(g["bag"].items(), key=lambda kv: (-star.get(kv[0], 3), kv[0]))
    return (f"🎒 收藏 {len(items)} 種（共抽 {g['pulls']} 次，券 {g['tickets']} 張）："
            + "、".join(f"{'★' * star.get(n, 3)}{n}×{c}" for n, c in items)), None, None


def reward(value):
    g = gacha_state()
    g["tickets"] += 1
    summary.kv_set("gacha", json.dumps(g, ensure_ascii=False))
    return f"🎫 完成讀書計時，獲得 1 張抽卡券（共 {g['tickets']} 張），/gacha 抽卡！", None, None


# ---------- daily quiz (Open Trivia DB, no key; English questions) ----------

QUIZ_CATS = (18, 30, 17)                  # Computers, Gadgets, Science & Nature


def fetch_question(rng=None):
    import html
    import requests
    rng = rng or secrets.SystemRandom()
    r = requests.get("https://opentdb.com/api.php", timeout=10, params={
        "amount": 1, "type": "multiple", "category": rng.choice(QUIZ_CATS)})
    q = r.json()["results"][0]
    choices = [html.unescape(c) for c in q["incorrect_answers"] + [q["correct_answer"]]]
    rng.shuffle(choices)
    return {"q": html.unescape(q["question"]), "choices": choices,
            "answer": "ABCD"[choices.index(html.unescape(q["correct_answer"]))],
            "category": html.unescape(q["category"])}


def quiz(value=None, fetch=fetch_question):
    day = datetime.now().strftime("%Y-%m-%d")
    q = kv_json("quiz", {})
    if q.get("day") != day:
        q = {"day": day, **fetch()}
        q["shown"] = (f"🧠 今日問答（{q['category']}）：{q['q']}\n" + "\n".join(
            f"{'ABCD'[k]}. {c}" for k, c in enumerate(q["choices"])))
        summary.kv_set("quiz", json.dumps(q, ensure_ascii=False))
    done = "（今天已作答）" if q.get("result") else "用 /quiz_answer 或 Dashboard 的 A–D 作答。"
    return q["shown"] + "\n" + done, None, None


def answer(value):
    v = str(value or "").strip().upper()[:1]
    if v not in "ABCD" or not v:
        return "請回答 A、B、C 或 D。", None, None
    q = kv_json("quiz", {})
    if q.get("day") != datetime.now().strftime("%Y-%m-%d"):
        return "今天還沒出題，先用 /quiz。", None, None
    if q.get("result"):
        return f"今天已經答過了（{q['result']}）。明天再來！", None, None
    s = kv_json("quiz_score", {"right": 0, "total": 0, "streak": 0})
    ok = v == q["answer"]
    s["total"] += 1
    s["right"] += ok
    s["streak"] = s["streak"] + 1 if ok else 0
    right = f"{q['answer']}. {q['choices']['ABCD'.index(q['answer'])]}"
    q["result"] = "答對" if ok else f"答錯，正解 {right}"
    summary.kv_set("quiz", json.dumps(q, ensure_ascii=False))
    summary.kv_set("quiz_score", json.dumps(s))
    return ((f"✅ 答對！連續 {s['streak']} 天。" if ok else f"❌ 答錯，正解是 {right}。")
            + f"累計 {s['right']}/{s['total']}。"), None, None


# ---------- cat ----------

def cat(value=None):
    import requests
    r = requests.get("https://api.thecatapi.com/v1/images/search", timeout=10)
    url = r.json()[0]["url"]
    return f"🐱 休息一下，看隻貓：{url}", None, None


def execute(action, value):
    """-> (text, files or None, light [r, g, b] or None)"""
    fn = {"tarot": tarot, "horoscope": horoscope, "horoscope_set": horoscope_set,
          "lucky": lucky, "meme": meme, "gacha": gacha, "bag": bag,
          "reward": reward, "cat": cat, "quiz": quiz, "answer": answer,
          "admin_rates": admin_rates, "admin_force": admin_force, "admin_featured": admin_featured,
          "admin_tickets": admin_tickets, "admin_card_add": admin_card_add,
          "admin_card_del": admin_card_del}.get(action)
    if not fn:
        return f"不支援的 FunHub 指令：{action}", None, None
    return fn(value)


def receive_command(data):
    with st.database() as db:
        db.execute("BEGIN IMMEDIATE")
        cmd = st.claim_command(db, data, "fun")
        if not cmd:
            return
    try:
        text, files, light = execute(cmd["action"], cmd.get("value"))
    except Exception as e:
        text, files, light = f"FunHub 執行失敗：{e!r}", None, None
    with st.database() as db:
        st.emit(db, cmd["id"], text, light=light, ack=True, source="fun", files=files)
    print("[Fun Command]", cmd["action"], "->", text[:80], flush=True)


# ---------- Discord ----------

def register_fun(bot):
    import asyncio
    from typing import Literal
    import discord

    async def send(i, action, value=None):
        await asyncio.to_thread(st.submit, action, i.channel_id, target="fun",
                                value=value)
        await i.response.send_message("已送出命令至 IoTtalk，等待 FunHub 回應…",
                                      ephemeral=True)

    @bot.tree.command(name="tarot", description="塔羅抽牌：每日一張（可讓 Bulb 變代表色）或三張牌（娛樂）")
    async def tarot_cmd(i: discord.Interaction,
                        mode: Literal["daily", "three"] = "daily", bulb: bool = True):
        await send(i, "tarot", mode + (":bulb" if bulb and mode == "daily" else ""))

    @bot.tree.command(name="horoscope", description="今日星座運勢（科技紫微網官方連結＋SmartLife 娛樂小卡）")
    async def horoscope_cmd(i: discord.Interaction, sign: str = ""):
        await send(i, "horoscope", sign[:4])

    @bot.tree.command(name="horoscope_set", description="設定你的星座（牡羊…雙魚）")
    async def horoscope_set_cmd(i: discord.Interaction, sign: str):
        await send(i, "horoscope_set", sign[:4])

    @bot.tree.command(name="lucky_color", description="今日幸運色，Bulb 經 IoTtalk 切換成該顏色（娛樂）")
    async def lucky_cmd(i: discord.Interaction, bulb: bool = True):
        await send(i, "lucky", "bulb" if bulb else "nobulb")

    @bot.tree.command(name="meme", description="梗圖產生器：上下兩排文字，或 preset（cpu、study、bug、paper）")
    async def meme_cmd(i: discord.Interaction, top: str = "", bottom: str = "",
                       preset: Literal["none", "cpu", "study", "bug", "paper"] = "none"):
        await send(i, "meme", preset if preset != "none" else f"{top[:40]}|{bottom[:40]}")

    @bot.tree.command(name="gacha", description="學習扭蛋：完成讀書計時得抽卡券，單抽或十連；星穹式或鳴潮式規則")
    @discord.app_commands.describe(rules="星穹式：90 抽保底；鳴潮式：80 抽保底；兩者各自計算保底與 50:50")
    async def gacha_cmd(i: discord.Interaction, count: Literal["1", "10"] = "1",
                        rules: Literal["星穹式", "鳴潮式"] = "星穹式"):
        await send(i, "gacha", ("wuwa:" if rules == "鳴潮式" else "hsr:") + count)

    @bot.tree.command(name="gacha_bag", description="扭蛋收藏與抽卡券")
    async def bag_cmd(i: discord.Interaction):
        await send(i, "bag")

    @bot.tree.command(name="quiz", description="每日問答（Open Trivia DB，英文科技題）")
    async def quiz_cmd(i: discord.Interaction):
        await send(i, "quiz")

    @bot.tree.command(name="quiz_answer", description="回答今天的問答（每天一次）")
    async def quiz_answer_cmd(i: discord.Interaction, choice: Literal["A", "B", "C", "D"]):
        await send(i, "answer", choice)

    @bot.tree.command(name="cat", description="隨機貓咪圖片（TheCatAPI）")
    async def cat_cmd(i: discord.Interaction):
        await send(i, "cat")
