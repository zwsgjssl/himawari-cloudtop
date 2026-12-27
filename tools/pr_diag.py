#!/usr/bin/env python3
# 2026-12-27 ユーザー「vaacだとsheveluch 赤でないのにsigwxもオンにすると出る」
#   → いまの本物の VAA(世界の FV 電文・東京 VAAC)と SIGWX の火山の一覧を、アプリの Worker が取りに行くのと同じ形で集める(読むだけ。どれも公開の電文・公開のページ)。
#     集めた物は out/ に置き、手元で Worker の読み方に通して、アプリの画面を作り直して確かめる。
import re, time, json, os, sys, requests, datetime as dt
UA = {"User-Agent": "skai-diag/1.0 (personal, non-commercial)"}
os.makedirs("out/fv", exist_ok=True); os.makedirs("out/sgx", exist_ok=True)
now = dt.datetime.now(dt.timezone.utc)
print("今", now.strftime("%Y-%m-%d %H:%MZ")); open("out/now.txt", "w").write(now.strftime("%Y-%m-%dT%H:%M:%SZ"))
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}

def get(u, show=True, wait=0.6):
    time.sleep(wait)
    try:
        r = requests.get(u, headers=UA, timeout=40)
    except Exception as e:
        print("  失敗", u, repr(e)[:160]); return None
    if show:
        print(f"  {r.status_code} {len(r.content):>7}B lm={r.headers.get('last-modified', '')} {u}")
    return r

print("== 1) FV 電文(更新が 30 時間以内) ==")
B = "https://tgftp.nws.noaa.gov/data/raw/fv/"
r = get(B)
if r is not None and r.status_code == 200:
    open("out/fv/_index.html", "wb").write(r.content)
    rows = []
    for m in re.finditer(r'href="([^"/]+\.txt)"[^\n]*?(\d{2})-(\w{3})-(\d{4}) (\d{2}):(\d{2})', r.text):
        if m.group(3) in MON:
            rows.append((dt.datetime(int(m.group(4)), MON[m.group(3)], int(m.group(2)), int(m.group(5)), int(m.group(6)), tzinfo=dt.timezone.utc), m.group(1)))
    rows.sort(reverse=True)
    use = [x for x in rows if (now - x[0]).total_seconds() <= 30*3600]
    print("   一覧", len(rows), "・30 時間以内", len(use))
    for t, nm in use[:40]:
        q = get(B + nm, show=False)
        if q is None or q.status_code != 200:
            print("   取れない", nm); continue
        open("out/fv/" + nm, "wb").write(q.content)
        tx = q.text
        vol = re.search(r"VOLCANO:\s*([^\n]+)", tx); dtg = re.search(r"DTG:\s*([^\n]+)", tx); psn = re.search(r"PSN:\s*([^\n]+)", tx); nxt = re.search(r"NXT ADVISORY:\s*([^\n=]+)", tx); obs = re.search(r"(?:OBS|EST) VA CLD:\s*([^\n]+)", tx)
        print("   ", t.strftime("%d %H:%MZ"), nm.ljust(18), (vol.group(1).strip() if vol else "?")[:26].ljust(26), (dtg.group(1).strip() if dtg else "?")[:15], "PSN", (psn.group(1).strip() if psn else "?")[:18].ljust(18), "| OBS", (obs.group(1).strip() if obs else "?")[:46].ljust(46), "| NXT", (nxt.group(1).strip() if nxt else "?")[:40])

