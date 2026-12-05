# 2026-12-06 ユーザー「全て進めて」→ 発雷確率の式を早く作るため、過去の回(11-24 から、雷の点が残っている回)の材料を tools/ltg_feat.py で作り直す。
#   答えは前後 30 分の雷だけ(lab1。前後 1 時間半の lab3 はこれから貯める)。out/feat/<予報の時刻>.npz
import os, sys, json, tempfile, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import ukmo_build as ub, ltg_feat as lf
try:
    from global_land_mask import globe
except Exception: globe = None
REC = json.load(open(os.path.join(os.path.dirname(__file__), "diagdata", "ltg_pts.json")))
LV = np.array(ub.LEVELS_HPA, float)
def grow(M, r):
    out = M.copy()
    for dj in range(-r, r + 1):
        for di in range(-r, r + 1):
            if dj*dj + di*di <= r*r: out |= np.roll(np.roll(M, dj, 0), di, 1)
    return out
def one(ti):
    rec = REC[ti]; run, lead = rec["run"], rec["lead"]
    with tempfile.TemporaryDirectory() as w:
        F = {}
        for k, nm in (("cape", "CAPE_most_unstable_below_500hPa"), ("pr", "precipitation_rate"), ("rc", "rainfall_rate_from_convection"), ("sc", "snowfall_rate_from_convection")):
            p = os.path.join(w, k); ub.download(ub.key_of(run, lead, nm), p); lat, lon, a, u, _ = ub.cut(p, False); os.remove(p)
            F[k] = np.nan_to_num(ub.pr_mmh(a, u) if k != "cape" else a)
        P3 = {}
        for k in ("T", "RH", "S", "D"):
            p = os.path.join(w, k); ub.download(ub.key_of(run, lead, ub.FILES[k]), p); _, _, a, u, _ = ub.cut(p, True); os.remove(p); P3[k] = a; P3[k + "u"] = u
    ny, nx = len(lat), len(lon); dlat, dlon = (lat[-1] - lat[0])/(ny - 1), (lon[-1] - lon[0])/(nx - 1)
    LA, LO = np.meshgrid(lat, lon, indexing="ij"); dom = (LA >= 24) & (LA <= 46) & (LO >= 123) & (LO <= 146)
    O = np.zeros((ny, nx), bool)
    for lo, la in rec["pts"]:
        j, i = int(round((la - lat[0])/dlat)), int(round((lo - lon[0])/dlon))
        if 0 <= j < ny and 0 <= i < nx: O[j, i] = True
    On = grow(O, 3)
    Tc = P3["T"] - 273.15 if np.nanmean(P3["T"]) > 150 else P3["T"]; RHw = P3["RH"]*100 if np.nanmax(P3["RH"]) <= 1.5 else P3["RH"]
    rad = np.deg2rad(P3["D"]); Sk = P3["S"] if str(P3["Su"]).strip().lower() in ("kt", "knots", "knot") else P3["S"]/0.514444
    FE = lf.feats(LV, Tc, -Sk*np.sin(rad), -Sk*np.cos(rad), RHw, F["cape"], F["pr"], F["rc"], F["sc"], lat, lon)
    keep = dom & ((FE["pr"] >= 0.1) | (FE["cp"] >= 0.05) | (FE["cape"] >= 100) | On)
    jj, ii = np.where(keep); names = sorted(FE)
    land = globe.is_land(LA, np.where(LO > 180, LO - 360, LO)) if globe else np.zeros_like(dom)
    os.makedirs("out/feat", exist_ok=True)
    np.savez_compressed(f"out/feat/{rec['valid'].replace(':', '').replace('-', '')}_{run[-5:-3]}.npz", names=np.array(names), X=np.stack([FE[n][jj, ii] for n in names], 1).astype(np.float16),
        lab1=On[jj, ii], j=jj.astype(np.int16), i=ii.astype(np.int16), lat=lat[jj].astype(np.float32), lon=lon[ii].astype(np.float32), land=land[jj, ii],
        meta=np.array(json.dumps({"run": run, "lead": lead, "valid": rec["valid"], "frames3": 0, "src": "backfill"})))
    return ti, len(jj), int(On[jj, ii].sum())
t0 = dt.datetime.utcnow(); n = 0
with ThreadPoolExecutor(4) as ex:
    for f in [ex.submit(one, ti) for ti in range(len(REC))]:
        try:
            ti, c, p = f.result(); n += 1
            if n % 10 == 0: print(n, REC[ti]["valid"], c, "升", p, "雷", f"{(dt.datetime.utcnow() - t0).total_seconds()/60:.1f} 分", flush=True)
        except Exception as e: print("失敗", repr(e)[:200], flush=True)
print("できた", n, "回")
