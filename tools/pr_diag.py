# 2026-12-03 ユーザー「雷予想ももう少し精度上げたい。雷が出てる場所はしっかりカバーしてるけど、空振りも多い」
#   → ltg-data の 290 回(11-13〜12-03、3 時間ごと)について、UKMET の値を升ごとに取り直して out/feat.npz に置く(手元で決め方を試すため)。
#   残すのは 日本付近(北緯 24〜46・東経 123〜146)で 対流性の雨か雪 0.1mm/h 以上の升だけ + 雷のあった升の位置。
#   雷 = 気象庁の雷(liden)の予報時刻の前後 30 分(tools/diagdata/ltg_pts.json。ltg-data の pts と同じ)。
import os, sys, json, tempfile, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import ukmo_build as ub
try:
    from global_land_mask import globe
except Exception: globe = None
REC = json.load(open(os.path.join(os.path.dirname(__file__), "diagdata", "ltg_pts.json")))
NAMES = {"cape": "CAPE_most_unstable_below_500hPa", "cin": "CIN_most_unstable_below_500hPa", "rc": "rainfall_rate_from_convection", "sc": "snowfall_rate_from_convection",
         "cc": "cloud_amount_of_total_convective_cloud", "pr": "precipitation_rate"}
LV = np.array(ub.LEVELS_HPA, float)
FEAT = ["cape", "cin", "cp", "cc", "pr", "wmax", "cvg", "rhm", "ctop", "t500", "t850", "lapse", "fl_m10", "fl_m20", "shr", "lat", "lon", "hour", "land", "cpn", "nconv", "capen"]
def disk(r): return [(dj, di) for dj in range(-r, r + 1) for di in range(-r, r + 1) if dj*dj + di*di <= r*r]
def grow(M, r):
    out = M.copy()
    for dj, di in disk(r): out |= np.roll(np.roll(M, dj, 0), di, 1)
    return out
def nmax(A, r):
    out = A.copy()
    for dj, di in disk(r): out = np.maximum(out, np.roll(np.roll(A, dj, 0), di, 1))
    return out
def nsum(A, r):
    out = np.zeros_like(A, float)
    for dj, di in disk(r): out += np.roll(np.roll(A, dj, 0), di, 1)
    return out
