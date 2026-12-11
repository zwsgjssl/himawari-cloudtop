#!/usr/bin/env python3
# 2026-12-11 GFS の pgrb2b(追加の気圧面)にどの面があるか・UKMET の気圧面の全部
import re, requests, sys
sys.path.insert(0, "tools"); import ukmo_build as ub
S = requests.Session()
x = S.get("https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.20261125/00/atmos/gfs.t00z.pgrb2b.0p25.f006.idx", timeout=60).text.splitlines()
for v in ("TMP", "UGRD", "SPFH", "RH"): print("GFS pgrb2b", v, sorted({float(l.split(":")[4].split()[0]) for l in x if l.split(":")[3] == v and l.split(":")[4].endswith(" mb")}))
run = next(r for r in ub.list_runs(2) if ub.run_ready(r))
k = ub.key_of(run, 6, ub.FILES["T"]); import xarray as xr
open("/tmp/t.nc", "wb").write(S.get(f"{ub.S3}/{k}", timeout=300).content)
with xr.open_dataset("/tmp/t.nc", engine="h5netcdf") as ds: print("UKMET 気圧面", [c for c in ds.coords], [ds[c].values.tolist() for c in ds.coords if "press" in c])
