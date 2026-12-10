#!/usr/bin/env python3
# 2026-12-11 ユーザー「ecmwfとicfnのデータとも比較して精度の高いものを調べられる？」「よろしく」→ 取れるデータの形を調べる(ICON・ECMWF・GFS)
import re, requests
S = requests.Session()
def ls(u, pat=r'href="([^"?/][^"]*)"'):
    r = S.get(u, timeout=60); return re.findall(pat, r.text) if r.ok else [f"HTTP {r.status_code}"]
B = "https://opendata.dwd.de/weather/nwp/icon/grib/"
print("ICON 回:", ls(B))
d = ls(B + "00/"); print("ICON 00 の要素:", d)
for v in ["t/", "u/", "relhum/", "clat/", "clon/", "fi/"]:
    f = ls(B + "00/" + v); pl = sorted({int(m) for x in f for m in re.findall(r"_(\d+)_[A-Z_]+\.grib2", x) if "pressure-level" in x})
    print(v, len(f), "個。例:", f[:2], f[-1:], "気圧面:", pl[:40])
r = S.head(B + "00/t/" + [x for x in ls(B + "00/t/") if "pressure-level" in x][0]); print("大きさ", r.headers.get("Content-Length"))
def s3(bucket, prefix, region):
    u = f"https://{bucket}.s3.{region}.amazonaws.com/?list-type=2&prefix={prefix}&max-keys=60&delimiter=/"
    t = S.get(u, timeout=60).text
    return re.findall(r"<Key>([^<]+)</Key><LastModified>[^<]+</LastModified><ETag>[^<]+</ETag><Size>(\d+)</Size>", t) or re.findall(r"<Prefix>([^<]+)</Prefix>", t)[:30]
print("ECMWF 20261125:", s3("ecmwf-forecasts", "20261125/", "eu-central-1"))
print("ECMWF 20261125/00z:", s3("ecmwf-forecasts", "20261125/00z/", "eu-central-1"))
for p in ["20261125/00z/ifs/", "20261125/00z/ifs/0p25/", "20261125/00z/ifs/0p25/oper/"]:
    print(p, s3("ecmwf-forecasts", p, "eu-central-1")[:20])
print("GFS:", s3("noaa-gfs-bdp-pds", "gfs.20261125/00/atmos/gfs.t00z.pgrb2.0p25.f00", "us-east-1")[:12])
x = S.get("https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.20261125/00/atmos/gfs.t00z.pgrb2.0p25.f006.idx", timeout=60).text.splitlines()
print("GFS idx 行数", len(x)); print("\n".join(l for l in x if ":TMP:" in l and " mb:" in l))
