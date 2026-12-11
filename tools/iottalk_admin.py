"""IoTtalk project changes through the same classgui calls the GUI makes
(login with the project password kept on this PC, see iottalk_rebind).

Used once for the 2026-12-01 additions (each step skips what exists):
  Join 38  M2 CO2_314833008 --variant--> IDF function airjump_314833008
           -> WeatherReceiver message-o-314833008-v2
  Join 39  Remote_control Knob1 + Knob2 + Switch1 -> join function
           remote_314833008 -> WeatherReceiver message-o-314833008-v2
And for the 2026-12-08 cross-group device SmartLifeLink_314833008 (`link`):
  DFs + DM (DF Management calls), project block bound to smartlifelink314833008,
  self-test Join 40 FocusMode-I -> PeerValue-O and Join 41 LifeEvent-I ->
  PeerMessage-O (peerlink marks our own events as loopback, no Discord).
Run: py tools\\iottalk_admin.py [status|functions|remote|join38|join39|link]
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


def configure(c, name, na, idfos, types, idf_fns, join_fn, order, odfo=MSG_DFO):
    info = {"join_name": name, "na_id": str(na), "all_idfo_id": [str(i) for i in idfos],
            "all_idf_info": types, "all_idf_fn_id": [str(f) for f in idf_fns],
            "odfo_id": str(odfo), "odf_info": [str(X1)],
            "join_fn_id": None if join_fn is None else str(join_fn), "join_index": order}
    r = c.post("/save_connection_configuration",
               {"function_setting": json.dumps({"setting_list": info, "p_id": P})})
    print("save_connection_configuration", name, r.status_code)


def stage(c, na):
    s = post_json(c, "/get_stage1_info", "stage1_info",
                  {"id_list": {"na_id": na, "odfo_id": str(MSG_DFO)}, "p_id": P})
    return {k: s[k] for k in ("all_idf_name", "all_idf_info", "all_idf_fn_id", "odf_info",
                              "join_fn_id", "join_index")}


LINK_DM, LINK_NAME = "SmartLifeLink_314833008", "smartlifelink314833008"
# (name, input/output, type, min, max, comment): public, documented in docs/INTERFACE.md
LINK_DF = [
    ("FocusMode-I_314833008", "input", "int", 0, 2, "SmartLife public: 0 idle, 1 study, 2 break"),
    ("Comfort-I_314833008", "input", "int", 0, 100, "SmartLife public: room comfort 0-100 (M2)"),
    ("LifeEvent-I_314833008", "input", "string", 0, 0, "SmartLife public: STUDY/BREAK/IDLE/AWAY/BACK/POSTURE"),
    ("PeerMessage-O_314833008", "output", "string", 0, 0, "SmartLife public: text from another group -> Discord"),
    ("PeerValue-O_314833008", "output", "float", 0, 0, "SmartLife public: number from another group"),
]


def link(c):
    """Create the public DFs + DM (DF Management calls, no project login),
    put the device in the project, bind it, add the self-test Joins."""
    import requests
    g = requests.Session()
    h = {"X-Requested-With": "XMLHttpRequest"}
    ids = {}
    for name, kind, typ, lo, hi, note in LINK_DF:
        if g.post(rb.GUI + "/check_device_feature_name_is_exist", data={"df_name": name}, headers=h).text != "1":
            g.post(rb.GUI + "/save_device_feature", headers=h, data={"feature_info": json.dumps(
                {"df_name": name, "df_comment": note, "df_category": "Other", "df_type": "IDF" if kind == "input" else "ODF",
                 "type": [typ], "min": [str(lo)], "max": [str(hi)], "unit": [1]})})
        ids[name] = g.post(rb.GUI + "/get_feature_info", data={"feature_name": name}, headers=h).json()["df_id"]
    print("DF ids", ids)
    if g.post(rb.GUI + "/check_device_model_name_is_exist", data={"dm_name": LINK_DM}, headers=h).text != "1":
        r = g.post(rb.GUI + "/save_device_model", headers=h, data={"feature_list": json.dumps(
            {"idf_list": [[n, ids[n]] for n, k, *_ in LINK_DF if k == "input"],
             "odf_list": [[n, ids[n]] for n, k, *_ in LINK_DF if k == "output"],
             "dm_name": LINK_DM, "dm_id": "0", "dm_type": "other"})})
        print("save_device_model", r.text)
    print("DM", g.post(rb.GUI + "/get_model_feature", data={"dm_name": LINK_DM}, headers=h).text)
    if len(sys.argv) > 2 and sys.argv[2] == "dfonly":
        return

    def objects():
        R = c.reload()
        mine = lambda o: o["p_dm_name"][0] in (LINK_DM, LINK_NAME)
        return (next((o for o in R["in_device"] if mine(o)), None),
                next((o for o in R["out_device"] if mine(o)), None))
    i, o = objects()
    if not i:
        print("create_device_object", post_json(c, "/create_device_object", "dm_info",
              {"p_id": P, "dm_name": LINK_DM,
               "idf_list": [n for n, k, *_ in LINK_DF if k == "input"],
               "odf_list": [n for n, k, *_ in LINK_DF if k == "output"]}))
        i, o = objects()
    for obj, key, lst in ((i, "in_do_id", "p_idf_list"), (o, "out_do_id", "p_odf_list")):
        if obj["p_dm_name"][0] != LINK_NAME:                  # not bound yet
            feats = [rb.feature(f[0]) for f in obj[lst]]
            d = [x for x in c.candidates(obj[key], feats) if x[0] == LINK_NAME]
            print("candidates match", d)
            if len(d) == 1:
                c.bind(obj[key], d[0][0], d[0][2])
    i, o = objects()
    idfo = {rb.feature(f[0]): f[1] for f in i["p_idf_list"]}
    odfo = {rb.feature(f[0]): f[1] for f in o["p_odf_list"]}
    J = joins(c)
    for jn, a, b in (("Join 40", "FocusMode-I_314833008", "PeerValue-O_314833008"),
                     ("Join 41", "LifeEvent-I_314833008", "PeerMessage-O_314833008")):
        if jn in J:
            print(jn, "exists")
            continue
        na = connect(c, jn, max(x for _, x in J.values()) + 1, idfo[a], odfo[b])
        configure(c, jn, na, [idfo[a]], [["sample"]], [-1], None, [], odfo=odfo[b])
        J = joins(c)
    c.restart()
    print("objects", i["p_dm_name"], o["p_dm_name"])


# 2026-12-11: the station moved to its own DM (the HW10 DM is in use elsewhere
# and IoTtalk will not change a DM in use); hsinchu() now builds Joins 42-45 on it
OLD_DM, OLD_NAME = "HsinchuWeather_314833008", "HsinchuWS_314833008"
HC_DM, HC_NAME = "CWAStation_314833008", "cwastation314833008"
# WeatherStation_314833008 (dm 356) is left unused: a DM that was ever registered cannot change
M2_IDF_FN = 979          # IDF function of Joins 5-7: "{}: {}".format(idf_df_name_, x)
HC_IDF = ["HC_Temperature_314833008", "HC_Humidity_314833008", "HC_Weather_314833008"]


def hsinchu(c):
    """2026-12-09: the HW10 cyber weather station (Hsinchu, CWA 46757) in this
    project, and Join 42 = M2 CO2 + station temperature, humidity, weather ->
    join function window_314833008 -> WeatherReceiver message-o (info.py)."""
    import info

    def obj():
        return next((o for o in c.reload()["in_device"]
                     if o["p_dm_name"][0] in (HC_DM, HC_NAME)), None)
    o = obj()
    if not o:
        print("create_device_object", post_json(c, "/create_device_object", "dm_info",
              {"p_id": P, "dm_name": HC_DM, "idf_list": HC_IDF, "odf_list": []}))
        o = obj()
    if o["p_dm_name"][0] != HC_NAME:
        d = [x for x in c.candidates(o["in_do_id"], [rb.feature(f[0]) for f in o["p_idf_list"]]) if x[0] == HC_NAME]
        print("candidates match", d)
        if len(d) == 1:
            c.bind(o["in_do_id"], d[0][0], d[0][2])
    o = obj()
    dfo = {rb.feature(f[0]): f[1] for f in o["p_idf_list"]}
    fid = find_fn(c, "windowadvice_314833008") or save_fn(c, "windowadvice_314833008", 0, info.WINDOW_FN)
    J = joins(c)
    # Joins 43-45: each station value also reaches WeatherReceiver on its own,
    # formatted by the same IDF function as M2's Joins 5-7 ("<DF name>: <value>").
    for jn, f in zip(("Join 43", "Join 44", "Join 45"), HC_IDF):
        if jn in J:
            continue
        print("move_in", post_json(c, "/move_in_df_function_list", "fn_info",
                                   {"fn_id": M2_IDF_FN, "dfo_id": int(dfo[f])}))
        na = connect(c, jn, max(i for _, i in J.values()) + 1, dfo[f], MSG_DFO)
        configure(c, jn, na, [dfo[f]], [["sample"]], [M2_IDF_FN], None, [])
        J = joins(c)
        print(jn, stage(c, na))
    if "Join 42" in J:
        print("Join 42 exists", stage(c, J["Join 42"][0]))
        c.restart()
        return
    ids = [CO2_DFO] + [dfo[f] for f in HC_IDF]
    idx = max(i for _, i in J.values()) + 1
    na = connect(c, "Join 42", idx, ids[0], MSG_DFO)
    for d in ids[1:]:
        c.post("/save_circle_connect_setting", {"circle_connect_info": json.dumps(
            {"connect_info": [str(idx), str(na), str(d)], "p_id": P})})
    configure(c, "Join 42", na, ids, [["sample"]] * 4, [-1] * 4, fid, [1, 2, 3, 4])
    c.restart()
    print("bound", o["p_dm_name"], stage(c, na))


TB_CMD, TB_NOTIFY = 10151, 10152     # TimerBridge TimerCommand-I / TimerNotify-O dfo
ST_DF = [
    ("StationSelect-O_314833008", "output", "string", "Weather station choice (name or CWA ID) from TimerBridge"),
    ("StationResult-I_314833008", "input", "string", "Weather station switch result -> TimerNotify-O"),
    ("HC_Station_314833008", "input", "string", "Name and CWA ID of the station the HC_* values are from"),
    ("HC_Compare_314833008", "input", "string", "JSON: chosen + up to 3 compared stations, now and last 24 h"),
]
WS_IDF = HC_IDF + ["HC_Station_314833008", "StationResult-I_314833008", "HC_Compare_314833008"]
WS_JOINS = ["Join %d" % n for n in range(42, 51)]
WS_ALL = ["HC_AtPressure_314833008", "HC_WindSpeed_314833008", "HC_WindDir_314833008",
          "HC_Rain_314833008", "HC_Sunlight_314833008"] + WS_IDF


def station(c):
    """2026-12-11: switchable outdoor station on DM WeatherStation_314833008.
    Replaces the HW10 block (its Joins 42-45 are rebuilt on the new block), then
      Join 46 TimerCommand-I -> StationSelect-O  (Discord / Dashboard choice)
      Join 47 StationResult-I -> TimerNotify-O   (result back to Discord)
      Join 48 HC_Station -> WeatherReceiver message-o (IDF fn 979, like 43-45).
    The DA (hsinchuws314833008 folder, device weatherstation314833008) must be
    running for the bind step; each step skips what exists."""
    import requests
    g = requests.Session()
    h = {"X-Requested-With": "XMLHttpRequest"}
    fid = lambda n: g.post(rb.GUI + "/get_feature_info", data={"feature_name": n}, headers=h).json()["df_id"]
    for name, kind, typ, note in ST_DF:
        if g.post(rb.GUI + "/check_device_feature_name_is_exist", data={"df_name": name}, headers=h).text != "1":
            g.post(rb.GUI + "/save_device_feature", headers=h, data={"feature_info": json.dumps(
                {"df_name": name, "df_comment": note, "df_category": "Other", "df_type": "IDF" if kind == "input" else "ODF",
                 "type": [typ], "min": ["0"], "max": ["0"], "unit": [1]})})
    ids = {n: fid(n) for n in WS_ALL + ["StationSelect-O_314833008"]}
    exists = g.post(rb.GUI + "/check_device_model_name_is_exist", data={"dm_name": HC_DM}, headers=h).text == "1"
    have = set()
    if exists:
        m = g.post(rb.GUI + "/get_model_feature", data={"dm_name": HC_DM}, headers=h).json()
        have = {n for n, *_ in m["idf"] + m["odf"]}
    if not exists or have != set(ids):
        if exists:      # IoTtalk will not change a DM in use: take our block out first
            R = c.reload()
            blk = next((o for o in R["in_device"] if o["p_dm_name"][0] in (HC_DM, HC_NAME)), None)  # usually refused anyway
            if blk:
                J = joins(c)
                for jn in WS_JOINS:
                    if jn in J:
                        print("delete", jn, c.post("/delete_connection_line", {"na_id": J[jn][0]}).status_code)
                print("delete block", c.post("/delete_device_object", {"recycle_info": json.dumps(
                    {"do_id": blk["in_do_id"], "p_id": P})}).status_code)
        r = g.post(rb.GUI + "/save_device_model", headers=h, data={"feature_list": json.dumps(
            {"idf_list": [[n, ids[n]] for n in WS_ALL], "odf_list": [["StationSelect-O_314833008", ids["StationSelect-O_314833008"]]],
             "dm_name": HC_DM, "dm_id": str(m["model_id"]) if exists else "0", "dm_type": "other"})})
        print("save_device_model", r.text)
    print("DM", g.post(rb.GUI + "/get_model_feature", data={"dm_name": HC_DM}, headers=h).text[:300])
    if len(sys.argv) > 2 and sys.argv[2] == "dm":
        return

    R = c.reload()
    old = next((o for o in R["in_device"] if o["p_dm_name"][0] in (OLD_DM, OLD_NAME)), None)
    if old:
        J = joins(c)
        for jn in WS_JOINS:
            if jn in J:
                print("delete", jn, c.post("/delete_connection_line", {"na_id": J[jn][0]}).status_code)
        print("delete old block", c.post("/delete_device_object", {"recycle_info": json.dumps(
            {"do_id": old["in_do_id"], "p_id": P})}).status_code)

    def objs():
        R = c.reload()
        mine = lambda o: o["p_dm_name"][0] in (HC_DM, HC_NAME)
        return (next((o for o in R["in_device"] if mine(o)), None),
                next((o for o in R["out_device"] if mine(o)), None))
    i, o = objs()
    if not i:
        print("create_device_object", post_json(c, "/create_device_object", "dm_info",
              {"p_id": P, "dm_name": HC_DM, "idf_list": WS_IDF, "odf_list": ["StationSelect-O_314833008"]}))
        i, o = objs()
    for obj, key, lst in ((i, "in_do_id", "p_idf_list"), (o, "out_do_id", "p_odf_list")):
        if obj["p_dm_name"][0] != HC_NAME:
            d = [x for x in c.candidates(obj[key], [rb.feature(f[0]) for f in obj[lst]]) if x[0] == HC_NAME]
            print("candidates match", d)
            if len(d) == 1:
                c.bind(obj[key], d[0][0], d[0][2])
    i, o = objs()
    if i["p_dm_name"][0] != HC_NAME:
        raise SystemExit("not bound: start the station DA (py DAI.py in hsinchuws314833008) and run again")
    hsinchu(c)                                   # Joins 42-45 on the new block
    i, o = objs()
    idfo = {rb.feature(f[0]): f[1] for f in i["p_idf_list"]}
    odfo = {rb.feature(f[0]): f[1] for f in o["p_odf_list"]}
    J = joins(c)
    for jn, a, b, fn in (("Join 46", TB_CMD, odfo["StationSelect-O_314833008"], -1),
                         ("Join 47", idfo["StationResult-I_314833008"], TB_NOTIFY, -1),
                         ("Join 48", idfo["HC_Station_314833008"], MSG_DFO, M2_IDF_FN),
                         ("Join 50", idfo["HC_Compare_314833008"], MSG_DFO, M2_IDF_FN)):
        if jn in J:
            print(jn, "exists")
            continue
        if fn != -1:
            print("move_in", post_json(c, "/move_in_df_function_list", "fn_info", {"fn_id": fn, "dfo_id": int(a)}))
        na = connect(c, jn, max(x for _, x in J.values()) + 1, a, b)
        configure(c, jn, na, [a], [["sample"]], [fn], None, [], odfo=b)
        J = joins(c)
    if "Join 49" not in J:      # outdoor temperature in variant mode -> sudden change
        import info
        t = idfo["HC_Temperature_314833008"]
        fid = find_fn(c, "tempjump_314833008", t) or save_fn(c, "tempjump_314833008", t, info.TEMPJUMP_FN)
        na = connect(c, "Join 49", max(x for _, x in J.values()) + 1, t, MSG_DFO)
        configure(c, "Join 49", na, [t], [["variant"]], [fid], None, [])
        J = joins(c)
        print("Join 49", stage(c, na))
    c.restart()
    print("joins", sorted(((n, x) for n, (_, x) in J.items()), key=lambda t: t[1])[-10:])


PW_DM, PW_NAME = "PowerMeter_314833008", "powermeter314833008"
PW_DF = [
    ("PCPower-I_314833008", "input", "float", "PC watts at the wall (GPU measured + CPU estimate + rest) / PSU"),
    ("PowerPrice-I_314833008", "input", "float", "Electricity price NTD per kWh (Taipower tier or fixed)"),
    ("PowerResult-I_314833008", "input", "string", "PowerMeter reply -> TimerNotify-O"),
    ("PowerRequest-O_314833008", "output", "string", "PowerMeter command from TimerBridge (status / price / limit)"),
]


def power(c):
    """2026-12-11 PowerMeter: DFs + DM, block bound to powermeter314833008, and
      Join 51 TimerCommand-I -> PowerRequest-O     Join 52 PowerResult-I -> TimerNotify-O
      Join 53 PCPower-I + PowerPrice-I -> join function powercost_314833008 -> message-o
      Join 54 PCPower-I (variant) -> IDF function powerjump_314833008 -> message-o
    `power dm` stops after the DM (start the DA, then run `power` again to bind)."""
    import requests
    import power as pw
    g = requests.Session()
    h = {"X-Requested-With": "XMLHttpRequest"}
    ids = {}
    for name, kind, typ, note in PW_DF:
        if g.post(rb.GUI + "/check_device_feature_name_is_exist", data={"df_name": name}, headers=h).text != "1":
            g.post(rb.GUI + "/save_device_feature", headers=h, data={"feature_info": json.dumps(
                {"df_name": name, "df_comment": note, "df_category": "Other", "df_type": "IDF" if kind == "input" else "ODF",
                 "type": [typ], "min": ["0"], "max": ["0"], "unit": [1]})})
        ids[name] = g.post(rb.GUI + "/get_feature_info", data={"feature_name": name}, headers=h).json()["df_id"]
    print("DF ids", ids)
    ins = [n for n, k, *_ in PW_DF if k == "input"]
    outs = [n for n, k, *_ in PW_DF if k == "output"]
    if g.post(rb.GUI + "/check_device_model_name_is_exist", data={"dm_name": PW_DM}, headers=h).text != "1":
        r = g.post(rb.GUI + "/save_device_model", headers=h, data={"feature_list": json.dumps(
            {"idf_list": [[n, ids[n]] for n in ins], "odf_list": [[n, ids[n]] for n in outs],
             "dm_name": PW_DM, "dm_id": "0", "dm_type": "other"})})
        print("save_device_model", r.text)
    print("DM", g.post(rb.GUI + "/get_model_feature", data={"dm_name": PW_DM}, headers=h).text[:300])
    if len(sys.argv) > 2 and sys.argv[2] == "dm":
        return

    def objs():
        R = c.reload()
        mine = lambda o: o["p_dm_name"][0] in (PW_DM, PW_NAME)
        return (next((o for o in R["in_device"] if mine(o)), None),
                next((o for o in R["out_device"] if mine(o)), None))
    i, o = objs()
    if not i:
        print("create_device_object", post_json(c, "/create_device_object", "dm_info",
              {"p_id": P, "dm_name": PW_DM, "idf_list": ins, "odf_list": outs}))
        i, o = objs()
    for obj, key, lst in ((i, "in_do_id", "p_idf_list"), (o, "out_do_id", "p_odf_list")):
        if obj["p_dm_name"][0] != PW_NAME:
            d = [x for x in c.candidates(obj[key], [rb.feature(f[0]) for f in obj[lst]]) if x[0] == PW_NAME]
            print("candidates match", d)
            if len(d) == 1:
                c.bind(obj[key], d[0][0], d[0][2])
    i, o = objs()
    if i["p_dm_name"][0] != PW_NAME:
        raise SystemExit("not bound: start the PowerMeter DA (py DAI.py in powermeter314833008) and run again")
    idfo = {rb.feature(f[0]): f[1] for f in i["p_idf_list"]}
    odfo = {rb.feature(f[0]): f[1] for f in o["p_odf_list"]}
    J = joins(c)
    for jn, a, b in (("Join 51", TB_CMD, odfo["PowerRequest-O_314833008"]),
                     ("Join 52", idfo["PowerResult-I_314833008"], TB_NOTIFY)):
        if jn not in J:
            na = connect(c, jn, max(x for _, x in J.values()) + 1, a, b)
            configure(c, jn, na, [a], [["sample"]], [-1], None, [], odfo=b)
            J = joins(c)
    w, p = idfo["PCPower-I_314833008"], idfo["PowerPrice-I_314833008"]
    if "Join 53" not in J:
        fid = find_fn(c, "powercost_314833008") or save_fn(c, "powercost_314833008", 0, pw.POWERCOST_FN)
        idx = max(x for _, x in J.values()) + 1
        na = connect(c, "Join 53", idx, w, MSG_DFO)
        c.post("/save_circle_connect_setting", {"circle_connect_info": json.dumps(
            {"connect_info": [str(idx), str(na), str(p)], "p_id": P})})
        configure(c, "Join 53", na, [w, p], [["sample"]] * 2, [-1] * 2, fid, [1, 2])
        J = joins(c)
        print("Join 53", stage(c, na))
    if "Join 54" not in J:
        fid = find_fn(c, "powerjump_314833008", w) or save_fn(c, "powerjump_314833008", w, pw.POWERJUMP_FN)
        na = connect(c, "Join 54", max(x for _, x in J.values()) + 1, w, MSG_DFO)
        configure(c, "Join 54", na, [w], [["variant"]], [fid], None, [])
        J = joins(c)
        print("Join 54", stage(c, na))
    c.restart()
    print("joins", sorted(((n, x) for n, (_, x) in J.items()), key=lambda t: t[1])[-6:])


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
    elif step == "link":
        link(c)
    elif step == "hsinchu":
        hsinchu(c)
    elif step == "station":
        station(c)
    elif step == "power":
        power(c)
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
