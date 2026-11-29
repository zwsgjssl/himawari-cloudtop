# 診断(2026-11-30): UKMET の湿度は水に対する値か氷に対する値か(ユーザー「雲の件、調べて」)。
#   ukmo_build.rh_bytes は -40℃ 以下の 99.9% 値が 95% 未満なら「水に対する値」とみなして 0℃ 未満を氷に対する値に直す。全球(国外)でこれが合っているかを、
#   UKMET 自身の雲量(上層雲など)と比べて確かめる。比べる所: カフカス〜カスピ海(北緯 38〜46・東経 36〜55)、日本付近(北緯 25〜45・東経 125〜150)、全球
import os, sys, re, tempfile, numpy as np, xarray as xr
sys.path.insert(0, os.path.dirname(__file__)); import ukmo_build as ub
P = np.array(ub.LEVELS_HPA, float)
run0, lead0 = "20261129T0600Z", 6
valid = "20261129T1200Z"
r = ub.s3req("GET", ub.S3 + "/", params={"list-type": "2", "prefix": f"{ub.PREFIX}/{run0}/{valid}-PT{lead0:04d}H00M-"}); names = sorted(set(re.findall(r"PT\d{4}H00M-([^<]+?)\.nc</Key>", r.text)))
print("ファイルの名前(雲・湿度に関係する物):", [n for n in names if re.search("cloud|humid|ice|water", n)])
def read(path, lv):
    with xr.open_dataset(path, engine="h5netcdf", decode_times=False) as ds:
        nm = ub.main_var(ds); da = ds[nm]; la, lo, pr = ub.dim_like(da, ["lat"]), ub.dim_like(da, ["lon"]), ub.dim_like(da, ["press", "height"])
        for d in da.dims:
            if d not in (la, lo, pr) and da.sizes[d] == 1: da = da.isel({d: 0})
        if lv and pr and "press" in pr:
            pv = ds[pr].values.astype("f8"); pv = pv/100 if pv.max() > 2000 else pv; da = da.isel({pr: [int(np.argmin(abs(pv - q))) for q in ub.LEVELS_HPA]})
        da = da.isel({la: slice(None, None, 2), lo: slice(None, None, 2)})
        lat = ds[la].values[::2].astype("f8"); lon = ds[lo].values[::2].astype("f8"); lon = np.where(lon >= 180, lon - 360, lon)
        return lat, lon, da.values.astype("f4"), str(da.attrs.get("units", "")), {k: str(v)[:80] for k, v in da.attrs.items() if k in ("long_name", "standard_name", "units")}, (ds[pr].values if pr else None)
esi = lambda T: 6.112*np.exp(22.46*T/(272.62 + T)); esw = lambda T: 6.112*np.exp(17.67*T/(T + 243.5))
REG = {"カフカス": (38, 46, 36, 55), "日本付近": (25, 45, 125, 150), "全球": (-90, 90, -180, 180)}
hc_name = next((n for n in names if n == "cloud_amount_of_high_cloud"), None) or next((n for n in names if "high" in n and "cloud" in n), None)
print("上層雲の量:", hc_name)
for run, lead in (("20261129T0600Z", 6), ("20261129T1200Z", 0), ("20261129T1200Z", 1)):
    with tempfile.TemporaryDirectory() as w:
        def get(nm, lv):
            p = os.path.join(w, "x.nc"); ub.download(ub.key_of(run, lead, nm), p); out = read(p, lv); os.remove(p); return out
        lat, lon, T, uT, _, _ = get(ub.FILES["T"], True); _, _, RH, uR, aR, _ = get(ub.FILES["RH"], True)
        HC = None
        if hc_name:
            try: _, _, HC, uH, aH, _ = get(hc_name, False); HC = HC/100 if np.nanmax(HC) > 1.5 else HC
            except Exception as e: print("上層雲が取れない", e)
    Tc = T - 273.15 if np.nanmean(T) > 150 else T; RH = RH*100 if np.nanmax(RH) <= 1.5 else RH
    print(f"\n=== 回 {run} +{lead}h  湿度の属性 {aR}")
    cold = Tc < -40; print(f"  -40℃ 以下の 99.9% 値(全球): {np.nanpercentile(RH[cold], 99.9):.0f}%(rh_bytes は 95% 未満なら水に対する値とみなして直す)")
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    for rn, (a0, a1, o0, o1) in REG.items():
        m2 = (LA >= a0) & (LA <= a1) & (LO >= o0) & (LO <= o1)
        print(f"  [{rn}] -40℃ 以下の 99.9% 値 {np.nanpercentile(RH[:, m2][Tc[:, m2] < -40], 99.9):.0f}%")
        for t0, t1 in ((-40, -30), (-50, -40), (-60, -50), (-75, -60)):
            sel = (Tc >= t0) & (Tc < t1) & m2[None] & (P[:, None, None] <= 400)
            v = RH[sel]; Tm = Tc[sel]; ri = v*esw(Tm)/esi(Tm)   # 水に対する値とみなして氷に直した値
            if v.size < 100: continue
            print(f"    {t0}〜{t1}℃ {v.size:7d} 点: 元の値 中央 {np.median(v):3.0f}・90% {np.percentile(v, 90):3.0f}・99% {np.percentile(v, 99):3.0f}・最大 {v.max():3.0f} / 氷の飽和は水に対して {np.median(esi(Tm)/esw(Tm))*100:3.0f}% / 直すと 100% 以上 {np.mean(ri >= 100)*100:4.1f}%・120% 以上 {np.mean(ri >= 120)*100:4.1f}%")
        if HC is not None:
            for pl in (300, 250, 225, 200):
                k = int(np.argmin(abs(P - pl))); hc = HC[m2]; rr = RH[k][m2]; tt = Tc[k][m2]
                lo_, hi_ = hc <= 0.05, hc >= 0.9
                if lo_.sum() > 50 and hi_.sum() > 50:
                    print(f"    {pl}hPa(気温 中央 {np.median(tt):.0f}℃): 上層雲 5% 以下の所の元の湿度 中央 {np.median(rr[lo_]):3.0f}% / 上層雲 90% 以上の所 中央 {np.median(rr[hi_]):3.0f}%・90% {np.percentile(rr[hi_], 90):3.0f}%(氷の飽和 = 水に対して {np.median(esi(tt)/esw(tt))*100:3.0f}%)")
            print(f"    上層雲 90% 以上の格子の割合 {np.mean(HC[m2] >= 0.9)*100:.0f}%")
