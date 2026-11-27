"""Draw docs/architecture.png (used by the Word report and the slides).
Run: .venv-docs\\Scripts\\python.exe tools\\make_arch_diagram.py
Columns only connect to their neighbours, so no arrow crosses a box.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
OUT = Path(__file__).resolve().parent.parent / "docs" / "architecture.png"

fig, ax = plt.subplots(figsize=(14, 7.4), dpi=160)
ax.set_xlim(0, 14)
ax.set_ylim(0, 7.4)
ax.axis("off")

GRAY, BLUE, ORANGE, GREEN, PURPLE = ("#eef0f3", "#dbe7ff", "#ffe9cc",
                                     "#dcf5e3", "#efe3ff")


def box(x, y, w, h, text, color, size=10, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.03,rounding_size=0.1",
                                fc=color, ec="#4a5568", lw=1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=size, weight="bold" if bold else "normal")


def link(x1, x2, y, both=False):
    ax.annotate("", xy=(x2, y), xytext=(x1, y),
                arrowprops=dict(arrowstyle="<|-|>" if both else "-|>",
                                color="#4a5568", lw=1.2))


heads = [(0.2, "使用者介面"), (3.0, "控制器"), (6.25, "IoTtalk"),
         (8.55, "裝置 DA（Python）"), (11.75, "實體輸入／輸出")]
for x, t in heads:
    ax.text(x, 7.1, t, fontsize=12, weight="bold")

# column 1: user-facing entry points
box(0.2, 5.2, 2.2, 1.0, "Discord\n100 Slash Commands\n＋按鈕", GRAY, 9.5)
box(0.2, 3.7, 2.2, 1.0, "Web Dashboard\nReact＋Tailwind", GRAY, 9.5)
link(2.4, 3.0, 5.7, both=True)
link(2.4, 3.0, 4.2)

# column 2: single controller + queue
box(3.0, 3.4, 2.7, 3.2, "bot.py\n單一控制器\n\nassistant\n意圖解析\n\nscenes\n情境規則",
    BLUE, 10, True)
box(3.0, 1.2, 2.7, 1.8, "smartlife.db\n命令／事件佇列\n去重・過期・確認", BLUE, 9.5)
ax.annotate("", xy=(4.35, 3.0), xytext=(4.35, 3.4),
            arrowprops=dict(arrowstyle="<|-|>", color="#4a5568", lw=1.2))

# column 3: IoTtalk
box(6.25, 0.6, 1.9, 6.0, "SmartLife\n_314833008\n\n19 Device\nObjects\n\n33 Joins\n\nJoin 函式\n規則判斷",
    ORANGE, 10.5, True)
link(5.7, 6.25, 2.1, both=True)
ax.text(5.97, 2.5, "Command-I\nNotify-O", fontsize=7, ha="center")
link(5.7, 6.25, 5.0)
ax.text(5.97, 5.15, "bulb\nstate", fontsize=7.5, ha="center")

# column 4: device DAs, column 5: physical I/O
rows = [("DiscordBridge", "IoTtalk Bulb 網頁", PURPLE),
        ("M2 → WeatherReceiver", "M2 微氣象站", PURPLE),
        ("TimerBridge・SmartTimer", "計時・提醒・鬧鐘", PURPLE),
        ("MusicPlayer", "電腦喇叭（音樂）", PURPLE),
        ("PCAgent", "Windows（監控・控制）", PURPLE),
        ("FunHub・MarketWatch", "娛樂・公開行情 API", PURPLE),
        ("SceneController・InfoHub", "情境・天氣交通 API", PURPLE),
        ("AutoEngine", "規則・多步驟流程", PURPLE),
        ("PoseMonitor（選配）", "Webcam（本機推論）", PURPLE)]
for i, (da, io, c) in enumerate(rows):
    y = 6.1 - i * 0.68
    box(8.55, y, 2.8, 0.52, da, GREEN, 9)
    box(11.75, y, 2.1, 0.52, io, c, 8.3)
    link(8.15, 8.55, y + 0.26, both=True)
    link(11.35, 11.75, y + 0.26, both=True)

ax.text(0.2, 0.15,
        "所有控制命令與裝置事件皆經 IoTtalk Join 轉送；燈泡狀態只由 bot 寫入；規則由 IoTtalk Join 34 判斷；影像只在本機處理。",
        fontsize=9, color="#4a5568")
OUT.parent.mkdir(exist_ok=True)
fig.savefig(OUT, bbox_inches="tight", facecolor="white")
print("wrote", OUT)
