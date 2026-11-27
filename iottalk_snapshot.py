"""IoTtalk project as code: snapshot, baseline in Git, drift detection.

class.iottalk.tw resets every day at 05:00 and has dropped bindings and
stopped the project before. This reads the whole SmartLife_314833008 setup
with the same classgui calls the GUI makes and compares it to a baseline
kept in the repository (iottalk/project_baseline.json):

  device objects (model, features)       joins (IDFs, ODF, sample /
  join function code + argument order    normalisation settings,
  IDF function code per input            ODF mapping)

Bound device names (Bulb gets a new one when its page reloads) and object
ids (they change when an object is re-added) are not compared.

  py iottalk_snapshot.py            compare with the baseline, print drift
  py iottalk_snapshot.py --save     store the current setup as the baseline

The watchdog runs check() once a day after the 05:00 reset and posts the
result to Discord; the Dashboard IoTtalk tab shows the latest result.
"""
import hashlib
import re
import json
import sys
import time
from pathlib import Path

import smart_timer as st

BASELINE = st.BASE / "iottalk" / "project_baseline.json"
LAST = st.DATA / "iottalk_drift.json"          # latest check (Dashboard)


def _fn(c, fn_id, cache):
    """Function code by id -> {"sha": first 12 hex of sha256, "code": source}."""
    if fn_id in (None, -1, "-1", "", 0, "0"):
        return None
    if fn_id not in cache:
        code = c.post("/get_function_info", {"fn_id": fn_id}).json().get("code", "")
        cache[fn_id] = {"sha": hashlib.sha256(code.encode()).hexdigest()[:12], "code": code}
    return cache[fn_id]


def snapshot(c=None):
    import iottalk_rebind as rb
    if c is None:
        c = rb.Client()
        if not c.login(rb.password() or ""):
            raise RuntimeError("IoTtalk 專案登入失敗")
    P = rb.P_ID
    d = c.reload()
    names = {}                                           # feature object id -> "Model.Feature"
    devices = {}
    for side, feats, key in (("in", "p_idf_list", "in_do_id"), ("out", "p_odf_list", "out_do_id")):
        for o in d[f"{side}_device"]:
            # bound platform devices show "b9bb.Bulb" (new prefix every page load): compare as "Bulb"
            model = re.sub(r"^[0-9a-z]{4}\.(?=\w+$)", "", o["p_dm_name"][0])
            fs = sorted(rb.feature(f[0]) for f in o[feats])
            devices.setdefault(model, {})[side] = fs
            for f in o[feats]:
                names[f[1]] = f"{model}.{rb.feature(f[0])}"
    cache, joins = {}, {}
    for na, jname, _idx in d["join"]:
        m = c.post("/get_monitor_info", {"na_id": na}).json()
        odf = [x[1] for x in m.get("odf_info", [])]
        j = {"odf": sorted(names.get(o, str(o)) for o in odf), "inputs": {}}
        for o in odf[:1]:
            s = c.post("/get_stage1_info", {"stage1_info": json.dumps(
                {"id_list": {"na_id": na, "odfo_id": o}, "p_id": P})}).json()
            idx = s.get("join_index") or []
            for k, (iid, info) in enumerate(zip(s["all_idfo_id"], s.get("all_idf_info") or [])):
                fns = s.get("all_idf_fn_id") or []
                j["inputs"][names.get(iid, str(iid))] = {
                    "arg": idx[k] if k < len(idx) else None,
                    "info": info,
                    "fn": _fn(c, fns[k] if k < len(fns) else None, cache)}
            j["join_fn"] = _fn(c, s.get("join_fn_id"), cache)
            j["odf_info"] = s.get("odf_info")
        joins[jname] = j
    return {"taken": time.time(), "project": rb.P_ID, "devices": devices, "joins": joins}


def diff(base, now):
    """Human-readable differences (Traditional Chinese), most important first."""
    out = []
    bj, nj = base.get("joins", {}), now.get("joins", {})
    num = lambda k: int(k.split()[-1]) if k.split()[-1].isdigit() else 0
    for k in sorted(set(bj) - set(nj), key=num):
        out.append(f"❌ {k} 不見了（{'、'.join(bj[k]['inputs'])} → {'、'.join(bj[k]['odf'])}）")
    for k in sorted(set(nj) - set(bj), key=num):
        out.append(f"➕ 新增 {k}（{'、'.join(nj[k]['inputs'])} → {'、'.join(nj[k]['odf'])}）")
    for k in sorted(set(bj) & set(nj), key=num):
        a, b = bj[k], nj[k]
        if a["odf"] != b["odf"]:
            out.append(f"⚠️ {k} 輸出改變：{'、'.join(a['odf'])} → {'、'.join(b['odf'])}")
        if set(a["inputs"]) != set(b["inputs"]):
            out.append(f"⚠️ {k} 輸入改變：{'、'.join(a['inputs'])} → {'、'.join(b['inputs'])}")
        sha = lambda f: f and f["sha"]
        if sha(a.get("join_fn")) != sha(b.get("join_fn")):
            out.append(f"⚠️ {k} Join 函式被改了")
        for i in set(a["inputs"]) & set(b["inputs"]):
            x, y = a["inputs"][i], b["inputs"][i]
            if sha(x["fn"]) != sha(y["fn"]):
                out.append(f"⚠️ {k} 的 {i} IDF 函式被改了")
            if x["arg"] != y["arg"]:
                out.append(f"⚠️ {k} 的 {i} 參數順序 {x['arg']} → {y['arg']}")
    bd, nd = base.get("devices", {}), now.get("devices", {})
    for m in sorted(set(bd) - set(nd)):
        out.append(f"❌ 裝置方塊 {m} 不在專案裡了")
    for m in sorted(set(bd) & set(nd)):
        if bd[m] != nd[m]:
            out.append(f"⚠️ 裝置方塊 {m} 的 DF 改變")
    return out


def save_baseline(snap=None):
    snap = snap or snapshot()
    BASELINE.parent.mkdir(exist_ok=True)
    BASELINE.write_text(json.dumps(snap, ensure_ascii=False, indent=1, sort_keys=True), "utf-8")
    return snap


def check(c=None):
    """Compare with the baseline; store and return {"t", "changes", "joins", "baseline"}."""
    snap = snapshot(c)
    base = json.loads(BASELINE.read_text("utf-8")) if BASELINE.exists() else None
    res = {"t": time.time(), "joins": len(snap["joins"]),
           "baseline": base and base["taken"],
           "changes": diff(base, snap) if base else ["尚未建立基準（py iottalk_snapshot.py --save）"]}
    LAST.write_text(json.dumps(res, ensure_ascii=False), "utf-8")
    return res


def text(res):
    if not res["changes"]:
        return f"🧭 IoTtalk 設定檢查：{res['joins']} 條 Join、函式與參數順序都和基準相同。"
    return "🧭 IoTtalk 設定和基準不同：\n" + "\n".join(res["changes"][:15]) + \
        ("\n…" if len(res["changes"]) > 15 else "")


if __name__ == "__main__":
    if "--save" in sys.argv:
        s = save_baseline()
        print(f"baseline saved: {len(s['joins'])} joins, {len(s['devices'])} device models -> {BASELINE}")
    else:
        print(text(check()))
