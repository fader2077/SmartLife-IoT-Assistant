"""Live view of the IoTtalk project for the Dashboard, and the Simulation demo.

Same classgui calls the IoTtalk GUI makes (iottalk_rebind.Client). The project
password stays on this PC (pass.txt / .env); the browser only sees
/api/iottalk on 127.0.0.1.

  topology()  devices, features, joins (who feeds whom), bound device names;
              cached 60 s.
  live()      Monitor values of a few joins (what IoTtalk really delivered:
              Bulb colour, M2 temperature, Join 30 / 31 results); cached 2 s.
  sim_demo()  IoTtalk Simulation, scripted. On class.iottalk.tw Simulation
              only drives IDFs whose device is NOT bound (bound devices keep
              their real data), so the project has SimPanel_314833008: a
              device object that is never bound, with DiscordColor-I (Join 32
              -> Bulb Color-O) and RainProb-I (Join 33 -> WeatherReceiver,
              same IDF function as Join 30). The demo turns Simulation on,
              sets the simulated IDFs to Step (no random stream), pushes Bulb
              red / green / blue and rain 80 %, restores Continue and turns
              Simulation off. While it runs, sim_active() is true:
              DiscordBridge pauses its 1 s re-send (else Join 2 would paint
              the real colour over the simulated one) and rain results are
              tagged simulated (Discord notice says so). Bound devices such
              as M2 keep sending real data throughout.
"""
import json
import threading
import time

import smart_timer as st

SIM_FLAG = st.DATA / "iottalk_sim.json"
WATCH = ("Join 2", "Join 3", "Join 7", "Join 30", "Join 31", "Join 32", "Join 33", "Join 34", "Join 42")   # joins shown live
_lock = threading.Lock()
_c = {"client": None, "topo": None, "topo_t": 0.0, "live": {}, "live_t": 0.0, "stages": {}}
demo = {"running": False, "log": [], "t": 0.0}


def client():
    import iottalk_rebind as rb
    if _c["client"] is None:
        c = rb.Client()
        if not c.login(rb.password() or ""):
            raise RuntimeError("IoTtalk 專案登入失敗")
        _c["client"] = c
    return _c["client"]


def call(path, data):
    """POST; logs in again once only when the session expired (401 / 403)."""
    import requests
    try:
        return client().post(path, data)
    except requests.HTTPError as e:
        if e.response is None or e.response.status_code not in (401, 403):
            raise
        _c["client"] = None
        return client().post(path, data)


def topology():
    with _lock:
        if _c["topo"] and time.time() - _c["topo_t"] < 60:
            return _c["topo"]
        import iottalk_rebind as rb
        d = call("/reload_data", {"p_id": rb.P_ID}).json()
        devices = []
        for side, feats, key in (("in", "p_idf_list", "in_do_id"), ("out", "p_odf_list", "out_do_id")):
            for o in d[f"{side}_device"]:
                bound = o["p_dm_name"][1] is not None
                devices.append({"side": side, "id": o[key], "model": o["p_dm_name"][0] if not bound else None,
                                "name": o["p_dm_name"][0], "bound": bound,
                                "features": [[f[0], f[1]] for f in o[feats]]})
        joins = []
        for na, name, _idx in sorted(d["join"], key=lambda j: int(j[1].split()[-1])):
            m = call("/get_monitor_info", {"na_id": na}).json()
            joins.append({"na": na, "name": name, "multi": m.get("is_multiple_join", False),
                          "idf": [x[1] for x in m.get("idf_info", [])],
                          "odf": [x[1] for x in m.get("odf_info", [])]})
        sim = call("/get_sim_status", {"p_id": rb.P_ID}).text.strip()
        on = call("/get_project_status", {"p_id": rb.P_ID}).text.strip()
        # classgui reports "Exec" for a switch that is OFF (see iottalk_rebind.ensure_on)
        _c["topo"] = {"devices": devices, "joins": joins,
                      "simulation": sim != "Exec", "project_on": on != "Exec"}
        _c["topo_t"] = time.time()
        return _c["topo"]


