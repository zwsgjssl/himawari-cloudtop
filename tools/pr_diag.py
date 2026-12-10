#!/usr/bin/env python3
# 2026-12-11 ICON(DWD の新しい場所 weather/nwp/v1/)と ECMWF 0p1 の形を調べる
import re, requests, json
S = requests.Session()
def ls(u):
    r = S.get(u, timeout=60); return (r.status_code, re.findall(r'href="([^"?][^"]*)"', r.text)[:120], r.text[:300] if not re.findall(r'href=', r.text) else "")
B = "https://opendata.dwd.de/weather/nwp/v1/"
st, f, t = ls(B); print("v1", st, f, t)
for x in f:
    if x.startswith(".."): continue
    st2, f2, t2 = ls(B + x); print(" ", x, st2, f2[:40], t2[:200])
    for y in f2[:6]:
        if y.startswith(".."): continue
        st3, f3, t3 = ls(B + x + y); print("    ", y, st3, f3[:30], t3[:200])
def s3(bucket, prefix, region):
    u = f"https://{bucket}.s3.{region}.amazonaws.com/?list-type=2&prefix={prefix}&max-keys=10&delimiter=/"
    t = S.get(u, timeout=60).text
    return re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", t)[:10] or re.findall(r"<Prefix>([^<]+)</Prefix>", t)[:40]
k = s3("ecmwf-forecasts", "20261125/00z/ifs/0p1/oper/20261125000000-6h", "eu-central-1"); print("ECMWF 0p1", k)
k2 = s3("ecmwf-forecasts", "20261125/00z/ifs/0p25/oper/20261125000000-6h", "eu-central-1"); print("ECMWF 0p25", k2)
for kk in (k, k2):
    ix = [a for a, b in kk if a.endswith(".index")]
    if ix:
        L = [json.loads(l) for l in S.get("https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/" + ix[0], timeout=60).text.splitlines()]
        pl = [l for l in L if l.get("levtype") == "pl"]; print(ix[0], "pl の要素", sorted({l["param"] for l in pl}), "面", sorted({int(l["levelist"]) for l in pl}), "例", pl[0])
