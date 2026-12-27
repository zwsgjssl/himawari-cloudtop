#!/usr/bin/env python3
# 2026-12-27 ユーザー「VAACの情報も入れたい。噴煙の情報とOrange以上を火山名と一緒に表示。」
#   → 世界の VAAC の VAA(航空路火山灰情報の本文)と、火山のカラーコード(Aviation Colour Code)を取れる公開の取り先を探す(読むだけ。何も書き込まない)。
import re, time, json, os, sys, requests
UA = {"User-Agent": "skai-diag/1.0 (personal, non-commercial)"}
os.makedirs("out", exist_ok=True)

def get(u, show=True, **kw):
    time.sleep(1.0)
    try:
        r = requests.get(u, headers=UA, timeout=40, **kw)
    except Exception as e:
        print("  失敗", u, repr(e)[:200])
        return None
    if show:
        print(f"  {r.status_code} {len(r.content):>8}B {r.headers.get('content-type', '')[:32]} lm={r.headers.get('last-modified', '')} {u}")
    return r

def text_of(html):
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    t = re.sub(r"(?i)<br\s*/?>|</p>|</tr>|</div>|</li>|</h\d>", "\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"[ \t]+", " ", t)

print("== A) 東京 VAAC(気象庁) ==")
for base in ("https://www.data.jma.go.jp/vaac/data/", "https://ds.data.jma.go.jp/svd/vaac/data/"):
    r = get(base)
    if r is None or r.status_code != 200:
        continue
    r.encoding = r.apparent_encoding or "utf-8"
    hs = sorted(set(re.findall(r'''(?i)href=["']?([^"'\s>]+)''', r.text)))
    print("   リンク", len(hs), ":", [h for h in hs if not h.startswith(("#", "javascript"))][:80])
    for sub in ("vaac_list.html", "index.html", "Inquiry/vaac_list.html", "vaac_list_en.html"):
        r2 = get(requests.compat.urljoin(base, sub))
        if r2 is None or r2.status_code != 200:
            continue
        r2.encoding = r2.apparent_encoding or "utf-8"
        hs2 = re.findall(r'''(?i)href=["']?([^"'\s>]+)''', r2.text)
        tx = [h for h in hs2 if "Text" in h or "text" in h]
        print("   ", sub, "リンク", len(hs2), "・本文へのリンク", len(tx), tx[:25])
        print("    中身の頭:", re.sub(r"\s+", " ", text_of(r2.text))[:1500])
        for h in tx[:4]:
            r3 = get(requests.compat.urljoin(r2.url, h))
            if r3 is not None and r3.status_code == 200:
                r3.encoding = r3.apparent_encoding or "utf-8"
                print("   ----\n" + "\n".join(l.rstrip() for l in text_of(r3.text).splitlines() if l.strip())[:1800])
    break

print("\n== B) 米国の気象通報の置き場(世界の FV 電文) ==")
r = get("https://tgftp.nws.noaa.gov/data/raw/fv/")
names = []
if r is not None and r.status_code == 200:
    rows = re.findall(r'href="([^"]+\.txt)"[^\n]*?(\d{2}-\w{3}-\d{4} \d{2}:\d{2})\s+(\S+)', r.text)
    print("   ファイル", len(rows))
    for nm, dt, sz in rows:
        print("    ", nm, dt, sz)
    names = [x[0] for x in rows]
shown = 0
for nm in names:
    if shown >= 30:
        break
    r = get("https://tgftp.nws.noaa.gov/data/raw/fv/" + nm, show=False)
    if r is None or r.status_code != 200:
        continue
    shown += 1
    t = r.text.replace("\r", "")
    print("   ---- " + nm + " (" + r.headers.get("last-modified", "") + ")")
    print("\n".join(("    " + l) for l in t.splitlines()[:26]))

print("\n== C) 米国の通報 API(VAA) ==")
r = get("https://api.weather.gov/products/types/VAA")
try:
    g = r.json().get("@graph", [])
    print("   件数", len(g), [(x.get("issuingOffice"), x.get("wmoCollectiveId"), x.get("issuanceTime")) for x in g[:12]])
except Exception as e:
    print("   読めない", repr(e)[:120], (r.text[:200] if r is not None else ""))

print("\n== D) カラーコードの取り先 ==")
r = get("https://volcanoes.usgs.gov/hans-public/api/volcano/getElevatedVolcanoes")
try:
    j = r.json()
    print("   USGS 件数", len(j))
    for x in j[:30]:
        print("    ", json.dumps(x, ensure_ascii=False)[:420])
except Exception as e:
    print("   読めない", repr(e)[:120], (r.text[:300] if r is not None else ""))
r = get("https://api.geonet.org.nz/volcano/val")
try:
    j = r.json()
    print("   GeoNet:", [(f["properties"].get("volcanoTitle"), f["properties"].get("level"), f["properties"].get("acc"), f["geometry"]["coordinates"]) for f in j.get("features", [])])
except Exception as e:
    print("   読めない", repr(e)[:120], (r.text[:300] if r is not None else ""))
for u in ("http://www.kscnet.ru/ivs/kvert/index?lang=en", "https://magma.esdm.go.id/v1/vona", "https://www.data.jma.go.jp/vaac/data/vona.html"):
    r = get(u)
    if r is None or r.status_code != 200:
        continue
    r.encoding = r.apparent_encoding or "utf-8"
    t = re.sub(r"\s+", " ", text_of(r.text))
    for m in list(re.finditer(r"(?i)colou?r code|ORANGE|\bRED\b", t))[:6]:
        print("    [..]", t[max(0, m.start() - 160):m.start() + 240])
