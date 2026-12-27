#!/usr/bin/env python3
# 2026-12-27 ユーザー「VAACの情報も入れたい。噴煙の情報とOrange以上を火山名と一緒に表示。」
#   → 読み方(パーサ)を作るための見本を集める(読むだけ。何も書き込まない。どれも公開の電文・公開のページ)。
#   1) 米国の気象通報の置き場にある世界の VAA(FV 電文)ぜんぶ  2) 東京 VAAC の一覧と本文  3) カラーコードの取り先(USGS・GeoNet・KVERT・インドネシア)
import re, time, json, os, sys, requests
UA = {"User-Agent": "skai-diag/1.0 (personal, non-commercial)"}
os.makedirs("out/fv", exist_ok=True)

def get(u, show=True, **kw):
    time.sleep(0.8)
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
    return re.sub(r"[ \t]+", " ", t.replace("&nbsp;", " ").replace("&amp;", "&"))

print("== 1) FV 電文 ==")
B = "https://tgftp.nws.noaa.gov/data/raw/fv/"
r = get(B)
if r is not None and r.status_code == 200:
    open("out/fv/_index.html", "wb").write(r.content)
    print("   一覧の 1 行の形:", re.sub(r"\s+", " ", r.text[r.text.find("fvak21.pawu..txt") - 120:r.text.find("fvak21.pawu..txt") + 220]))
    names = re.findall(r'href="([^"/]+\.txt)"', r.text)
    n = 0
    for nm in names:
        q = get(B + nm, show=False)
        if q is None or q.status_code != 200:
            print("   取れない", nm, q.status_code if q is not None else "")
            continue
        open("out/fv/" + nm, "wb").write(q.content)
        n += 1
    print("   置いた", n, "/", len(names))

print("\n== 2) 東京 VAAC ==")
T = "https://www.data.jma.go.jp/vaac/data/"
r = get(T + "vaac_list.html")
if r is not None and r.status_code == 200:
    open("out/tokyo_list.html", "wb").write(r.content)
    r.encoding = "utf-8"
    i = r.text.find("TextData/")
    print("   一覧の 1 行の形:", re.sub(r"\s+", " ", r.text[max(0, i - 700):i + 300]))
    seen = []
    for h in re.findall(r'''href=["']?(TextData/[^"'\s>]+)''', r.text):
        if h not in seen:
            seen.append(h)
    for h in seen[:10] + [x for x in seen if "_282" in x][:4]:
        q = get(T + h, show=False)
        if q is not None and q.status_code == 200:
            open("out/tokyo_" + h.rsplit("/", 1)[-1], "wb").write(q.content)
r = get(T + "vaac_darwin_list.html")
if r is not None and r.status_code == 200:
    print("   Darwin の控えの一覧:", re.sub(r"\s+", " ", text_of(r.text))[:500])

print("\n== 3) カラーコード ==")
H = "https://volcanoes.usgs.gov/hans-public/api/volcano/"
for ep in ("getElevatedVolcanoes", "getMonitoredVolcanoes", "getUSVolcanoes"):
    r = get(H + ep)
    try:
        j = r.json()
        open("out/usgs_" + ep + ".json", "wb").write(r.content)
        print("    件数", len(j), "・1 件目:", json.dumps(j[0], ensure_ascii=False)[:900])
    except Exception as e:
        print("    読めない", repr(e)[:100], (r.text[:200] if r is not None else ""))
r = get("https://api.geonet.org.nz/volcano/val")
if r is not None and r.status_code == 200:
    open("out/geonet_val.json", "wb").write(r.content)
for base in ("http://www.kscnet.ru/ivs/kvert/", "https://www.kscnet.ru/ivs/kvert/", "http://kvert.febras.net/"):
    r = get(base + ("index?lang=en" if "kscnet" in base else ""))
    if r is None or r.status_code != 200:
        continue
    r.encoding = r.apparent_encoding or "utf-8"
    hs = sorted(set(re.findall(r'''(?i)href=["']?([^"'\s>]+)''', r.text)))
    cands = [h for h in hs if re.search(r"(?i)colou?r|van|vona", h)]
    print("   KVERT のリンク(色・VAN):", cands[:30])
    open("out/kvert_index.html", "wb").write(r.content)
    for h in cands[:6]:
        u = requests.compat.urljoin(r.url, h)
        q = get(u)
        if q is None or q.status_code != 200:
            continue
        q.encoding = q.apparent_encoding or "utf-8"
        nm = re.sub(r"[^A-Za-z0-9]+", "_", h)[-40:]
        open("out/kvert_" + nm + ".html", "wb").write(q.content)
        t = re.sub(r"\s+", " ", text_of(q.text))
        k = t.lower().find("sheveluch")
        print("     ", h, "→", t[max(0, k - 300):k + 900] if k >= 0 else t[:600])
    break
r = get("https://magma.esdm.go.id/v1/vona")
if r is not None and r.status_code == 200:
    open("out/magma_vona.html", "wb").write(r.content)
    r.encoding = "utf-8"
    i = r.text.find("Orange")
    print("   インドネシアの 1 件の形:", re.sub(r"\s+", " ", r.text[max(0, i - 900):i + 900]))
