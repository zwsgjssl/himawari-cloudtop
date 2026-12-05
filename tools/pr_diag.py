# 2026-12-06 ユーザー「いま福岡周辺雷がすごいけど、雷予想は福岡の南側の少しズレたところに強く出してる」
#   → 九州北部(北緯 31〜36・東経 127〜134)で、実際の雷(前後 30 分)と Map の雷の決め方(CAPE 100・対流性の雨 0.3mm/h・収束 3 以上)の位置を比べる。新しい 2 つの回・今に近い時刻
import os, sys, tempfile, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import ukmo_build as ub
from ltg_eval import liden
LAT0, LAT1, LON0, LON1 = 31, 36, 127, 134
now = dt.datetime.utcnow().replace(second=0, microsecond=0)
V = (now - dt.timedelta(minutes=35)).replace(minute=0)   # 前後 30 分の雷がそろっている正時
pts, used = liden(V - dt.timedelta(minutes=30), V + dt.timedelta(minutes=30))
P = np.array([p for p in pts if LAT0 <= p[1] <= LAT1 and LON0 <= p[0] <= LON1])
print("時刻", V, "雷の点(九州北部)", len(P), "画面", len(used), flush=True)
if len(P): print(f"  雷: 真ん中 北緯 {P[:,1].mean():.2f} 東経 {P[:,0].mean():.2f}・南北 {P[:,1].min():.2f}〜{P[:,1].max():.2f}・東西 {P[:,0].min():.2f}〜{P[:,0].max():.2f}")
LV = list(ub.LEVELS_HPA)
V = dt.datetime(2026, 12, 5, 22)   # 1 回目の実行の時刻にそろえる
pts, used = liden(V - dt.timedelta(minutes=30), V + dt.timedelta(minutes=30))
P = np.array([p for p in pts if LAT0 <= p[1] <= LAT1 and LON0 <= p[0] <= LON1])
print("時刻", V, "雷の点(九州北部)", len(P), flush=True)
runs = ["20261205T0600Z", "20261205T1200Z", "20261205T1800Z"]
for run in runs:
    lead = int(round((V - dt.datetime.strptime(run, "%Y%m%dT%H%MZ")).total_seconds()/3600))
    if not ub.exists(ub.key_of(run, lead, "CAPE_most_unstable_below_500hPa"))[0]: print(run, lead, "まだ無い"); continue
    with tempfile.TemporaryDirectory() as w:
        F = {}
        for k, nm in (("cape", "CAPE_most_unstable_below_500hPa"), ("rc", "rainfall_rate_from_convection"), ("sc", "snowfall_rate_from_convection")):
            p = os.path.join(w, k); ub.download(ub.key_of(run, lead, nm), p); lat, lon, a, u, _ = ub.cut(p, False); os.remove(p)
            F[k] = np.nan_to_num(ub.pr_mmh(a, u) if k != "cape" else a)
        P3 = {}
        for k in ("S", "D"):
            p = os.path.join(w, k); ub.download(ub.key_of(run, lead, ub.FILES[k]), p); _, _, a, u, _ = ub.cut(p, True); os.remove(p); P3[k] = a; P3[k + "u"] = u
    dlat, dlon = (lat[-1] - lat[0])/(len(lat) - 1), (lon[-1] - lon[0])/(len(lon) - 1)
    rad = np.deg2rad(P3["D"]); Uw, Vw = -P3["S"]*np.sin(rad), -P3["S"]*np.cos(rad)
    if str(P3["Su"]).strip().lower() in ("kt", "knots", "knot"): Uw, Vw = Uw*0.5144, Vw*0.5144
    R = 6371e3; dy = R*np.deg2rad(dlat); dx = R*np.cos(np.deg2rad(lat))[:, None]*np.deg2rad(dlon)
    li = [i for i, p_ in enumerate(LV) if p_ in (925, 850)]
    cvg = -np.mean([np.gradient(Uw[i], axis=1)/dx + np.gradient(Vw[i], axis=0)/dy for i in li], axis=0)*1e5
    cp = F["rc"] + F["sc"]; M = (F["cape"] >= 100) & (cp >= 0.3) & (cvg >= 3)
    LA, LO = np.meshgrid(lat, lon, indexing="ij"); box = (LA >= LAT0) & (LA <= LAT1) & (LO >= LON0) & (LO <= LON1)
    m = M & box; c = (cp >= 1) & box
    print(f"\n回 {run} +{lead}h(予報の時刻 {V:%d日%H}Z)")
    if m.any(): print(f"  Map の雷の塗り: {m.sum()} 升・真ん中 北緯 {LA[m].mean():.2f} 東経 {LO[m].mean():.2f}・南北 {LA[m].min():.2f}〜{LA[m].max():.2f}・東西 {LO[m].min():.2f}〜{LO[m].max():.2f}")
    else: print("  Map の雷の塗り: なし")
    if c.any():
        w_ = cp[c]; print(f"  対流性の雨 1mm/h 以上: {c.sum()} 升・重みつきの真ん中 北緯 {(LA[c]*w_).sum()/w_.sum():.2f} 東経 {(LO[c]*w_).sum()/w_.sum():.2f}・一番強い所 {cp[box].max():.1f}mm/h")
    if len(P) and m.any():
        d = np.hypot((LA[m].mean() - P[:,1].mean())*60, (LO[m].mean() - P[:,0].mean())*60*np.cos(np.deg2rad(33.5)))
        print(f"  真ん中どうしのずれ {d:.0f}NM(塗りは雷より 北に {(LA[m].mean() - P[:,1].mean())*60:+.0f}NM・東に {(LO[m].mean() - P[:,0].mean())*60*np.cos(np.deg2rad(33.5)):+.0f}NM)")
        # 雷の点の所の UKMET の値
        jj = np.clip(np.round((P[:,1] - lat[0])/dlat).astype(int), 0, len(lat) - 1); ii = np.clip(np.round((P[:,0] - lon[0])/dlon).astype(int), 0, len(lon) - 1)
        print(f"  雷の点の所の UKMET: CAPE の中央値 {np.median(F['cape'][jj, ii]):.0f}・対流性の雨 {np.median(cp[jj, ii]):.2f}mm/h・収束 {np.median(cvg[jj, ii]):.1f}・塗りに入る点 {M[jj, ii].mean()*100:.0f}%")
    # 緯度ごとの塗りと雷(0.5° ごと)
    for la0 in np.arange(LAT0, LAT1, 0.5):
        rows = (LA >= la0) & (LA < la0 + 0.5) & box
        print(f"    北緯 {la0:.1f}〜{la0+0.5:.1f}: 塗り {int((M & rows).sum()):4} 升・雷 {int(((P[:,1] >= la0) & (P[:,1] < la0 + 0.5)).sum()) if len(P) else 0:4} 点")
