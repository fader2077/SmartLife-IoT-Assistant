"""IoTtalk live view + Simulation demo, offline (fake classgui client).
Run: py tests\\test_iottalk_live.py
"""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer as st
st.DATA = Path(tempfile.mkdtemp())
import iottalk_live as il
il.SIM_FLAG = st.DATA / "iottalk_sim.json"


class Resp:
    def __init__(self, v):
        self.v = v
        self.text = v if isinstance(v, str) else json.dumps(v)

    def json(self):
        return self.v if not isinstance(self.v, str) else json.loads(self.v)


class Fake:
    def __init__(self):
        self.calls, self.mode, self.sim = [], {}, False

    def ensure_on(self):
        return False

    def post(self, path, data):
        self.calls.append((path, data))
        if path == "/reload_data":
            return Resp({"in_device": [
                {"p_idf_list": [["DiscordColor-I_314833008", 1, ""]], "p_dm_name": ["discordbridge314833008", 9, False], "in_do_id": 11},
                {"p_idf_list": [["DiscordColor-I_314833008", 2, ""], ["RainProb-I_314833008", 3, ""]],
                 "p_dm_name": ["SimPanel_314833008", None, 1], "in_do_id": 12}],
                "out_device": [{"p_odf_list": [["Color-O", 5, ""]], "p_dm_name": ["b9bb.Bulb", 8, False], "out_do_id": 13}],
                "join": [[100, "Join 32", 31], [99, "Join 2", 1]]})
        if path == "/get_monitor_info":
            return Resp({"idf_info": [["x", 1 if data["na_id"] == 99 else 2]], "odf_info": [["Color-O", 5]], "is_multiple_join": False})
        if path in ("/get_sim_status", "/get_project_status"):
            return Resp("Stop" if path == "/get_project_status" or self.sim else "Exec")
        if path == "/get_substage_list":
            return Resp({"idf": ["Input"], "odf": ["Function"]})
        if path == "/pull_monitored_data":
            return Resp({"in": [["t", "1"]], "join": [], "out": [["t", "255", "0", "0"]]})
        if path == "/get_simulator_mode":
            return Resp({"is_sim": True, "execution_mode": self.mode.get(data["dfo_id"], "Continue")})
        if path == "/toggle_execution_mode":
            d = data["idfo_id"]
            self.mode[d] = "Step" if self.mode.get(d, "Continue") == "Continue" else "Continue"
        if path == "/turn_on_simulation":
            self.sim = True
            assert il.sim_active(), "flag must be set before Simulation starts"
        if path == "/turn_off_simulation":
            self.sim = False
        return Resp("")


f = Fake()
il._c["client"] = f
il.client = lambda: il._c["client"]                # never log in to the real server
il.time.sleep = lambda s: None                     # no waiting in tests

t = il.topology()
assert [j["name"] for j in t["joins"]] == ["Join 2", "Join 32"]          # numeric order
assert t["project_on"] is True and t["simulation"] is False
assert [d["bound"] for d in t["devices"]] == [True, False, True]
live = il.live()
assert live["Join 2"]["out"] == ["t", "255", "0", "0"] and "Join 32" in live

il._run_demo(0)
paths = [p for p, _ in f.calls]
on, off = paths.index("/turn_on_simulation"), paths.index("/turn_off_simulation")
assert on < paths.index("/push_random_data") < paths.index("/push_user_input_data") < off
pushed = [d for p, d in f.calls if p == "/push_user_input_data"]
assert json.loads(pushed[0]["user_input"]) == {"idfo_id": 3, "data": "80"}       # SimPanel RainProb only
assert all(d["idfo_id"] in (2,) for p, d in f.calls if p == "/push_random_data")  # SimPanel colour, never the real bridge
toggles = [d["idfo_id"] for p, d in f.calls if p == "/toggle_execution_mode"]
assert sorted(toggles) == [2, 2, 3, 3] and f.mode == {2: "Continue", 3: "Continue"}   # only unbound, restored
assert not f.sim and not il.sim_active() and il.demo["running"] is False
assert any("關閉 Simulation" in x for _, x in il.demo["log"])

# a failure mid-way still restores and turns Simulation off
f2 = Fake()
il._c.update(client=f2, topo=None, topo_t=0)
orig = f2.post
f2.post = lambda p, d: (_ for _ in ()).throw(RuntimeError("boom")) if p == "/push_random_data" else orig(p, d)
il._run_demo(0)
assert not f2.sim and f2.mode == {2: "Continue", 3: "Continue"} and not il.sim_active()
assert any("中斷" in x for _, x in il.demo["log"])
print("PASS test_iottalk_live")
