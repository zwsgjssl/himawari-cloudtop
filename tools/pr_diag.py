# 診断(2026-11-29 その 2): 画面写真用。冬型の日(2025-02-05 03Z・06Z、18Z の回)の場を、端末保存と同じ形(off)で out/ に書く(断面図の対流雲の 3 段階の試作を写すため)
import os, sys, json, tempfile, datetime as dt, time
sys.path.insert(0, os.path.dirname(__file__)); import ukmo_build as ub
T0 = time.time(); os.makedirs("out/off", exist_ok=True)
run = "20250204T1800Z"; r0 = dt.datetime.strptime(run, "%Y%m%dT%H%MZ"); slices = []; grid = None
with tempfile.TemporaryDirectory() as w:
    for lead in (9, 12):
        buf, cat, info, rhb, ctb = ub.build_slice(run, lead, w); grid = grid or info
        k = f"{run}_{lead:02d}"; ob = ub.off_bytes(buf, rhb, info["nx"]); open(f"out/off/{k}", "wb").write(ob)
        slices.append({"lead": lead, "t": (r0 + dt.timedelta(hours=lead)).strftime("%Y-%m-%dT%H:%MZ"), "off": k, "offBytes": len(ob)})
meta = {"ok": True, "model": "ukmo", "run_id": run, "run": r0.strftime("%Y-%m-%dT%H:%MZ"), "created": "diag", "lv": ub.LEVELS_HPA, "vars": ["T", "u", "v"],
        "scale": 10, "nodata": ub.NODATA, "trop": True, "off": {"fmt": "UKO1"}, "grid": grid, "slices": slices,
        "attribution": "Contains Met Office data © Crown copyright, Met Office (CC BY-SA 4.0)"}
json.dump(meta, open("out/info.json", "w")); print("画面写真用", run, [s["t"] for s in slices], f"{time.time()-T0:.0f}s")
