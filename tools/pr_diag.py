#!/usr/bin/env python3
# 2026-12-27 ユーザー「国際線の時、SIGMETとかwashingtonのSIGWXとか出せる？」の続き
#   → aviationweather.gov の API の案内が「/api/site の下」に変わっていた。今アプリが使っている /api/data(METAR・TAF・SIGMET)が
#     いつまで使えるか、新しい道が同じ中身を返すかを確かめる(読むだけ。何も書き込まない)。
import re, time, json, os, sys, requests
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
    for k in ("deprecation", "sunset", "warning", "link", "x-api-warn"):
        if r.headers.get(k):
            print("     ヘッダ", k, "=", r.headers.get(k)[:200])
    return r

print("== OpenAPI ==")
r = get(B + "/data/schema/openapi.yaml")
if r is not None and r.status_code == 200:
    t = r.text
    i = t.find("servers:")
    print("   servers:", re.sub(r"\s+", " ", t[i:i + 300]) if i >= 0 else "なし")
    print("   paths:", re.findall(r"(?m)^  (/[A-Za-z0-9_/{}\-]+):", t))
    for m in re.finditer(r"(?i)deprecat|sunset|retire|/api/data", t):
        print("   [yaml]", re.sub(r"\s+", " ", t[max(0, m.start() - 150):m.start() + 220]))
    j = t.find("info:")
    print("   info:", re.sub(r"\s+", " ", t[j:j + 500]) if j >= 0 else "")

print("\n== 道の比べ ==")
for path in ("/api/data/isigmet?format=json", "/api/site/isigmet?format=json", "/api/data/metar?ids=RJTT&format=json", "/api/site/metar?ids=RJTT&format=json",
             "/api/data/taf?ids=RJTT&format=json", "/api/site/taf?ids=RJTT&format=json", "/api/data/airsigmet?format=json", "/api/site/airsigmet?format=json"):
    r = get(B + path)
    if r is None:
        continue
    try:
        j = r.json()
        print("     件数", len(j) if isinstance(j, list) else type(j).__name__, "・キー", sorted(j[0].keys())[:8] if isinstance(j, list) and j and isinstance(j[0], dict) else "")
    except Exception:
        print("     JSON でない:", re.sub(r"\s+", " ", r.text[:240]))

print("\n== お知らせ ==")
r = get(B + "/tools/status/")
if r is not None and r.status_code == 200:
    for m in re.finditer(r"(?i)api/data|api/site|deprecat|retire|discontinu", r.text):
        print("   [status]", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text[max(0, m.start() - 300):m.start() + 400])))
        print("   --")
