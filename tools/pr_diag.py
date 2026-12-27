#!/usr/bin/env python3
# 2026-12-27 SIGWX の乱気流の範囲(公開の GeoJSON)を、同じ回の全部の予想時間で並べて見る(読むだけ)。
#   有効 03Z(F09)のデータに、00Z(F06)にはある北太平洋の大きな MOD の範囲が入っていなかった → その時間だけの事か、3 時間おきの中間の時間はいつもそうなのかを確かめる。
import time, json, requests, datetime as dt
UA = {"User-Agent": "skai-diag/1.0 (personal, non-commercial)"}
A = "https://aviationweather.gov/data/products/autosigwx/"
now = dt.datetime.now(dt.timezone.utc); print("今", now.strftime("%Y-%m-%d %H:%MZ"))
def get(u):
    time.sleep(0.7)
    try: return requests.get(u, headers=UA, timeout=40)
    except Exception as e: print("  失敗", u, repr(e)[:120]); return None
def inside(ring, lon, lat):
    # 点が輪の中か(経度は輪の最初の点に近い側へ寄せる)
    x0 = ring[0][0]; lon = lon + 360*round((x0 - lon)/360.0); c = False; n = len(ring)
    for i in range(n):
        x1, y1 = ring[i][0], ring[i][1]; x2, y2 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1)*(lat - y1)/(y2 - y1 + 1e-12) + x1: c = not c
    return c
PTS = [("北太平洋 40N180", 180, 40), ("北太平洋 45N160E", 160, 45), ("北太平洋 45N150W", -150, 45), ("日本 35N140E", 140, 35), ("北大西洋 50N30W", -30, 50), ("欧州 50N10E", 10, 50)]
t0 = now.replace(minute=0, second=0, microsecond=0); t0 = t0 - dt.timedelta(hours=t0.hour % 6)
runs = [t0 - dt.timedelta(hours=6*k) for k in range(4)]; used = 0
for run in runs:
    d = run.strftime("%Y%m%d"); hh = run.strftime("%H")
    r = get(f"{A}{d}/{d}_{hh}_F12_sigwx_hi_TURB.geojson")
    if r is None or r.status_code != 200:
        print("回", run.strftime("%d %HZ"), "まだ無い", r.status_code if r is not None else ""); continue
    used += 1; print("== 回", run.strftime("%Y-%m-%d %HZ"), "==")
    for f in range(6, 49, 3):
        r = get(f"{A}{d}/{d}_{hh}_F{f:02d}_sigwx_hi_TURB.geojson")
        if r is None or r.status_code != 200:
            print("  F%02d 無し" % f); continue
        try: fs = r.json().get("features", [])
        except Exception as e: print("  F%02d 読めない" % f, repr(e)[:60]); continue
        mod = [x for x in fs if "mod" in str((x.get("properties") or {}).get("severity", "")).lower()]; sev = [x for x in fs if "sev" in str((x.get("properties") or {}).get("severity", "")).lower()]
        big = max([len(x["geometry"]["coordinates"][0]) for x in mod] or [0])
        hit = []
        for nm, lo, la in PTS:
            m = any(inside(x["geometry"]["coordinates"][0], lo, la) for x in mod if x["geometry"]["type"] == "Polygon"); s2 = any(inside(x["geometry"]["coordinates"][0], lo, la) for x in sev if x["geometry"]["type"] == "Polygon")
            hit.append(nm.split()[1] + ":" + ("M" if m else "-") + ("S" if s2 else "-"))
        print("  F%02d 有効 %s  MOD %2d・上の区分 %2d・MOD の一番大きい輪 %3d 点・%dB  %s" % (f, (run + dt.timedelta(hours=f)).strftime("%d %HZ"), len(mod), len(sev), big, len(r.content), " ".join(hit)))
    if used >= 2: break
