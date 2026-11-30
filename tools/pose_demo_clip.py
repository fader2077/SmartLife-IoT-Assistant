"""Build the PoseMonitor demo camera clip (downloads/ is not in Git).

Source: Wikimedia Commons "Geri- Texting Tip.webm" (CDC, public domain).
Segments: seated facing the camera (calibration), looking down at a phone,
facing the camera again, 10 s of black (away), back. Each part is played
forward and backward at 5 fps so it outlasts the reminder thresholds.
Run: py tools\\pose_demo_clip.py   (needs ffmpeg on PATH)
"""
import subprocess
import urllib.request
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "downloads" / "people" / "video"
SRC_URL = "https://upload.wikimedia.org/wikipedia/commons/c/cc/Geri-_Texting_Tip.webm"
FILTER = (
    "[0:v]fps=5,scale=960:540,setsar=1,split=5[a][b][c][e][f];"
    "[a]trim=1.8:6.2,setpts=PTS-STARTPTS,split[a1][a2];[a2]reverse[ar];"
    "[b]trim=11.9:14.8,setpts=PTS-STARTPTS,split=4[b1][b2][b3][b4];"
    "[b2]reverse[br];[b4]reverse[br2];"
    "[c]trim=21.6:24.6,setpts=PTS-STARTPTS,split[c1][c2];[c2]reverse[cr];"
    "[1:v]setsar=1[d1];"
    "[e]trim=1.8:6.2,setpts=PTS-STARTPTS[e1];[f]trim=21.6:24.6,setpts=PTS-STARTPTS[f1];"
    "[a1][ar][b1][br][b3][br2][c1][cr][d1][e1][f1]concat=n=11:v=1:a=0,fps=5[out]")


def main():
    DIR.mkdir(parents=True, exist_ok=True)
    src = DIR / "pd_texting.webm"
    if not src.exists():
        req = urllib.request.Request(SRC_URL, headers={"User-Agent": "SmartLifeTest/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            src.write_bytes(r.read())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src),
                    "-f", "lavfi", "-i", "color=black:s=960x540:r=5:d=10",
                    "-filter_complex", FILTER, "-map", "[out]", "-an",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(DIR / "demo_clip.mp4")], check=True)
    print(DIR / "demo_clip.mp4")


if __name__ == "__main__":
    main()
