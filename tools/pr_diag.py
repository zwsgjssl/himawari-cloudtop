#!/usr/bin/env python3
# 2026-12-27 ユーザー「国際線の時、SIGMETとかwashingtonのSIGWXとか出せる？」
#   → aviationweather.gov(公開)で、WAFC の SIGWX の図・データと、米国内の SIGMET がどこから取れるかを確かめる(読むだけ。何も書き込まない)。
#   1) 図のページ(/graphics/)と SigWx のページ(/sigwx/)が読み込む JS から、図の URL の作り方・データの取り先を探す
#   2) 決まりのある API(isigmet = 世界の国際 SIGMET、airsigmet = 米国内)の今の中身の数
import re, time, json, os, sys, requests
from collections import Counter
UA = {"User-Agent": "skai-diag/1.0 (personal, non-commercial)"}
B = "https://aviationweather.gov"
os.makedirs("out", exist_ok=True)

def get(u, quiet=False):
    time.sleep(1.0)
    try:
        r = requests.get(u, headers=UA, timeout=40)
    except Exception as e:
        print("  失敗", u, repr(e)[:160])
        return None
    if not quiet:
        print(f"  {r.status_code} {len(r.content):>8}B {r.headers.get('content-type', '')[:40]} lm={r.headers.get('last-modified', '')} {u}")
    return r

print("== 1) ページと JS ==")
seen, queue = {}, []
for p in ("/graphics/", "/sigwx/", "/data/api/"):
    r = get(B + p)
    if r is None or r.status_code != 200:
        continue
    html = r.text
    if p == "/data/api/":
        for m in sorted(set(re.findall(r'''["'(]([^"'()\s]*\.(?:ya?ml|json))["')]''', html)))[:20]:
            print("   api の資料:", m)
        for m in sorted(set(re.findall(r'/api/[a-z]+/[a-z]*', html)))[:60]:
            print("   ", m)
    for m in re.findall(r'''(?:src|href)=["']([^"']+\.(?:js|mjs))["']''', html):
        queue.append(requests.compat.urljoin(B + p, m))
print("  最初の JS", len(queue))
KW = re.compile(r'sigwx|/swh|/swm|products/sw|PG[A-Z]E[0-9][0-9]|iwxxm', re.I)
ctx, n = [], 0
while queue and n < 90:
    u = queue.pop(0)
    if u in seen:
        continue
    seen[u] = 1
    n += 1
    r = get(u, quiet=True)
    if r is None or r.status_code != 200:
        print("  JS 取れない", r.status_code if r is not None else "", u)
        continue
    t = r.text
    for m in set(re.findall(r'''["'`](\.{0,2}/?[A-Za-z0-9_./-]+\.js)["'`]''', t)):
        for v in (requests.compat.urljoin(u, m), B + "/" + m.lstrip("./")):
            if v.startswith(B) and v not in seen and v not in queue:
                queue.append(v)
    hits = [m.start() for m in KW.finditer(t)]
    print(f"  JS {len(t):>8}字 当たり {len(hits):>3} {u}")
    last = -999
    for h in hits:
        if h - last < 260:
            continue
        last = h
        ctx.append((u.rsplit("/", 1)[-1], t[max(0, h - 240):h + 420].replace("\n", " ")))
print("\n== JS の中の SIGWX のまわり(", len(ctx), "か所。多いときは先の 140) ==")
for nm, s in ctx[:140]:
    print("[" + nm + "]", s)
    print("--")

print("\n== 2) 決まりのある API ==")
for ep in ("isigmet?format=json", "airsigmet?format=json"):
    r = get(B + "/api/data/" + ep)
    if r is None:
        continue
    try:
        j = r.json()
    except Exception:
        print("   JSON でない:", r.text[:300])
        continue
    print("   件数", len(j))
    if not j:
        continue
    print("   キー:", sorted(j[0].keys()))
    if ep.startswith("isig"):
        print("   FIR:", dict(Counter((x.get("firId") or x.get("icaoId") or "?") for x in j).most_common(120)))
        print("   種類:", dict(Counter(x.get("hazard") for x in j)))
        print("   形(coords)の無い物:", sum(1 for x in j if not x.get("coords")))
    else:
        print("   種類:", dict(Counter((x.get("airSigmetType"), x.get("hazard")) for x in j)))
        for x in j[:2]:
            print("   例:", json.dumps(x)[:900])