def live():
    """{join name: {"in": [...], "join": [...], "out": [...], "t": "hh:mm:ss"}}"""
    with _lock:
        if time.time() - _c["live_t"] < 2:
            return _c["live"]
    topo = topology()
    out = {}
    with _lock:
        call("/monitoring_switch", {"p_id": __import__("iottalk_rebind").P_ID, "state": "true"})
        for j in topo["joins"]:
            if j["name"] not in WATCH or not j["idf"] or not j["odf"]:
                continue
            st_ = _c["stages"].get(j["na"])
            if st_ is None:
                st_ = call("/get_substage_list", {"monitor_info": json.dumps({
                    "na_id": j["na"], "odfo_id": j["odf"][0], "is_multiple_join": j["multi"]})}).json()
                _c["stages"][j["na"]] = st_
            vals = {}
            for i, idfo in enumerate(j["idf"]):
                d = call("/pull_monitored_data", {"data_path_info": json.dumps({
                    "na_id": j["na"], "idfo_id": idfo, "i_substage": st_["idf"][0],
                    "o_substage": st_["odf"][-1], "odfo_id": j["odf"][0],
                    "execution_mode": "Continue", "is_multiple_join": j["multi"]})}).json()
                last = lambda k: d.get(k)[-1] if d.get(k) else None
                vals.setdefault("in", []).append(last("in"))
                vals["out"] = last("out") or vals.get("out")
                vals["join"] = last("join") or vals.get("join")
            out[j["name"]] = vals
        _c["live"], _c["live_t"] = out, time.time()
    return out


# ---------- Simulation demo ----------

def sim_active():
    try:
        return json.loads(SIM_FLAG.read_text("utf-8")).get("until", 0) > time.time()
    except (OSError, ValueError):
        return False


def _flag(on):
    if on:
        SIM_FLAG.write_text(json.dumps({"until": time.time() + 180}), "utf-8")
    else:
        SIM_FLAG.unlink(missing_ok=True)


def _say(text):
    demo["log"].append([time.strftime("%H:%M:%S"), text])
    print("[SimDemo]", text, flush=True)


SIM_DM = "SimPanel_314833008"
# (SimPanel IDF, typed value or None = one random sample (Step), what it shows).
# class.iottalk.tw accepts typed values only for single-value IDFs, so the
# 3-value colour uses Step random samples.
STEPS = [
    ("DiscordColor-I_314833008", None, "Step：隨機顏色 → Join 32 → Bulb Color-O"),
    ("DiscordColor-I_314833008", None, "Step：再一個隨機顏色"),
    ("DiscordColor-I_314833008", None, "Step：再一個隨機顏色"),
    ("RainProb-I_314833008", "80", "輸入降雨 80% → Join 33 IDF 函式判定 RainAlert → Discord"),
]


def sim_demo(wait=5):
    if demo["running"]:
        return False
    demo.update(running=True, log=[], t=time.time())
    threading.Thread(target=_run_demo, args=(wait,), daemon=True).start()
    return True


def _run_demo(wait):
    import iottalk_rebind as rb
    P = rb.P_ID
    toggled = []
    try:
        devs = [d for d in topology()["devices"] if d["side"] == "in"]
        idfo = {f[0]: f[1] for d in devs if d["name"] == SIM_DM for f in d["features"]}
        unbound = [f[1] for d in devs if not d["bound"] for f in d["features"]]
        _flag(True)
        _say("開啟 IoTtalk Simulation（真實輸入暫停）")
        call("/turn_on_simulation", {"p_id": P})
        time.sleep(2)                                  # same order as the GUI: on, wait, restart
        call("/restart_project", {"p_id": P})
        time.sleep(2)
        failed = []
        for dfo in unbound:                            # Step mode: no random stream
            name = dfo
            try:
                m = json.loads(call("/get_simulator_mode", {"dfo_id": dfo}).text)
                if m.get("execution_mode") == "Continue":
                    call("/toggle_execution_mode", {"idfo_id": dfo})
                    toggled.append(dfo)
            except Exception:
                failed.append(name)
        _say(f"{len(toggled)} 個模擬 IDF 改為 Step：只送指定的值" +
             (f"（{len(failed)} 個無法切換）" if failed else ""))
        time.sleep(3)
        for name, value, text in STEPS:
            if value is None:
                call("/push_random_data", {"idfo_id": idfo[name]})
            else:
                call("/push_user_input_data", {"user_input": json.dumps({"idfo_id": idfo[name], "data": value})})
            _say(text)
            time.sleep(wait)
    except Exception as e:
        _say(f"Simulation 示範中斷：{type(e).__name__}")
    finally:
        try:
            for dfo in toggled:
                call("/toggle_execution_mode", {"idfo_id": dfo})
            call("/turn_off_simulation", {"p_id": P})
            call("/restart_project", {"p_id": P})
            if client().ensure_on():
                _say("專案原本被停止，已重新開啟")
            _say("關閉 Simulation，真實資料恢復（Bulb 回到原本顏色）")
        except Exception as e:
            _say(f"還原失敗，請到 IoTtalk GUI 關閉 Simulation：{type(e).__name__}")
        time.sleep(5)                                  # last simulated values drain
        _flag(False)
        _c["topo_t"] = 0
        demo["running"] = False