print("\n== 2) 東京 VAAC(24 時間以内) ==")
T = "https://www.data.jma.go.jp/vaac/data/"
r = get(T + "vaac_list.html")
if r is not None and r.status_code == 200:
    open("out/tokyo_list.html", "wb").write(r.content); r.encoding = "utf-8"
    L = []
    for m in re.finditer(r'<td[^>]*>(\d{4})/(\d{2})/(\d{2}) (\d{2}):(\d{2}):\d{2}</td>\s*<td>[^<]*</td>\s*<td>([^<]*)</td>[\s\S]{0,400}?href="(TextData/[^"]+)"', r.text):
        L.append((dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)), tzinfo=dt.timezone.utc), m.group(6).strip(), m.group(7)))
    L.sort(reverse=True); seen = set(); n = 0
    for t, vol, h in L:
        if (now - t).total_seconds() > 24*3600 or vol in seen: continue
        seen.add(vol)
        if n >= 8: break
        n += 1
        q = get(T + h, show=False)
        if q is not None and q.status_code == 200:
            open("out/tokyo_" + h.rsplit("/", 1)[-1], "wb").write(q.content)
            print("   ", t.strftime("%d %H:%MZ"), vol.ljust(28), h.rsplit("/", 1)[-1])
    print("   一覧", len(L), "行・取った", n)

print("\n== 3) カラーコード ==")
for u, f in (("https://volcanoes.usgs.gov/hans-public/api/volcano/getElevatedVolcanoes", "usgs_elev.json"), ("https://api.geonet.org.nz/volcano/val", "geonet_val.json")):
    r = get(u)
    if r is not None and r.status_code == 200: open("out/" + f, "wb").write(r.content)

print("\n== 4) SIGWX(新しい回から。火山は全部の時刻、ほかの種類は 2 つの時刻だけ) ==")
A = "https://aviationweather.gov/data/products/autosigwx/"
runs = []
t0 = now.replace(minute=0, second=0, microsecond=0); t0 = t0 - dt.timedelta(hours=t0.hour % 6)
for k in range(4):
    runs.append(t0 - dt.timedelta(hours=6*k))
got_run = None
for run in runs:
    d = run.strftime("%Y%m%d"); hh = run.strftime("%H")
    r = get(f"{A}{d}/{d}_{hh}_F12_sigwx_hi_VOLC.geojson")
    if r is not None and r.status_code == 200:
        got_run = run; break
print("   使う回", got_run.strftime("%Y-%m-%d %HZ") if got_run else None)
if got_run:
    open("out/sgx/run.txt", "w").write(got_run.strftime("%Y-%m-%dT%H:%MZ"))
    d = got_run.strftime("%Y%m%d"); hh = got_run.strftime("%H")
    for f in range(6, 49, 3):
        r = get(f"{A}{d}/{d}_{hh}_F{f:02d}_sigwx_hi_VOLC.geojson", show=False)
        if r is None or r.status_code != 200:
            print("   F%02d VOLC 無し" % f, r.status_code if r is not None else ""); continue
        open(f"out/sgx/{d}_{hh}_F{f:02d}_sigwx_hi_VOLC.geojson", "wb").write(r.content)
        try:
            j = r.json(); print("   F%02d 有効 %s 火山 %d:" % (f, (got_run + dt.timedelta(hours=f)).strftime("%d %HZ"), len(j.get("features", []))), ", ".join("%s(%.2f,%.2f)" % ((x.get("properties") or {}).get("name"), x["geometry"]["coordinates"][1], x["geometry"]["coordinates"][0]) for x in j.get("features", []))[:600])
        except Exception as e:
            print("   読めない", repr(e)[:80])
    # 今に近い 2 つの有効時刻は、ほかの種類も(画面を作り直すため)
    fs = sorted(range(6, 49, 3), key=lambda f: abs((got_run + dt.timedelta(hours=f) - now).total_seconds()))[:2]
    for f in fs:
        for kind in ("JET", "TURB", "CB", "TROP", "TC", "RAD"):
            r = get(f"{A}{d}/{d}_{hh}_F{f:02d}_sigwx_hi_{kind}.geojson", show=False)
            if r is not None and r.status_code == 200:
                open(f"out/sgx/{d}_{hh}_F{f:02d}_sigwx_hi_{kind}.geojson", "wb").write(r.content)
            else:
                print("   F%02d %s 無し" % (f, kind))
    print("   全部の種類を取った時刻: F" + ", F".join("%02d" % f for f in fs))
