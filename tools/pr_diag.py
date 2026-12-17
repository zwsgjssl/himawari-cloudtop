#!/usr/bin/env python3
# 2026-12-17 ユーザー「airplanesliveとかairnavは使えないかなー？」→ airplanes.live が前回 0 機だった理由(返事の中身)と、取れれば日本付近の機数・地域
import requests, time, collections, json
S = requests.Session(); S.headers["User-Agent"] = "himawari-cloudtop coverage check (non-commercial)"
for u in ["https://api.airplanes.live/v2/point/35/139/250", "https://api.airplanes.live/v2/point/35/139/100"]:
    r = S.get(u, timeout=30); print(u, r.status_code, dict((k, v) for k, v in r.headers.items() if k.lower() in ("content-type", "x-ratelimit-remaining", "retry-after", "server", "cf-ray"))); print(r.text[:300].replace("\n", " ")); time.sleep(2)
PTS = [(lat, lon) for lat in (26, 30, 33, 36, 39, 42, 45) for lon in (124, 128, 132, 136, 140, 144)]
ac = {}; err = collections.Counter()
for la, lo in PTS:
    try:
        r = S.get(f"https://api.airplanes.live/v2/point/{la}/{lo}/250", timeout=30)
        if r.status_code != 200: err[r.status_code] += 1; time.sleep(3); continue
        for a in r.json().get("ac") or []:
            if a.get("lat") is not None: ac[a["hex"]] = a
    except Exception as e: err[type(e).__name__] += 1
    time.sleep(1.5)
air = [a for a in ac.values() if 24 <= a["lat"] <= 46 and 122 <= a["lon"] <= 148 and a.get("alt_baro") not in (None, "ground") and a["alt_baro"] > 1000]
reg = collections.Counter("北海道" if a["lat"] >= 41.5 else "東北" if a["lat"] >= 37 and a["lon"] >= 139 else "関東・中部" if a["lat"] >= 34.5 and a["lon"] >= 136.5 else "近畿・中国・四国" if a["lat"] >= 33 and a["lon"] >= 131.5 else "九州" if a["lat"] >= 30.5 else "南西諸島・沖縄" if a["lon"] < 131.5 else "小笠原・太平洋" for a in air)
print("airplanes.live 空中", len(air), "失敗", dict(err), "地域", dict(reg))
# 比べ: adsb.fi
ac2 = {}
for la, lo in PTS:
    try:
        for a in S.get(f"https://opendata.adsb.fi/api/v3/lat/{la}/lon/{lo}/dist/250", timeout=30).json().get("aircraft") or []:
            if a.get("lat") is not None: ac2[a["hex"]] = a
    except Exception: pass
    time.sleep(1.1)
air2 = [a for a in ac2.values() if 24 <= a["lat"] <= 46 and 122 <= a["lon"] <= 148 and a.get("alt_baro") not in (None, "ground") and a["alt_baro"] > 1000]
reg2 = collections.Counter("北海道" if a["lat"] >= 41.5 else "東北" if a["lat"] >= 37 and a["lon"] >= 139 else "関東・中部" if a["lat"] >= 34.5 and a["lon"] >= 136.5 else "近畿・中国・四国" if a["lat"] >= 33 and a["lon"] >= 131.5 else "九州" if a["lat"] >= 30.5 else "南西諸島・沖縄" if a["lon"] < 131.5 else "小笠原・太平洋" for a in air2)
print("adsb.fi 空中", len(air2), "地域", dict(reg2))
A = set(a["hex"] for a in air); B = set(a["hex"] for a in air2); print("両方", len(A & B), "airplanes.live だけ", len(A - B), "adsb.fi だけ", len(B - A))
print("time", time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()))
