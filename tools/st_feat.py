# 2026-12-06 作業用(ブランチ stfeat の Actions で 10 に分けて動かした)。結果はブランチ ltg-data の data/stw/feat
# 2026-12-06 ユーザー「よろしく。時間はかけていいよ」(気象台の天気で季節の式を作る)→ UKMET(AWS に 2024-12 から残っている)の材料を、官署の地点で 3 時間ごとに作る。
#   tools/ltg_feat.py と同じ計算(まわり 3×3 の平均まで)をして、官署に一番近い升の値だけ残す。PART/NPART で分けて動かす(Actions の matrix)
#   out: st_<PART>.npz = X[時刻, 地点, 材料](float16)、names、valid(UTC)、run、lead
import os, sys, json, tempfile, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import ukmo_build as ub, ltg_feat as lf
PART, NPART = int(os.environ.get("PART", 0)), int(os.environ.get("NPART", 1)); LIMIT = int(os.environ.get("LIMIT", 0))
ST = json.load(open(os.path.join(os.path.dirname(__file__), "diagdata", "stations.json")))
LV = np.array(ub.LEVELS_HPA, float)
T0, T1 = dt.datetime(2024, 12, 1, 0), dt.datetime(2026, 11, 30, 21)
VS = [T0 + dt.timedelta(hours=3*k) for k in range(int((T1 - T0).total_seconds()//10800) + 1)][PART::NPART]
if LIMIT: VS = VS[:LIMIT]
def one(V):
    # 古い回は CAPE などが無い予報時間がある → 近い予報時間から順に試す
    err = None
    for lead in ((6, 12, 0, 18) if V.hour % 6 == 0 else (3, 9, 15)):
        try: return one1(V, lead)
        except Exception as e: err = e
    raise err
def one1(V, lead):
    run = (V - dt.timedelta(hours=lead)).strftime("%Y%m%dT%H%MZ")
    with tempfile.TemporaryDirectory() as w:
        F = {}
        for k, nm in (("cape", "CAPE_most_unstable_below_500hPa"), ("pr", "precipitation_rate"), ("rc", "rainfall_rate_from_convection"), ("sc", "snowfall_rate_from_convection")):
            p = os.path.join(w, k); ub.download(ub.key_of(run, lead, nm), p); lat, lon, a, u, _ = ub.cut(p, False); os.remove(p)
            F[k] = np.nan_to_num(ub.pr_mmh(a, u) if k != "cape" else a)
        P3 = {}
        for k in ("T", "RH", "S", "D"):
            p = os.path.join(w, k); ub.download(ub.key_of(run, lead, ub.FILES[k]), p); _, _, a, u, _ = ub.cut(p, True); os.remove(p); P3[k] = a; P3[k + "u"] = u
    Tc = P3["T"] - 273.15 if np.nanmean(P3["T"]) > 150 else P3["T"]; RHw = P3["RH"]*100 if np.nanmax(P3["RH"]) <= 1.5 else P3["RH"]
    rad = np.deg2rad(P3["D"]); Sk = P3["S"] if str(P3["Su"]).strip().lower() in ("kt", "knots", "knot") else P3["S"]/0.514444
    FE = lf.feats(LV, Tc, -Sk*np.sin(rad), -Sk*np.cos(rad), RHw, F["cape"], F["pr"], F["rc"], F["sc"], lat, lon)
    jj = np.array([int(np.argmin(np.abs(lat - s["lat"]))) for s in ST]); ii = np.array([int(np.argmin(np.abs(lon - s["lon"]))) for s in ST])
    names = sorted(FE); return V, run, lead, names, np.stack([FE[n][jj, ii] for n in names], 1).astype(np.float16)
out = {}; t0 = dt.datetime.utcnow(); names = None
with ThreadPoolExecutor(4) as ex:
    for f in [ex.submit(one, V) for V in VS]:
        try:
            V, run, lead, names, X = f.result(); out[V] = (run, lead, X)
            if len(out) % 25 == 0: print(PART, len(out), "/", len(VS), V, f"{(dt.datetime.utcnow() - t0).total_seconds()/60:.1f} 分", flush=True)
        except Exception as e: print("失敗", repr(e)[:160], flush=True)
ks = sorted(out); os.makedirs("out", exist_ok=True)
np.savez_compressed(f"out/st_{PART:02d}.npz", X=np.stack([out[k][2] for k in ks]), names=np.array(names or []), valid=np.array([k.strftime("%Y-%m-%dT%H:%MZ") for k in ks]),
                    run=np.array([out[k][0] for k in ks]), lead=np.array([out[k][1] for k in ks]))
print("できた", PART, len(ks), "/", len(VS))
