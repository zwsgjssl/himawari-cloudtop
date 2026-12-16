#!/usr/bin/env python3
# 2026-12-16 ユーザー「無料で取れるads-bのデータで日本全域をカバーできるのか」→ 今この時刻の日本付近の機数を、無料の 3 つ(adsb.lol・airplanes.live・adsb.fi)で数え、
#   1° の升ごとの数・高度ごと・地域ごとを比べる(機体の便名などは出さない。数だけ)
import requests, time, json, math, collections
S = requests.Session(); S.headers["User-Agent"] = "himawari-cloudtop coverage check"
PTS = [(lat, lon) for lat in (26, 30, 33, 36, 39, 42, 45) for lon in (124, 128, 132, 136, 140, 144)]
SRC = {"adsb.lol": "https://api.adsb.lol/v2/point/{la}/{lo}/250", "airplanes.live": "https://api.airplanes.live/v2/point/{la}/{lo}/250",
       "adsb.fi": "https://opendata.adsb.fi/api/v3/lat/{la}/lon/{lo}/dist/250"}
res = {}
# 2026-12-16 2 回目: OpenSky(名前なしで取れる範囲)も足す。airplanes.live は外す
del SRC["airplanes.live"]
try:
    r = S.get("https://opensky-network.org/api/states/all?lamin=24&lamax=46&lomin=122&lomax=148", timeout=60); j = r.json()
    ac = {}
    for v in j.get("states") or []:
        if v[6] is None or v[5] is None: continue
        ac[v[0]] = {"hex": v[0], "lat": v[6], "lon": v[5], "alt_baro": (round(v[7]/0.3048) if v[7] is not None else ("ground" if v[8] else None)), "seen_pos": (j["time"] - v[3]) if v[3] else 99}
    res["OpenSky"] = ac; print("OpenSky 機数", len(ac), "HTTP", r.status_code, flush=True)
except Exception as e: print("OpenSky 取れない", e)
for nm, u in SRC.items():
    ac = {}; err = 0
    for la, lo in PTS:
        try:
            r = S.get(u.format(la=la, lo=lo), timeout=30)
            if r.status_code == 429: time.sleep(5); r = S.get(u.format(la=la, lo=lo), timeout=30)
            j = r.json(); L = j.get("ac") or j.get("aircraft") or []
            for a in L:
                if a.get("lat") is None or a.get("hex") is None: continue
                ac[a["hex"]] = a
        except Exception as e: err += 1
        time.sleep(1.1)
    res[nm] = ac; print(nm, "機数", len(ac), "取れなかった点", err, flush=True)
JP = lambda a: 24 <= a["lat"] <= 46 and 122 <= a["lon"] <= 148
def alt(a): b = a.get("alt_baro"); return 0 if b == "ground" else (b if isinstance(b, (int, float)) else None)
U = {}
for nm, ac in res.items():
    j = [a for a in ac.values() if JP(a)]; air = [a for a in j if (alt(a) or 0) > 1000]
    hi = [a for a in air if alt(a) >= 20000]; seen = [a for a in air if (a.get("seen_pos") or 0) < 30]
    print(f"\n{nm}: 日本付近 {len(j)} 機(空中 {len(air)}・FL200 以上 {len(hi)}・位置が 30 秒以内 {len(seen)})")
    U[nm] = set(a["hex"] for a in air)
    reg = collections.Counter()
    for a in air:
        la, lo = a["lat"], a["lon"]
        r_ = "北海道" if la >= 41.5 else "東北" if la >= 37 and lo >= 139 else "関東・中部" if la >= 34.5 and lo >= 136.5 else "近畿・中国・四国" if la >= 33 and lo >= 131.5 else "九州" if la >= 30.5 else "南西諸島・沖縄" if lo < 131.5 else "小笠原・太平洋"
        reg[r_] += 1
    print("  地域:", dict(reg))
    cell = collections.Counter((int(a["lat"]), int(a["lon"])) for a in air)
    print("  1°升(緯度↓・経度→、空中の機数):")
    print("      " + "".join(f"{lo:>4}" for lo in range(122, 148)))
    for la in range(45, 23, -1): print(f"  {la:>3} " + "".join(f"{cell.get((la, lo), 0) or '.':>4}" for lo in range(122, 148)))
allu = set().union(*U.values()); print("\n3 つ合わせた空中の機数", len(allu), {k: len(v) for k, v in U.items()})
print("time", time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()))
