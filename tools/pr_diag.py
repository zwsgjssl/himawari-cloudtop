#!/usr/bin/env python3
# 2026-12-27 ユーザー「国際線の時、SIGMETとかwashingtonのSIGWXとか出せる？」
#   → aviationweather.gov(公開)の WAFS SIGWX の中身を確かめる(読むだけ。何も書き込まない)。
#   前の回で分かった事: SigWx のページは /data/products/autosigwx/<日>/<日>_<回>_F<時間>_sigwx_hi_<種類>.geojson を読んでいる。
#   図のページ(/graphics/)は swh/…_sigwx_hi_<区域>.gif(区域 a b1 f h i j m)と autosigwx/…_sigwx_hi_<区域>.png。
#   1) 図のページの JS の頭(URL の頭・日付の変数)  2) GeoJSON がどの回・どの時間まであるか、中身の形  3) 図を 2〜3 枚 out/ に置いて見る
import re, time, json, os, sys, datetime, requests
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
        print(f"  {r.status_code} {len(r.content):>8}B {r.headers.get('content-type', '')[:32]} lm={r.headers.get('last-modified', '')} {u.replace(B, '')}")
    return r

print("== 1) 図のページの JS ==")
r = get(B + "/graphics/")
m = re.search(r'src=["\']?(/assets/graphics-[A-Za-z0-9_\-]+\.js)', r.text if r is not None else "")
if m:
    t = get(B + m.group(1)).text
    i = t.find("SigWx - mid level")
    print("   頭:", re.sub(r"\s+", " ", t[:1500]))
    print("   mid の手前:", re.sub(r"\s+", " ", t[max(0, i - 1800):i + 200]))
    for x in re.finditer(r"data/products|autosigwx", t):
        print("   [products]", re.sub(r"\s+", " ", t[max(0, x.start() - 200):x.start() + 260]))

print("\n== 2) SIGWX の GeoJSON ==")
KINDS = ["JET", "TURB", "CB", "ICING", "TROP", "TC", "VOLC", "RAD"]
now = datetime.datetime.now(datetime.timezone.utc)
base = now.replace(minute=0, second=0, microsecond=0)
base -= datetime.timedelta(hours=base.hour % 6)
print("   今", now.strftime("%Y-%m-%d %H:%MZ"))
found = None
for back in (0, 6, 12, 18):
    it = base - datetime.timedelta(hours=back)
    d, h = it.strftime("%Y%m%d"), it.strftime("%H")
    r = get(f"{B}/data/products/autosigwx/{d}/{d}_{h}_F24_sigwx_hi_JET.geojson")
    if r is not None and r.status_code == 200:
        found = found or it
        if back >= 6:
            break
if not found:
    print("   GeoJSON が見つからない")
else:
    it = found
    d, h = it.strftime("%Y%m%d"), it.strftime("%H")
    print("   使う回:", d, h + "Z")
    have = []
    for fh in (3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 36, 39, 42, 45, 48, 51):
        r = get(f"{B}/data/products/autosigwx/{d}/{d}_{h}_F{fh:02d}_sigwx_hi_TURB.geojson", quiet=True)
        ok = r is not None and r.status_code == 200
        have.append((fh, r.status_code if r is not None else None, len(r.content) if ok else 0, r.headers.get("last-modified", "") if ok else ""))
    print("   TURB の予想時間ごと(時間, HTTP, バイト, 更新):", have)
    for fh in (12, 24):
        for k in KINDS:
            r = get(f"{B}/data/products/autosigwx/{d}/{d}_{h}_F{fh:02d}_sigwx_hi_{k}.geojson")
            if r is None or r.status_code != 200:
                continue
            if fh == 24:
                open(f"out/sigwx_F24_{k}.geojson", "wb").write(r.content)
            try:
                j = r.json()
            except Exception:
                print("     JSON でない:", r.text[:200])
                continue
            fs = j.get("features", []) if isinstance(j, dict) else []
            top = {kk: (v if not isinstance(v, (list, dict)) else type(v).__name__) for kk, v in j.items() if kk != "features"} if isinstance(j, dict) else {}
            print(f"     F{fh:02d} {k}: 地物 {len(fs)}・形 {dict(Counter((f.get('geometry') or {}).get('type') for f in fs))}・頭 {json.dumps(top, ensure_ascii=False)[:300]}")
            keys = Counter()
            for f in fs:
                keys.update((f.get("properties") or {}).keys())
            print("       属性:", dict(keys))
            for f in fs[:3]:
                g = f.get("geometry") or {}
                c = json.dumps(g.get("coordinates"))[:160]
                print("       例:", json.dumps(f.get("properties"), ensure_ascii=False)[:420], "|", g.get("type"), c)

print("\n== 3) 図(静止画) ==")
pk = None
for cand in ("00", "06", "12", "18"):
    pk = pk or cand
for name in ("swh/00_sigwx_hi_m.gif", "swh/12_sigwx_hi_m.gif", "swh/12_sigwx_hi_i.gif", "swh/12_sigwx_hi_h.gif", "swm/12_sigwx_mid_nat.gif",
             "autosigwx/12_sigwx_hi_M.png", "autosigwx/00_sigwx_hi_M.png", "autosigwx/12_sigwx_hi_I.png"):
    r = get(B + "/data/products/" + name)
    if r is not None and r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
        open("out/" + name.replace("/", "_"), "wb").write(r.content)
