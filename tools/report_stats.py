"""Usage and posture statistics for the paper, from the local SQLite the devices fill
(pc_usage, pc_distract, timer_events source=pose, timer_commands) and the Discord
messages the bot really posted (discord_log). Writes docs/paper/stats.json and
two figures in docs/paper/figs. App names are grouped into categories (life.py);
only distraction keywords and categories are reported, no window titles.

    py tools/report_stats.py [first-day last-day]   (default 2026-11-23 2026-11-29)
"""
import json
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import life  # noqa: E402
import smart_timer as st  # noqa: E402
import summary  # noqa: E402

OUT = ROOT / "docs" / "paper"
POSE_KINDS = [("姿勢提醒", "posture"), ("偵測到離席", "away"), ("偵測到回座", "back"),
              ("久坐提醒：", "sedentary"), ("距離提醒", "distance"), ("護眼提醒", "eye")]


def pose_events(t0, t1):
    c = Counter()
    with st.database() as db:
        for (body,) in db.execute("SELECT body FROM timer_events WHERE source = 'pose' "
                                  "AND created BETWEEN ? AND ?", (t0, t1)):
            text = json.loads(body).get("text") or ""
            for word, key in POSE_KINDS:
                if word in text:
                    c[key] += 1
    return {k: c[k] for _, k in POSE_KINDS}


def discord_samples():
    """One real example per kind of message, as the bot posted it."""
    pats = {"usage": "🖥️ 今天使用電腦", "daily": "📊 11/29 每日總結", "weekly": "🗓️ 週總結",
            "posture": "⚠️ 姿勢提醒", "calib": "📐 姿態校準完成", "life": "📊 生活紀錄",
            "limit": "⏰ 分心每日上限"}
    out = {}
    with st.database() as db:
        for k, p in pats.items():
            r = db.execute("SELECT ts, text FROM discord_log WHERE text LIKE ? ORDER BY id DESC LIMIT 1",
                           (p + "%",)).fetchone()
            if r:
                out[k] = {"time": datetime.fromtimestamp(r["ts"]).strftime("%Y-%m-%d %H:%M"),
                          "text": r["text"]}
    return out


def main(first="2026-11-23", last="2026-11-29"):
    d0, d1 = datetime.fromisoformat(first), datetime.fromisoformat(last)
    days = []
    d = d0
    while d <= d1:
        t0, t1 = summary.day_bounds(d)
        c = summary.collect(d, now=t1)
        key = d.strftime("%Y-%m-%d")
        sc = summary.score(c)
        days.append({
            "date": c["date"],
            "computer_h": round(sum(s for _, s in c["apps"]) / 3600, 2),
            "categories_min": {k: round(v / 60) for k, v in life.by_category(key).items()},
            "distract_min": round(sum(s for _, s in c["distract"]) / 60),
            "distract_top": [(w, round(s / 60)) for w, s in c["distract"][:3]],
            "focus_sessions": c["focus"][0], "focus_min": round(c["focus"][1], 1),
            "away_events_pc": c["away"],
            "posture_score": round(c["posture"][0]) if c["posture"] else None,
            "posture_beats": c["posture"][1] if c["posture"] else 0,
            "pose": pose_events(t0, t1),
            "score": sc[0] if sc else None,
        })
        d += timedelta(days=1)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "figs").mkdir(exist_ok=True)
    data = {"days": days, "discord": discord_samples()}
    (OUT / "stats.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    figures(days)
    return data


def figures(days):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
    plt.rcParams["font.size"] = 9
    x = [d["date"] for d in days]
    cats = ["開發", "文書", "溝通", "娛樂", "瀏覽器", "其他"]
    fig, ax = plt.subplots(figsize=(5.2, 2.6), dpi=200)
    bottom = [0] * len(days)
    for cat in cats:
        h = [d["categories_min"].get(cat, 0) / 60 for d in days]
        ax.bar(x, h, bottom=bottom, label=cat, color=[v / 255 for v in life.COLOURS[cat]], width=.65)
        bottom = [b + v for b, v in zip(bottom, h)]
    ax.plot(x, [d["distract_min"] / 60 for d in days], "k.--", lw=1, label="分心網站／程式")
    ax.set_ylabel("小時")
    ax.legend(ncol=4, fontsize=7, frameon=False, loc="upper left")
    ax.set_ylim(0, max(bottom) * 1.35 + .1)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "figs" / "usage.png")
    plt.close(fig)

    keys = [("posture", "姿勢提醒"), ("away", "離席"), ("back", "回座"), ("sedentary", "久坐"),
            ("distance", "離螢幕太近")]
    fig, ax = plt.subplots(figsize=(5.2, 2.4), dpi=200)
    w = .16
    for i, (k, label) in enumerate(keys):
        ax.bar([j + (i - 2) * w for j in range(len(days))], [d["pose"][k] for d in days], w, label=label)
    ax.set_xticks(range(len(days)), x)
    ax.set_ylabel("事件數")
    ax.legend(ncol=5, fontsize=7, frameon=False, loc="upper left")
    ax.set_ylim(0, max(max(d["pose"].values()) for d in days) * 1.3 + 1)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "figs" / "pose.png")
    plt.close(fig)


if __name__ == "__main__":
    data = main(*sys.argv[1:3])
    for d in data["days"]:
        print(d["date"], d["computer_h"], "h", d["distract_min"], "min distract", d["focus_sessions"],
              d["focus_min"], "posture", d["posture_score"], d["posture_beats"], d["pose"], d["score"])
    print(list(data["discord"]))
