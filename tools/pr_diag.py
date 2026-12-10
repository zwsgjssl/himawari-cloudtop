#!/usr/bin/env python3
# 2026-12-11 ICON・ECMWF・GFS のデータの形を調べる(2 回目: DWD の場所)
import re, requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (himawari-cloudtop research)"
def ls(u):
    r = S.get(u, timeout=60); return (r.status_code, re.findall(r'href="([^"?][^"]*)"', r.text)[:80])
for u in ["https://opendata.dwd.de/", "https://opendata.dwd.de/weather/", "https://opendata.dwd.de/weather/nwp/", "https://opendata.dwd.de/weather/nwp/icon/", "https://opendata.dwd.de/weather/nwp/icon/grib/"]:
    print(u, ls(u))
for h in ["00", "06", "12", "18"]:
    st, f = ls(f"https://opendata.dwd.de/weather/nwp/icon/grib/{h}/"); print(h, st, f[:60])
st, f = ls("https://opendata.dwd.de/weather/nwp/icon/grib/00/t/"); print("t", st, len(f), [x for x in f if "pressure" in x][:3])
pl = sorted({int(m) for x in f for m in re.findall(r"_(\d+)_T\.grib2", x) if "pressure-level" in x}); print("気圧面", pl)
def s3(bucket, prefix, region):
    u = f"https://{bucket}.s3.{region}.amazonaws.com/?list-type=2&prefix={prefix}&max-keys=200&delimiter=/"
    t = S.get(u, timeout=60).text
    return re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", t)[:40] or re.findall(r"<Prefix>([^<]+)</Prefix>", t)[:40]
for p in ["", "20261125/", "20261125/00z/", "20261125/00z/ifs/", "20261125/00z/ifs/0p25/", "20261125/00z/ifs/0p25/oper/"]:
    print("ECMWF", p, s3("ecmwf-forecasts", p, "eu-central-1"))
print("GFS", s3("noaa-gfs-bdp-pds", "gfs.20261125/00/atmos/gfs.t00z.pgrb2.0p25.f00", "us-east-1"))
x = S.get("https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.20261125/00/atmos/gfs.t00z.pgrb2.0p25.f006.idx", timeout=60).text.splitlines()
print("GFS idx", len(x)); print("\n".join(l for l in x if ":TMP:" in l and " mb:" in l))
