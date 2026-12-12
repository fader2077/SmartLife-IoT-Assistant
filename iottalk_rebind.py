"""Re-bind SmartLife devices in the IoTtalk project after a server reset.

class.iottalk.tw resets around 05:00 (seen 2026-11-25 and -26): the DAs
re-register by themselves, but the project loses every device binding, so
no data flows until someone re-binds them in the GUI. This does the same
HTTP calls the GUI makes (classgui static/ajax.js):

  connection_with_p_id_p_pwd -> reload_data (blocks + current bindings)
  -> get_device_list (candidates per block) -> bind_device -> restart_project

Only our own device names are bound. The Bulb (browser DA whose name changes
on every page load) and the course GPS block are left alone.

Password: IOTTALK_PROJECT_PWD in .env, else pass.txt (both outside git);
never printed. Run by hand:  py iottalk_rebind.py [--dry-run]
"""

import os
import sys
import json
from pathlib import Path

GUI = os.getenv("IOTTALK_GUI", "https://classgui.iottalk.tw")
P_ID = os.getenv("IOTTALK_PROJECT_ID", "1227")
OURS = {"discordbridge314833008", "m2hw7314833008", "timerbridge314833008",
        "smarttimer314833008", "musicplayer314833008", "posemonitor314833008",
        "voiceassistant314833008", "phonegps314833008", "pcagent314833008", "funhub314833008", "marketwatch314833008", "scenecontroller314833008", "infohub314833008", "autoengine314833008",
        "weatherreceiver314833008_v2", "triplogger314833008",
        "remotecontrol314833008", "smartlifelink314833008", "HsinchuWS_314833008",
        "cwastation314833008", "powermeter314833008"}


def password():
    pwd = os.getenv("IOTTALK_PROJECT_PWD")
    if pwd:
        return pwd
    f = Path(__file__).resolve().parent / "pass.txt"
    return f.read_text("utf-8").strip() if f.exists() else None


def feature(name):
    """GUI feature name without a live-status alias ("Context-I_314833008｜CO₂ 820")."""
    return name.split("｜")[0]


def blocks(data):
    """reload_data -> [(do_id, [features], bound_d_id or None, shown_name)]"""
    out = []
    for side, feats, key in (("in_device", "p_idf_list", "in_do_id"),
                             ("out_device", "p_odf_list", "out_do_id")):
        for o in data.get(side, []):
            names = [feature(f[0] if isinstance(f, list) else f) for f in o[feats]]
            shown, d_id = o["p_dm_name"][0], o["p_dm_name"][1]
            out.append((str(o[key]), names, d_id, shown))
    return out


SIM_ONLY = {"SimPanel_314833008"}   # never bound: IoTtalk Simulation drives it


def choose(candidates):
    """get_device_list device_info -> (d_name, d_id) of ours, or None.
    Ambiguous (two of ours) -> None: never guess."""
    mine = [(n, d) for n, _, d in candidates if n in OURS]
    return mine[0] if len(mine) == 1 else None


class Client:
    def __init__(self, timeout=10):
        import requests
        self.s = requests.Session()
        self.t = timeout
        self.h = {"X-Requested-With": "XMLHttpRequest", "Referer": GUI + "/connection"}

    def post(self, path, data):
        r = self.s.post(GUI + path, data=data, headers=self.h, timeout=self.t)
        r.raise_for_status()
        return r

    def login(self, pwd):
        self.s.get(GUI + "/connection", timeout=self.t)
        return self.post("/connection_with_p_id_p_pwd",
                         {"p_id": P_ID, "p_pwd": pwd}).json().get("result") is True

    def reload(self):
        return self.post("/reload_data", {"p_id": P_ID}).json()

    def candidates(self, do_id, feats):
        info = {"mount_info": {"device_feature_list": feats, "do_id": do_id},
                "p_id": P_ID}
        return self.post("/get_device_list",
                         {"feature_info": json.dumps(info)}).json()["device_info"]

    def bind(self, do_id, d_name, d_id):
        self.post("/bind_device", {"device_save_info": json.dumps([do_id, d_name, d_id])})

    def unbind(self, do_id, d_name, d_id):
        self.post("/unbind_device", {"device_save_info": json.dumps([do_id, d_name, d_id])})

    def restart(self):
        self.post("/restart_project", {"p_id": P_ID})

    def ensure_on(self):
        """Turn the project on if it is stopped. -> True if it was stopped.
        classgui's status is inverted: "Exec" = stopped (the GUI then shows the
        "turn on" key), "Stop" = running. Seen 2026-11-27 after the 05:00 reset:
        bindings back but nothing flowed until the project was turned on."""
        if self.post("/get_project_status", {"p_id": P_ID}).text.strip() == "Exec":
            self.post("/turn_on_project", {"p_id": P_ID})
            return True
        return False


