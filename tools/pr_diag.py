#!/usr/bin/env python3
# 2026-12-11 ユーザー「ukmetかecmwfのもっと細かいデータを取る方法はない？」→ UKMET(AWS)の全球に、気圧面より細かい高さの面(height levels)があるか・面の数を調べる
import re, requests, sys, os
sys.path.insert(0, "tools"); import ukmo_build as ub
S = requests.Session()
run = next(r for r in ub.list_runs(2) if ub.run_ready(r)); pre = f"{ub.PREFIX}/{run}/"
u = f"{ub.S3}/?list-type=2&prefix={pre}&max-keys=1000"
t = S.get(u, timeout=60).text; ks = re.findall(r"<Key>([^<]+)</Key><LastModified>[^<]+</LastModified><ETag>[^<]+</ETag><Size>(\d+)</Size>", t)
names = sorted({re.sub(r"^.*PT\d{4}H00M-", "", k).replace(".nc", "") for k, _ in ks}); print(run, len(ks), "個。要素:"); print("\n".join(names))
hk = [k for k, _ in ks if "height_levels" in k and "PT0006" in k]
print("高さの面の例", hk[:5])
if hk:
    import xarray as xr
    p = "/tmp/h.nc"; open(p, "wb").write(S.get(f"{ub.S3}/{hk[0]}", timeout=300).content)
    with xr.open_dataset(p, engine="h5netcdf") as ds:
        print(ds)
        for c in ds.coords:
            if "height" in c: print(c, ds[c].values.tolist())
