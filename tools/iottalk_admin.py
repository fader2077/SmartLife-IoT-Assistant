"""IoTtalk project changes through the same classgui calls the GUI makes
(login with the project password kept on this PC, see iottalk_rebind).

Used once for the 2026-12-01 additions (each step skips what exists):
  Join 38  M2 CO2_314833008 --variant--> IDF function airjump_314833008
           -> WeatherReceiver message-o-314833008-v2
  Join 39  Remote_control Knob1 + Knob2 + Switch1 -> join function
           remote_314833008 -> WeatherReceiver message-o-314833008-v2
Run: py tools\\iottalk_admin.py [status|functions|remote|join38|join39]
After a change: py iottalk_snapshot.py --save (new project baseline).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import iottalk_rebind as rb
import remote

P = rb.P_ID
CO2_DFO, MSG_DFO, X1 = 10145, 10150, 11        # M2 CO2 IDF, WeatherReceiver ODF, ODF function x1
REMOTE_DM, REMOTE_IDF = "Remote_control", ["Knob1", "Knob2", "Switch1"]
REMOTE_NAME = "remotecontrol314833008"


def client():
    c = rb.Client(timeout=20)
    if not c.login(rb.password() or ""):
        raise SystemExit("IoTtalk 專案登入失敗")
    return c


def post_json(c, path, key, obj):
    r = c.post(path, {key: json.dumps(obj)})
    try:
        return r.json()
    except ValueError:
        return r.text


def joins(c):
    return {name: (na, idx) for na, name, idx in c.reload()["join"]}


def remote_object(c):
    for o in c.reload()["in_device"]:
        if o["p_dm_name"][0] in (REMOTE_DM, REMOTE_NAME) or \
                [rb.feature(f[0]) for f in o["p_idf_list"]] == REMOTE_IDF:
            return o
    return None


def save_fn(c, name, dfo_id, code):
    """New function (fnvt_idx 0). dfo_id 0 = join function."""
    info = {"fn_name": name, "fnvt_idx": "0", "code": code, "df_id": str(dfo_id),
            "is_switch": 0, "ver_enable": None, "non_df_argument": ""}
    r = post_json(c, "/save_function_info", "fn_info", info)
    print("save_function_info", name, r)
    # the GUI's "Save": turn the draft into a dated version (drafts are not selectable)
    print("save_a_temp_function", c.post("/save_a_temp_function", {"fnvt_idx": r["fnvt_idx"]}).text)
    if dfo_id:
        print("move_in", post_json(c, "/move_in_df_function_list", "fn_info",
                                   {"fn_id": int(r["fn_id"]), "dfo_id": int(dfo_id)}))
    return int(r["fn_id"])


def find_fn(c, name, dfo_id=0):
    """fn_id of an existing function by name (join list, or the IDF's list)."""
    if dfo_id:
        r = c.post("/get_dfo_function_list", {"dfo_id": dfo_id}).json()
        for n, i, *_ in r["quick_list"]:          # functions attached to this IDF
            if n == name:
                return i
        return None
    na = next(iter(joins(c).values()))[0]
    s = post_json(c, "/get_stage1_info", "stage1_info",
                  {"id_list": {"na_id": na, "odfo_id": str(MSG_DFO)}, "p_id": P})
    for n, i, _ in s["join_function"]:
        if n == name:
            return i
    return None


def connect(c, name, idx, idfo, odfo):
    r = post_json(c, "/save_connection_line", "setting_info",
                  {"connect_info": [name, idx, str(idfo), str(odfo)], "p_id": P})
    print("save_connection_line", name, r)
    return int(r["na_id"])


def configure(c, name, na, idfos, types, idf_fns, join_fn, order):
    info = {"join_name": name, "na_id": str(na), "all_idfo_id": [str(i) for i in idfos],
            "all_idf_info": types, "all_idf_fn_id": [str(f) for f in idf_fns],
            "odfo_id": str(MSG_DFO), "odf_info": [str(X1)],
            "join_fn_id": None if join_fn is None else str(join_fn), "join_index": order}
    r = c.post("/save_connection_configuration",
               {"function_setting": json.dumps({"setting_list": info, "p_id": P})})
    print("save_connection_configuration", name, r.status_code)


def stage(c, na):
    s = post_json(c, "/get_stage1_info", "stage1_info",
                  {"id_list": {"na_id": na, "odfo_id": str(MSG_DFO)}, "p_id": P})
    return {k: s[k] for k in ("all_idf_name", "all_idf_info", "all_idf_fn_id", "odf_info",
                              "join_fn_id", "join_index")}


def main(step):
    c = client()
    J = joins(c)
    if step == "status":
        print(sorted(J.items(), key=lambda kv: kv[1][1])[-4:])
        o = remote_object(c)
        print("remote object:", o and (o["in_do_id"], o["p_dm_name"], o["p_idf_list"]))
        for j in ("Join 38", "Join 39"):
            if j in J:
                print(j, stage(c, J[j][0]))
    elif step == "functions":
        if not find_fn(c, "remote_314833008"):
            save_fn(c, "remote_314833008", 0, remote.REMOTE_FN)
        if not find_fn(c, "airjump_314833008", CO2_DFO):
            save_fn(c, "airjump_314833008", CO2_DFO, remote.AIRJUMP_FN)
        print("remote fn", find_fn(c, "remote_314833008"),
              "airjump fn", find_fn(c, "airjump_314833008", CO2_DFO))
        for fid in filter(None, (find_fn(c, "remote_314833008"), find_fn(c, "airjump_314833008", CO2_DFO))):
            print(fid, c.post("/get_function_info", {"fn_id": fid}).json().get("version"))
    elif step == "remote":
        if remote_object(c):
            print("already there")
            return
        r = post_json(c, "/create_device_object", "dm_info",
                      {"p_id": P, "dm_name": REMOTE_DM, "idf_list": REMOTE_IDF, "odf_list": []})
        print("create_device_object", r)
    elif step == "bind":
        o = remote_object(c)
        feats = [f[0] for f in o["p_idf_list"]]
        cands = c.candidates(o["in_do_id"], feats)
        print("candidates", cands)
        for d in cands:
            if d[0] == REMOTE_NAME:
                c.bind(o["in_do_id"], d[0], d[2])   # [name, in-use flag, d_id]
                print("bound", d)
    elif step == "join38":
        if "Join 38" in J:
            print("Join 38 exists", stage(c, J["Join 38"][0]))
            return
        fid = find_fn(c, "airjump_314833008", CO2_DFO)
        idx = max(i for _, i in J.values()) + 1
        na = connect(c, "Join 38", idx, CO2_DFO, MSG_DFO)
        configure(c, "Join 38", na, [CO2_DFO], [["variant"]], [fid], None, [])
        c.post("/restart_project", {"p_id": P})
        print(stage(c, na))
    elif step == "join39":
        if "Join 39" in J:
            print("Join 39 exists", stage(c, J["Join 39"][0]))
            return
        o = remote_object(c)
        dfos = {rb.feature(f[0]): f[1] for f in o["p_idf_list"]}
        ids = [dfos[f] for f in REMOTE_IDF]
        idx = max(i for _, i in J.values()) + 1
        na = connect(c, "Join 39", idx, ids[0], MSG_DFO)
        for dfo in ids[1:]:
            c.post("/save_circle_connect_setting", {"circle_connect_info": json.dumps(
                {"connect_info": [str(idx), str(na), str(dfo)], "p_id": P})})
        configure(c, "Join 39", na, ids, [["sample"]] * 3, [-1] * 3,
                  find_fn(c, "remote_314833008"), [1, 2, 3])
        c.post("/restart_project", {"p_id": P})
        print(stage(c, na))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "status")
