"""One-message system check (/health), built on the PC by PCAgent and sent
through IoTtalk: services under start_all.py, the supervisor itself,
IoTtalk server + per-device ping round trips, M2 freshness, active alerts,
disk, last database backup.
"""

import os
import json
import time

import psutil

import smart_timer as st
import start_all
import watchdog
import dbbackup


def supervisor_running():
    for p in psutil.process_iter(["cmdline"]):
        try:
            args = p.info["cmdline"] or []
        except psutil.Error:
            continue
        if any(a.endswith("start_all.py") for a in args) and \
                not {"status", "stop"} & set(args):
            return True
    return False


def services():
    snap = start_all.snapshot()
    return {name: bool(start_all.running(name, snap)) for name in start_all.SERVICES}


def m2_age(now):
    try:
        w = json.loads((st.DATA / "weather_state.json").read_text("utf-8"))
        # receive time can be a hair ahead of this process's clock read
        return max(0.0, now - max(v.get("timestamp", 0) for v in w.values()))
    except (OSError, ValueError):
        return None


def report(now=None, svc=None, sup=None, alerts=None, net=None, m2=None,
           disk=None, backup=None, defender=None):
    """Pure formatter; every argument can be injected for tests."""
    now = now or time.time()
    svc = services() if svc is None else svc
    sup = supervisor_running() if sup is None else sup
    alerts = list(watchdog.problems(now).values()) if alerts is None else alerts
    net = watchdog.status_text(now) if net is None else net
    m2 = m2_age(now) if m2 is None else m2
    if disk is None:
        disk = psutil.disk_usage(os.getenv("SystemDrive", "C:") + "\\").percent
    backup = dbbackup.status() if backup is None else backup

    down = [n for n, ok in svc.items() if not ok]
    ok = not down and sup and not alerts and m2 is not None and m2 < watchdog.M2_STALE
    lines = [("🩺 系統體檢：全部正常" if ok else "🩺 系統體檢：有需要注意的項目")]
    lines.append(f"・服務 {len(svc) - len(down)}/{len(svc)} 執行中" +
                 (f"（停止：{'、'.join(down)}）" if down else "") +
                 ("；自動重啟監控執行中" if sup else "；⚠️ start_all.py 監控沒有在執行"))
    lines.append("・" + net.replace("\n", "\n・"))
    lines.append("・M2 資料：" + ("沒有資料" if m2 is None else
                                  f"{m2:.0f} 秒前更新" if m2 < watchdog.M2_STALE
                                  else f"⚠️ {m2 / 60:.0f} 分鐘沒更新"))
    lines.append(f"・磁碟 C: 已用 {disk:.0f}%" + ("（偏滿，見 /pc_disk）" if disk >= 90 else ""))
    lines.append("・" + backup.split("還原：")[0].rstrip("，。") + "。")
    if defender is None:
        try:
            import life
            defender = life.defender()[0]
        except Exception:
            defender = "🛡️ Defender：無法讀取狀態"
    if defender:
        lines.append("・" + defender.split("（只讀")[0])
    if alerts:
        lines.append("・目前告警：" + "；".join(a[:40] for a in alerts))
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
