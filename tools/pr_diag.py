# 診断(2026-11-30 その 2): UKMET 自身の雲量(cloud_amount_on_height_levels、高さの面ごとの雲量)で、29日 12〜13Z の TBN〜BARAD の直線とその先 300NM の雲頂を見る。
#   湿度から推した雲頂(Map の今のやり方。上の方は気圧面 225・200・175hPa しかない)と比べる。ユーザー「雲の件、調べて」
import os, sys, tempfile, numpy as np, xarray as xr
sys.path.insert(0, os.path.dirname(__file__)); import ukmo_build as ub
P = np.array(ub.LEVELS_HPA, float); FLv = np.array([145366.45*(1 - (p/1013.25)**0.190284)/100 for p in P])
A0, B0 = (40.995, 39.795), (41.358, 45.083)   # TBN・BARAD(公開の航空路誌の位置)
Ln = np.hypot(B0[0] - A0[0], (B0[1] - A0[1])*np.cos(np.deg2rad(41)))*60; n = int(Ln/15)
pts = [("TBN" if k == 0 else "BARAD" if k == n else "", A0[0] + (B0[0] - A0[0])*k/n, A0[1] + (B0[1] - A0[1])*k/n) for k in range(n + 21)]
def read(path, lv):
    with xr.open_dataset(path, engine="h5netcdf", decode_times=False) as ds:
        da = ds[ub.main_var(ds)]; la, lo = ub.dim_like(da, ["lat"]), ub.dim_like(da, ["lon"]); z = next((d for d in da.dims if d not in (la, lo) and da.sizes[d] > 1), None)
        for d in da.dims:
            if d not in (la, lo, z) and da.sizes[d] == 1: da = da.isel({d: 0})
        lat = ds[la].values.astype("f8"); lon = ds[lo].values.astype("f8"); lon = np.where(lon >= 180, lon - 360, lon)
        yi = np.where((lat >= 39) & (lat <= 44))[0]; xi = np.where((lon >= 38) & (lon <= 53))[0]
        sel = {la: slice(yi.min(), yi.max() + 1), lo: slice(xi.min(), xi.max() + 1)}
        zv = ds[z].values.astype("f8") if z else None; zu = str(ds[z].attrs.get("units", "")) if z else ""
        if lv and z and "press" in z:
            pv = zv/100 if zv.max() > 2000 else zv; sel[z] = [int(np.argmin(abs(pv - q))) for q in ub.LEVELS_HPA]
        da = da.isel(sel); v = da.transpose(*([z] if z else []), la, lo).values.astype("f4")
        return lat[yi.min():yi.max()+1], lon[xi.min():xi.max()+1], v, zv, zu
first = True
for run, lead in (("20261129T0000Z", 12), ("20261129T0000Z", 13), ("20261129T0600Z", 6), ("20261129T0600Z", 7)):
    with tempfile.TemporaryDirectory() as w:
        def get(nm, lv):
            p = os.path.join(w, "x.nc"); ub.download(ub.key_of(run, lead, nm), p); out = read(p, lv); os.remove(p); return out
        lat, lon, CA, zh, zu = get("cloud_amount_on_height_levels", False)
        _, _, T, _, _ = get(ub.FILES["T"], True); _, _, RH, _, _ = get(ub.FILES["RH"], True)
    if first: print("高さの面:", zu, [round(float(x)) for x in zh]); first = False
    CA = CA/100 if np.nanmax(CA) > 1.5 else CA; zfl = zh*3.28084/100 if "m" in zu else zh/100
    Tc = T - 273.15 if np.nanmean(T) > 150 else T; RH = RH*100 if np.nanmax(RH) <= 1.5 else RH
    RI = np.where(Tc < 0, RH*(6.112*np.exp(17.67*Tc/(Tc + 243.5)))/(6.112*np.exp(22.46*Tc/(272.62 + Tc))), RH)   # 氷に対する値(元は水に対する値)
    cl = RI >= np.where(Tc < -20, 92.65, 90.2)
    print(f"\n=== 回 {run} +{lead}h === 雲頂 FL: UKMET の雲量(30% 以上・50% 以上の一番上の高さの面)/ 湿度から(Map の今のやり方)")
    print(" TBNから 印     雲量30%の雲頂 雲量50%の雲頂 | 湿度からの雲頂 | FL330〜410 の雲量(高さの面ごと)")
    for k, (nm, a, b) in enumerate(pts):
        y = int(np.argmin(abs(lat - a))); x = int(np.argmin(abs(lon - b))); c = CA[:, y, x]
        t30 = zfl[np.where(c >= 0.3)[0].max()] if (c >= 0.3).any() else 0; t50 = zfl[np.where(c >= 0.5)[0].max()] if (c >= 0.5).any() else 0
        h = cl[:, y, x]; tr = FLv[np.where(h)[0].max()] if h.any() else 0
        m = (zfl >= 320) & (zfl <= 420)
        print(f" {k*Ln/n:5.0f} {nm:6}  {t30:5.0f}        {t50:5.0f}        |  {tr:5.0f}        | " + " ".join(f"FL{z:.0f}:{v*100:3.0f}%" for z, v in zip(zfl[m], c[m])))
