# 診断(2026-11-30 その 3): 29日 12〜13Z の TBN〜BARAD の直線とその先 300NM の雲は層状か、対流が混じるか(ユーザー「層雲で対流雲はない？」)。
#   雲の層ごとの湿った安定度(Map の対流雲と同じ式、K/km。0.5 以下 = 対流雲)、CAPE、対流性の雨・雪、上層雲・対流雲の量(UKMET 自身)
import os, sys, tempfile, numpy as np, xarray as xr
sys.path.insert(0, os.path.dirname(__file__)); import ukmo_build as ub
P = np.array(ub.LEVELS_HPA, float); FLv = np.array([145366.45*(1 - (p/1013.25)**0.190284)/100 for p in P])
A0, B0 = (40.995, 39.795), (41.358, 45.083)   # TBN・BARAD(公開の航空路誌の位置)
Ln = np.hypot(B0[0] - A0[0], (B0[1] - A0[1])*np.cos(np.deg2rad(41)))*60; n = int(Ln/15)
pts = [("TBN" if k == 0 else "BARAD" if k == n else "", A0[0] + (B0[0] - A0[0])*k/n, A0[1] + (B0[1] - A0[1])*k/n) for k in range(n + 21)]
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
for run, lead in (("20261129T0000Z", 13), ("20261129T0600Z", 7)):
    with tempfile.TemporaryDirectory() as w:
        def get(nm, lv):
            p = os.path.join(w, "x.nc"); ub.download(ub.key_of(run, lead, nm), p); out = read(p, lv); os.remove(p); return out
        lat, lon, T, _ = get(ub.FILES["T"], True); RH = get(ub.FILES["RH"], True)[2]
        ex = {}
        for k, nm in (("cape", ub.CAPE_FILE), ("hc", "cloud_amount_of_high_cloud"), ("cc", "cloud_amount_of_total_convective_cloud"), ("pr", "precipitation_rate"), ("rc", "rainfall_rate_from_convection"), ("sc", "snowfall_rate_from_convection")):
            try: _, _, a, u = get(nm, False); ex[k] = (a, u)
            except Exception as e: print(nm, "取れない", str(e)[:60])
    Tc = T - 273.15 if np.nanmean(T) > 150 else T; RH = RH*100 if np.nanmax(RH) <= 1.5 else RH
    RI = np.where(Tc < 0, RH*esw(Tc)/esi(Tc), RH); cl = RI >= np.where(Tc < -20, 92.65, 90.2)
    pz = P[:, None, None]; TK = Tc + 273.15; dz = 29.2712*(TK[:-1] + TK[1:])/2*np.log(pz[:-1]/pz[1:])
    ms = (the(Tc[1:], pz[1:]) - the(Tc[:-1], pz[:-1]))/(dz/1000); inc = cl[:-1] & cl[1:]; flm = (FLv[:-1] + FLv[1:])/2
    fr = lambda a: a/100 if np.nanmax(a) > 1.5 else a
    mm = lambda a, u: ub.pr_mmh(a, u)
    print(f"\n=== 回 {run} +{lead}h === 雲の中の層ごとの湿った安定度(K/km、0.5 以下 = 対流雲。FL200 以上の雲の中で一番小さい値とその FL)")
    print(" TBNから 印     雲の層(FL)          | 雲の中 FL200〜390 の安定度 最小(FL)・0.5以下の層の数 | CAPE  上層雲 対流雲量 | 雨 mm/h(対流性の雨・雪)")
    for k, (nm, a, b) in enumerate(pts):
        y = int(np.argmin(abs(lat - a))); x = int(np.argmin(abs(lon - b))); c = cl[:, y, x]
        lays = []; j = 0
        while j < len(P):
            if c[j]:
                j0 = j
                while j + 1 < len(P) and c[j + 1]: j += 1
                lays.append(f"{FLv[j0]:.0f}-{FLv[j]:.0f}")
            j += 1
        m = inc[:, y, x] & (flm >= 200) & (flm <= 390); v = ms[:, y, x]
        s = f"{np.min(v[m]):+5.1f}(FL{flm[m][np.argmin(v[m])]:.0f})・{int((v[m] <= 0.5).sum())}" if m.any() else "  雲なし"
        g = lambda key, f=lambda z: z: f(ex[key][0][y, x]) if key in ex else np.nan
        pr = mm(*ex["pr"])[y, x] if "pr" in ex else np.nan; rc = mm(*ex["rc"])[y, x] if "rc" in ex else np.nan; sc = mm(*ex["sc"])[y, x] if "sc" in ex else np.nan
        print(f" {k*Ln/n:5.0f} {nm:6} {' '.join(lays)[:20]:20} | {s:26} | {g('cape'):5.0f} {fr(ex['hc'][0])[y, x]*100 if 'hc' in ex else np.nan:4.0f}% {fr(ex['cc'][0])[y, x]*100 if 'cc' in ex else np.nan:4.0f}% | {pr:4.1f}({rc:3.1f}・{sc:3.1f})")
