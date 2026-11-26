"""LifeAnalytics: where the computer time goes, by category, plus the
read-only Windows Defender status (Get-MpComputerStatus; nothing is changed).

Data: pc_usage (app seconds per day, recorded by PCAgent; app names only).
"""
import json
import subprocess
from datetime import datetime, timedelta

import smart_timer as st

CATEGORIES = [  # (category, exe / keyword list); first match wins
    ("開發", ["code", "windowsterminal", "python", "pycharm", "idea", "devenv", "git",
             "powershell", "cmd", "wsl", "docker", "claude", "cursor"]),
    ("文書", ["winword", "powerpnt", "excel", "acrobat", "pdf", "notepad", "onenote",
             "obsidian", "notion", "zotero"]),
    ("溝通", ["discord", "line", "teams", "slack", "telegram", "zoom", "outlook", "messenger"]),
    ("娛樂", ["spotify", "steam", "epicgames", "riot", "league", "valorant", "genshin",
             "starrail", "netflix", "vlc", "potplayer"]),
    ("瀏覽器", ["msedge", "chrome", "firefox", "brave", "opera"]),
]


def category(app):
    a = app.lower().removesuffix(".exe")
    return next((c for c, words in CATEGORIES if any(w in a for w in words)), "其他")


def by_category(day):
    with st.database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS pc_usage "
                   "(day TEXT, app TEXT, seconds REAL, PRIMARY KEY (day, app))")
        rows = db.execute("SELECT app, seconds FROM pc_usage WHERE day = ?", (day,)).fetchall()
    out = {}
    for r in rows:
        c = category(r["app"])
        out[c] = out.get(c, 0) + r["seconds"]
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def week(today=None):
    today = today or datetime.now()
    return [((today - timedelta(days=k)).strftime("%m/%d"),
             by_category((today - timedelta(days=k)).strftime("%Y-%m-%d"))) for k in range(6, -1, -1)]


COLOURS = {"開發": (40, 110, 200), "文書": (90, 160, 90), "溝通": (230, 150, 40),
           "娛樂": (200, 70, 90), "瀏覽器": (130, 100, 190), "其他": (150, 150, 150)}


def chart(days):
    """Stacked bars per day (hours), drawn locally -> PNG path."""
    from PIL import Image, ImageDraw
    import funhub
    W, H, pad = 900, 420, 60
    img = Image.new("RGB", (W, H), (250, 248, 242))
    d = ImageDraw.Draw(img)
    top = max(1.0, max(sum(c.values()) / 3600 for _, c in days))
    bw = (W - 2 * pad) / len(days)
    for k, (label, cats) in enumerate(days):
        y = H - pad
        for c, s in cats.items():
            h = s / 3600 / top * (H - 2 * pad)
            if h >= 1:
                d.rectangle((pad + k * bw + 10, y - h, pad + (k + 1) * bw - 10, y),
                            fill=COLOURS.get(c, (150, 150, 150)), outline=(250, 248, 242), width=2)
            y -= h
        total = sum(cats.values()) / 3600
        d.text((pad + (k + 0.5) * bw, H - pad + 8), label, font=funhub.font(16, False),
               fill=(90, 90, 90), anchor="ma")
        if total:
            d.text((pad + (k + 0.5) * bw, y - 4), f"{total:.1f}h", font=funhub.font(16, False),
                   fill=(60, 60, 60), anchor="md")
    x = pad
    for c, col in COLOURS.items():                     # legend
        d.rectangle((x, 18, x + 14, 32), fill=col)
        d.text((x + 20, 25), c, font=funhub.font(16, False), fill=(60, 60, 60), anchor="lm")
        x += 90
    return funhub.save(img, "life")


def fmt(cats):
    total = sum(cats.values())
    if not total:
        return "還沒有紀錄"
    return "、".join(f"{c} {s / 60:.0f} 分（{s / total * 100:.0f}%）" for c, s in cats.items())


def report(value=None):
    today = by_category(datetime.now().strftime("%Y-%m-%d"))
    days = week()
    wk = {}
    for _, cats in days:
        for c, s in cats.items():
            wk[c] = wk.get(c, 0) + s
    wk = dict(sorted(wk.items(), key=lambda kv: -kv[1]))
    return (f"📊 生活紀錄（只存程式名稱）\n今天：{fmt(today)}\n近 7 天：{fmt(wk)}"), [chart(days)]


def defender():
    """Read-only Microsoft Defender status."""
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                        "Get-MpComputerStatus | Select-Object AntivirusEnabled,"
                        "RealTimeProtectionEnabled,AntivirusSignatureAge,QuickScanAge "
                        "| ConvertTo-Json"], capture_output=True, text=True, timeout=30,
                       creationflags=0x08000000)
    s = json.loads(r.stdout)
    return fmt_defender(s)


def fmt_defender(s):
    ok = s["AntivirusEnabled"] and s["RealTimeProtectionEnabled"]
    scan = s.get("QuickScanAge")
    return ((f"🛡️ Defender：{'防毒與即時保護已開啟' if ok else '⚠️ 防毒或即時保護已關閉'}，"
             f"病毒碼 {s['AntivirusSignatureAge']} 天前更新，"
             + (f"上次快速掃描 {scan} 天前" if scan is not None and scan < 10000 else "尚未做過快速掃描")
             + "（只讀取狀態，不修改任何安全設定）"), ok)
