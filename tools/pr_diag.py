#!/usr/bin/env python3
# 2026-12-11 ECMWF の予報時刻の並び(0p1・0p25、00z・06z)と、GRIB を eccodes で読めるか
import re, requests, json, numpy as np
S = requests.Session()
def keys(prefix):
    out, tok = [], None
    while True:
        u = f"https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/?list-type=2&prefix={prefix}&max-keys=1000" + (f"&continuation-token={requests.utils.quote(tok)}" if tok else "")
        t = S.get(u, timeout=60).text; out += re.findall(r"<Key>([^<]+)</Key>", t)
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", t)
        if not m: return out
        tok = m.group(1)
for res in ["0p1", "0p25"]:
    for h in ["00z", "06z"]:
        k = keys(f"20261125/{h}/ifs/{res}/oper/"); st = sorted({int(m) for x in k for m in re.findall(r"-(\d+)h-oper-fc", x)}); print(res, h, len(k), "予報時刻", st[:30], "…", st[-3:])
import eccodes
ix = [json.loads(l) for l in S.get("https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/20261125/00z/ifs/0p1/oper/20261125000000-6h-oper-fc-pl.index", timeout=60).text.splitlines()]
e = [l for l in ix if l["param"] == "t" and l["levelist"] == "300"][0]
b = S.get("https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/20261125/00z/ifs/0p1/oper/20261125000000-6h-oper-fc-pl.grib2", headers={"Range": f"bytes={e['_offset']}-{e['_offset'] + e['_length'] - 1}"}, timeout=60).content
g = eccodes.codes_new_from_message(b); v = eccodes.codes_get_values(g)
print("0p1 t300", len(b), "バイト", [eccodes.codes_get(g, k) for k in ("Ni", "Nj", "latitudeOfFirstGridPointInDegrees", "longitudeOfFirstGridPointInDegrees", "latitudeOfLastGridPointInDegrees", "longitudeOfLastGridPointInDegrees", "iDirectionIncrementInDegrees")], float(v.min()), float(v.max()))
