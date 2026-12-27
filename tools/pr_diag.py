#!/usr/bin/env python3
# 2026-12-27 ユーザー「国際線の時、SIGMETとかwashingtonのSIGWXとか出せる？」の続き
#   → aviationweather.gov の API の資料で isigmet・airsigmet に「廃止予定」の印が付き、新しく sigmet(米国内の書き方の物も入る)ができていた。
#     新しい sigmet の中身の形と数を、今の isigmet・airsigmet と比べる(読むだけ。何も書き込まない)。
import re, time, json, os, sys, requests
from collections import Counter
UA = {"User-Agent": "skai-diag/1.0 (personal, non-commercial)"}
B = "https://aviationweather.gov"
os.makedirs("out", exist_ok=True)

def get(u):
    time.sleep(1.0)
    try:
        r = requests.get(u, headers=UA, timeout=40)
    except Exception as e:
        print("  失敗", u, repr(e)[:160])
        return None
    print(f"  {r.status_code} {len(r.content):>8}B {r.headers.get('content-type', '')[:32]} {u.replace(B, '')}")
    return r

print("== 資料(OpenAPI)の sigmet のところ ==")
r = get(B + "/data/schema/openapi.yaml")
if r is not None and r.status_code == 200:
    t = r.text
    for key in ("/api/data/airsigmet:", "/api/data/isigmet:", "/api/data/sigmet:"):
        i = t.find(key)
        print("  ", re.sub(r"[ \t]+", " ", t[i:i + 1500]) if i >= 0 else key + " なし")
        print("   ----")
    for nm in ("SigmetJSON", "SigmetGeoJSON"):
        i = t.find("\n    " + nm + ":")
        print("   schema", nm, ":", re.sub(r"\s+", " ", t[i:i + 2200]) if i >= 0 else "なし")

print("\n== 中身 ==")
res = {}
for ep in ("sigmet", "isigmet", "airsigmet"):
    r = get(B + "/api/data/" + ep + "?format=json")
    if r is None:
        continue
    try:
        j = r.json()
    except Exception:
        print("     JSON でない:", re.sub(r"\s+", " ", r.text[:300]))
        continue
    res[ep] = j
    print("     件数", len(j))
    if not (isinstance(j, list) and j):
        continue
    keys = Counter()
    for x in j:
        keys.update(x.keys())
    print("     キー:", dict(keys))
    for k in ("hazard", "qualifier", "airSigmetType", "type", "sigmetType", "format", "icaoId"):
        if k in keys:
            print("     ", k, ":", dict(Counter(str(x.get(k)) for x in j).most_common(40)))
    for k in ("firId",):
        if k in keys:
            print("     ", k, ":", dict(Counter(str(x.get(k)) for x in j).most_common(150)))
    cs = [x.get("coords") for x in j]
    print("      coords の形:", dict(Counter(("無し" if not c else ("入れ子" if isinstance(c[0], list) else "一重") + ("・点が辞書" if isinstance((c[0][0] if isinstance(c[0], list) else c[0]), dict) else "")) for c in cs)))
    for x in j[:1]:
        print("      例:", json.dumps(x, ensure_ascii=False)[:1100])
if "sigmet" in res and isinstance(res["sigmet"], list):
    us = [x for x in res["sigmet"] if str(x.get("icaoId", "")).startswith("K") and not str(x.get("firId", "")).startswith(("KZAK", "KZWY", "KZMA", "KZHU"))]
    print("   sigmet のうち icaoId が K で始まる物", len(us))
    for x in us[:3]:
        print("      例:", json.dumps(x, ensure_ascii=False)[:900])
