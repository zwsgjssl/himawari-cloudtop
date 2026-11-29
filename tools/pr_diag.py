# 診断(2026-11-30): 29日 12〜13Z のトラブゾン(TBN)〜BARAD の直線と、その先(同じ向きに 300NM)の FL370 付近の雲頂・揺れの指標。UKMET 全球の元の格子(10km)
#   ユーザー「TBN-BARAD で 12Z 頃 FL370 LGT。雲の TOP に掛かって揺れていた。BARAD 以降は TOP が少し低くなって SMTH。UKMET は BARAD 以降も同じくらいの高さで予想」
import os, sys, tempfile, numpy as np, xarray as xr
sys.path.insert(0, os.path.dirname(__file__)); import ukmo_build as ub
P = np.array(ub.LEVELS_HPA, float); FLv = np.array([145366.45*(1 - (p/1013.25)**0.190284)/100 for p in P])
A0, B0 = (40.995, 39.795), (41.358, 45.083)   # TBN・BARAD(公開の航空路誌の位置)
def read(path, lv):
    with xr.open_dataset(path, engine="h5netcdf", decode_times=False) as ds:
        da = ds[ub.main_var(ds)]; la, lo, pr = ub.dim_like(da, ["lat"]), ub.dim_like(da, ["lon"]), ub.dim_like(da, ["press"])
        for d in da.dims:
            if d not in (la, lo, pr) and da.sizes[d] == 1: da = da.isel({d: 0})
        lat = ds[la].values.astype("f8"); lon = ds[lo].values.astype("f8"); lon = np.where(lon >= 180, lon - 360, lon)
        yi = np.where((lat >= 39) & (lat <= 44))[0]; xi = np.where((lon >= 38) & (lon <= 53))[0]
        sel = {la: slice(yi.min(), yi.max() + 1), lo: slice(xi.min(), xi.max() + 1)}
        if lv and pr:
            pv = ds[pr].values.astype("f8"); pv = pv/100 if pv.max() > 2000 else pv; sel[pr] = [int(np.argmin(abs(pv - q))) for q in ub.LEVELS_HPA]
        da = da.isel(sel); v = da.transpose(*([pr] if (lv and pr) else []), la, lo).values.astype("f4")
        return lat[yi.min():yi.max()+1], lon[xi.min():xi.max()+1], v, str(da.attrs.get("units", ""))
esi = lambda T: 6.112*np.exp(22.46*T/(272.62 + T)); esw = lambda T: 6.112*np.exp(17.67*T/(T + 243.5))
def the(T, p):
    e = np.where(T < 0, esi(T), esw(T)); rs = 0.622*e/(p - e); TK = T + 273.15
    return TK*(1000/p)**0.2857*np.exp(np.where(T < 0, 2.834e6, 2.5e6)*rs/(1004*TK))
pts = []; Ln = np.hypot(B0[0] - A0[0], (B0[1] - A0[1])*np.cos(np.deg2rad(41)))*60; n = int(Ln/15)
for k in range(n + 21):   # TBN から BARAD を越えて 300NM 先まで、15NM おき
    t = k/n; pts.append(("TBN" if k == 0 else "BARAD" if k == n else "", A0[0] + (B0[0] - A0[0])*t, A0[1] + (B0[1] - A0[1])*t))
for run, lead in (("20261129T0000Z", 12), ("20261129T0000Z", 13), ("20261129T0600Z", 6), ("20261129T0600Z", 7), ("20261129T1200Z", 0), ("20261129T1200Z", 1)):
    try:
        with tempfile.TemporaryDirectory() as w:
            def get(k):
                p = os.path.join(w, k + ".nc"); ub.download(ub.key_of(run, lead, ub.FILES[k]), p); r = read(p, True); os.remove(p); return r
            lat, lon, T, uT = get("T"); S, uS = get("S")[2:]; D = get("D")[2]; RH = get("RH")[2]
    except Exception as e: print(run, lead, "取れない", str(e)[:100]); continue
    Tc = T - 273.15 if np.nanmean(T) > 150 else T; Skt = S*ub.KT if uS.strip().lower() not in ("kt", "knots", "knot") else S
    rad = np.deg2rad(D); U, V = -Skt*np.sin(rad), -Skt*np.cos(rad)
    R = np.frombuffer(ub.rh_bytes(RH, Tc, lead)[0], dtype="u1").reshape(Tc.shape).astype("f4"); R[R == 255] = np.nan
    cl = R >= np.where(Tc < -20, 92.65, 90.2)
    pz = P[:, None, None]; TK = Tc + 273.15; dz = 29.2712*(TK[:-1] + TK[1:])/2*np.log(pz[:-1]/pz[1:])
    th = TK*(1000/pz)**0.2857; N2 = 9.81*(th[1:] - th[:-1])/((th[1:] + th[:-1])/2)/dz
    sh = np.hypot(U[1:] - U[:-1], V[1:] - V[:-1])*0.5144/dz; Ri = N2/np.maximum(sh**2, 1e-10); vws = sh/0.5144*304.8
    ms = (the(Tc[1:], pz[1:]) - the(Tc[:-1], pz[:-1]))/(dz/1000); flm = (FLv[:-1] + FLv[1:])/2
    print(f"\n=== 回 {run} +{lead}h === 雲 = 雲量 30%(Map と同じ)。層 = 隣の面の間(FL は真ん中)")
    print(" TBNから 印     緯度  経度  雲頂FL 雲の層(FL)             | FL370: 気温 風(°/kt) RH氷%(FL350/370/390) | FL330〜410 の Ri 最小(FL)・VWS 最大(FL) | 雲頂の層の湿った安定度 K/km・N²×1e4")
    for k, (nm, a, b) in enumerate(pts):
        y = int(np.argmin(abs(lat - a))); x = int(np.argmin(abs(lon - b))); c = cl[:, y, x]; top = FLv[np.where(c)[0].max()] if c.any() else 0
        lays = []; j = 0
        while j < len(P):
            if c[j]:
                j0 = j
                while j + 1 < len(P) and c[j + 1]: j += 1
                lays.append(f"{FLv[j0]:.0f}-{FLv[j]:.0f}")
            j += 1
        fi = lambda f, arr: float(np.interp(f, FLv, arr[:, y, x]))
        u37, v37 = fi(370, U), fi(370, V); wd = (np.degrees(np.arctan2(-u37, -v37)) + 360) % 360
        rr = [fi(f, R) for f in (350, 370, 390)]
        m = (flm >= 330) & (flm <= 410); ri = Ri[m, y, x]; vw = vws[m, y, x]; fl_ = flm[m]
        kt = np.where(c)[0].max() if c.any() else -1; mst = ms[kt, y, x] if 0 <= kt < len(P) - 1 else np.nan; n2t = N2[kt, y, x]*1e4 if 0 <= kt < len(P) - 1 else np.nan
        print(f" {k*Ln/n:5.0f} {nm:6} {a:5.2f} {b:5.2f}  {top:4.0f}  {' '.join(lays)[:22]:22} | {fi(370, Tc):5.1f} {wd:3.0f}/{np.hypot(u37, v37):3.0f} {rr[0]:3.0f}/{rr[1]:3.0f}/{rr[2]:3.0f} | Ri {np.nanmin(ri):5.2f}(FL{fl_[np.nanargmin(ri)]:.0f})・VWS {np.nanmax(vw):4.1f}(FL{fl_[np.nanargmax(vw)]:.0f}) | {mst:+.2f}・{n2t:.1f}")