def rebind(dry_run=False, client=None):
    """-> (bound [names], skipped [shown names]); raises on login failure."""
    pwd = password()
    if not pwd:
        raise RuntimeError("沒有專案密碼（.env 的 IOTTALK_PROJECT_PWD 或 pass.txt）")
    c = client or Client()
    if not c.login(pwd):
        raise RuntimeError("IoTtalk 專案登入失敗")
    bound, skipped = [], []
    for do_id, feats, d_id, shown in blocks(c.reload()):
        if d_id is not None or shown in SIM_ONLY:
            continue                              # already bound / simulation only
        pick = choose(c.candidates(do_id, feats))
        if not pick:
            skipped.append(shown)                 # Bulb, GPS, or not registered yet
            continue
        if not dry_run:
            c.bind(do_id, *pick)
        bound.append(pick[0])
    if bound and not dry_run:
        c.restart()
    global reopened
    reopened = not dry_run and c.ensure_on()
    return bound, skipped


def bind_bulb(name, client=None):
    """Bind the project's Bulb block to the browser Bulb page called `name`
    (e.g. '34c6.Bulb'). -> name it was bound to before (or None).
    Only an exact name match is bound; other students' bulbs are never picked."""
    c = client or Client()
    if not c.login(password() or ""):
        raise RuntimeError("IoTtalk 專案登入失敗")
    for do_id, feats, d_id, shown in blocks(c.reload()):
        if sorted(feats) != ["Color-O", "Luminance-O"]:
            continue
        hit = [(n, d) for n, _, d in c.candidates(do_id, feats) if n == name]
        if not hit:
            raise RuntimeError(f"IoTtalk 上找不到 {name}（Bulb 網頁還沒註冊？）")
        if d_id == hit[0][1]:
            return name                               # already this one
        if d_id is not None:
            c.unbind(do_id, shown, d_id)
        c.bind(do_id, *hit[0])
        c.restart()
        return shown if d_id is not None else None
    raise RuntimeError("專案裡沒有 Bulb 方塊（Color-O、Luminance-O）")


reopened = False                 # last rebind() found the project stopped


def text(bound, skipped):
    names = sorted(set(bound))
    skipped = sorted(set(skipped))
    bulb = any("bulb" in s.lower() for s in skipped)
    tail = (f"未處理：{'、'.join(skipped)}" +
            ("（Bulb 請重新整理網頁後在 GUI 綁定）" if bulb else "") + "。") if skipped else ""
    if reopened:
        tail += "IoTtalk 專案原本是停止狀態，已重新開啟。"
    if not names:
        return "🔗 IoTtalk 綁定檢查：沒有需要重新綁定的裝置。" + tail
    return (f"🔗 已自動重新綁定 {len(names)} 個 IoTtalk 裝置（{len(bound)} 個方塊）："
            f"{'、'.join(names)}。" + tail)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from dotenv import load_dotenv
        load_dotenv(Path(__file__).resolve().parent / ".env")
    except ImportError:
        pass
    if "--bulb" in sys.argv:                      # py iottalk_rebind.py --bulb 34c6.Bulb
        print("previous:", bind_bulb(sys.argv[sys.argv.index("--bulb") + 1]))
        sys.exit()
    b, sk = rebind(dry_run="--dry-run" in sys.argv)
    print(("（試跑，未實際綁定）" if "--dry-run" in sys.argv else "") + text(b, sk))
