"""Crop the Discord #iottalk screenshots (taken with sidebars hidden) to the message
range shown in the paper appendix. Input: viewport JPEGs; output docs/paper/figs/dc_*.png.

    py tools/crop_discord.py <screenshot dir>
"""
import sys
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "docs" / "paper" / "figs"
# name: (source, top, bottom) in screenshot pixels, chosen by eye per screenshot
CROPS = {
    "dc_study": ("f1.jpg", 55, 548),
    "dc_posture1": ("f2.jpg", 55, 178),
    "dc_posture2": ("f3.jpg", 55, 120),
    "dc_pc": ("f4.jpg", 55, 318),
    "dc_health_daily": ("f5.jpg", 55, 388),
    "dc_limit_life": ("f6.jpg", 55, 312),
    "dc_summary": ("f7.jpg", 55, 425),
    "dc_flow": ("f8.jpg", 55, 435),
    "dc_hsr": ("f9.jpg", 55, 310),
    "dc_concert": ("f10.jpg", 55, 480),
    "dc_sim": ("f11.jpg", 55, 76),
    "dc_gacha": ("f12.jpg", 55, 365),
}


def right_edge(im, top, bottom):
    """Last column with text (bright pixels) + margin; the chat background is dark."""
    g = im.convert("L").crop((0, top, im.width, bottom))
    px = g.load()
    for x in range(g.width - 1, -1, -1):
        if x > 1380:          # skip the page's right gutter / floating widget
            continue
        if any(px[x, y] > 140 for y in range(0, g.height, 2)):
            return min(im.width, x + 16)
    return im.width


def main(src):
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (f, top, bottom) in CROPS.items():
        im = Image.open(Path(src) / f)
        im.crop((0, top, right_edge(im, top, bottom), bottom)).save(OUT / f"{name}.png")
        print(name)


if __name__ == "__main__":
    main(sys.argv[1])