def one(ti):
    rec = REC[ti]; run, lead = rec["run"], rec["lead"]
    with tempfile.TemporaryDirectory() as w:
        F = {}
        for k, nm in NAMES.items():
            p = os.path.join(w, k); ub.download(ub.key_of(run, lead, nm), p); lat, lon, a, u, _ = ub.cut(p, False); os.remove(p)
            if k in ("rc", "sc", "pr"): a = ub.pr_mmh(a, u)
            if k == "cc" and np.nanmax(a) > 1.5: a = a / 100
            F[k] = np.nan_to_num(a)
        P3 = {}
        for k, nm in (("T", ub.FILES["T"]), ("RH", ub.FILES["RH"]), ("S", ub.FILES["S"]), ("D", ub.FILES["D"]), ("W", "wind_vertical_velocity_on_pressure_levels")):
            p = os.path.join(w, k); ub.download(ub.key_of(run, lead, nm), p); _, _, a, u, _ = ub.cut(p, True); os.remove(p); P3[k] = a; P3[k + "_u"] = u
    ny, nx = len(lat), len(lon); dlat, dlon = (lat[-1] - lat[0]) / (ny - 1), (lon[-1] - lon[0]) / (nx - 1)
    LA, LO = np.meshgrid(lat, lon, indexing="ij"); dom = (LA >= 24) & (LA <= 46) & (LO >= 123) & (LO <= 146)
    O = np.zeros((ny, nx), bool)
    for lo, la in rec["pts"]:
        j, i = int(round((la - lat[0]) / dlat)), int(round((lo - lon[0]) / dlon))
        if 0 <= j < ny and 0 <= i < nx: O[j, i] = True
    cp = F["rc"] + F["sc"]
    Tc = P3["T"] - 273.15 if np.nanmean(P3["T"]) > 150 else P3["T"]; RH = P3["RH"]*100 if np.nanmax(P3["RH"]) <= 1.5 else P3["RH"].copy()
    cold = Tc < -40; p999 = float(np.nanpercentile(RH[cold], 99.9)) if cold.any() else 100.0
    if p999 < 95: RH = np.where(Tc < 0, RH*np.exp(17.67*Tc/(Tc + 243.5))/np.exp(22.46*Tc/(Tc + 272.62)), RH)
    cl = RH >= np.where(Tc < -20, 96.25, 95.0)
    ctop = np.where(cl.any(0), np.nanmin(np.where(cl, Tc, 99), axis=0), 99.0)   # 雲のある面の一番冷たい気温(雲頂の気温の目安)
    k5, k8, k3 = (int(np.argmin(abs(LV - p_))) for p_ in (500, 850, 300))
    FLv = (1 - (LV/1013.25)**0.190284)*145366.45/100
    def flof(th):   # 下から見て初めて th℃ より冷たくなる高さ(FL、面の間は直線で)
        below = Tc > th; k = np.argmin(below, axis=0); k = np.clip(k, 1, len(LV) - 1)
        t0 = np.take_along_axis(Tc, (k - 1)[None], 0)[0]; t1 = np.take_along_axis(Tc, k[None], 0)[0]
        f = np.clip((t0 - th)/np.where(t0 - t1 == 0, 1e-6, t0 - t1), 0, 1)
        return FLv[k - 1] + f*(FLv[k] - FLv[k - 1])
    mi = (LV <= 700) & (LV >= 500); rhm = np.nanmean(RH[mi], axis=0)
    wi = (LV <= 700) & (LV >= 400); Wm = np.nanmax(P3["W"][wi], axis=0)
    rad = np.deg2rad(P3["D"]); Uw, Vw = -P3["S"]*np.sin(rad), -P3["S"]*np.cos(rad)
    if str(P3.get("S_u", "")).strip().lower() in ("kt", "knots", "knot"): Uw, Vw = Uw*0.5144, Vw*0.5144
    Rr = 6371e3; dy = Rr*np.deg2rad(dlat); dx = Rr*np.cos(np.deg2rad(lat))[:, None]*np.deg2rad(dlon)
    li = [k for k, p_ in enumerate(LV) if p_ in (925, 850)]
    dv = np.mean([np.gradient(Uw[k], axis=1)/dx + np.gradient(Vw[k], axis=0)/dy for k in li], axis=0)
    shr = np.hypot(Uw[k3] - Uw[k8], Vw[k3] - Vw[k8])
    land = globe.is_land(LA, np.where(LO > 180, LO - 360, LO)) if globe else np.zeros_like(dom)
    hr = int(rec["valid"][11:13])
    X = {"cape": F["cape"], "cin": np.abs(F["cin"]), "cp": cp, "cc": F["cc"], "pr": F["pr"], "wmax": Wm, "cvg": -dv*1e5, "rhm": rhm, "ctop": ctop,
         "t500": Tc[k5], "t850": Tc[k8], "lapse": Tc[k8] - Tc[k5], "fl_m10": flof(-10), "fl_m20": flof(-20), "shr": shr, "lat": LA, "lon": LO,
         "hour": np.full_like(LA, hr), "land": land.astype(float), "cpn": nmax(cp, 3), "nconv": nsum((cp >= 0.3).astype(float), 3), "capen": nmax(F["cape"], 3)}
    sel = dom & (cp >= 0.1)
    jj, ii = np.where(sel)
    rows = np.stack([np.asarray(X[k], float)[jj, ii] for k in FEAT], 1).astype(np.float32)
    yN = grow(O, 3)[jj, ii]; y1 = grow(O, 1)[jj, ii]
    lj, lii = np.where(O & dom)
    return ti, rows, jj.astype(np.int16), ii.astype(np.int16), yN, y1, lj.astype(np.int16), lii.astype(np.int16), (ny, nx)
def main():
    t0 = dt.datetime.utcnow(); res = {}
    print("回", len(REC), "陸と海", globe is not None, flush=True)
    with ThreadPoolExecutor(4) as ex:
        futs = [ex.submit(one, ti) for ti in range(len(REC))]
        for n, f in enumerate(futs):
            if (dt.datetime.utcnow() - t0).total_seconds() > 100*60: print("時間切れ", n, flush=True); break
            try:
                r = f.result(); res[r[0]] = r
                if n % 10 == 0: print(n, REC[r[0]]["valid"], len(r[1]), "升", int(r[4].sum()), "雷の近く", len(r[6]), "雷の升", f"{(dt.datetime.utcnow() - t0).total_seconds()/60:.1f} 分", flush=True)
            except Exception as e: print("失敗", n, REC[n]["valid"], repr(e)[:200], flush=True)
        for f in futs: f.cancel()
    T = sorted(res); os.makedirs("out", exist_ok=True)
    np.savez_compressed("out/feat.npz", feat=np.array(FEAT), valid=np.array([REC[t]["valid"] for t in T]),
        X=np.concatenate([res[t][1] for t in T]).astype(np.float16), t=np.concatenate([np.full(len(res[t][1]), k, np.int16) for k, t in enumerate(T)]),
        j=np.concatenate([res[t][2] for t in T]), i=np.concatenate([res[t][3] for t in T]), yN=np.concatenate([res[t][4] for t in T]), y1=np.concatenate([res[t][5] for t in T]),
        lt=np.concatenate([np.full(len(res[t][6]), k, np.int16) for k, t in enumerate(T)]), lj=np.concatenate([res[t][6] for t in T]), li=np.concatenate([res[t][7] for t in T]),
        shape=np.array(res[T[0]][8]))
    print("回", len(T), "升", sum(len(res[t][1]) for t in T), "大きさ", os.path.getsize("out/feat.npz")//1024, "KB", flush=True)
if __name__ == "__main__": main()
