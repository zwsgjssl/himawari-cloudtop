# 2026-12-06 ユーザー「(過去の気象データから)よろしく。時間はかけていいよ」→ 気象台など(官署)の 1 時間ごとの「天気」を 2024-12〜2026-11 で集める(過去の気象データ・ダウンロード)。
#   out/stw/stations.json = [{id, name, lat, lon}]、out/stw/wx.npz = codes[地点, 時](int16、-1 = 無し)、t0 = 最初の時刻(UTC)。番号 15 = 雷電
import requests, json, re, io, csv, time, datetime as dt, os
import numpy as np
os.makedirs("out/stw", exist_ok=True)
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) skai-ltg (personal, non-commercial)", "Referer": "https://www.data.jma.go.jp/risk/obsdl/", "Origin": "https://www.data.jma.go.jp"})
B = "https://www.data.jma.go.jp/risk/obsdl/"; S.get(B, timeout=60)
def dm(s): m = re.match(r"(\d+)度([\d.]+)分", s); return int(m.group(1)) + float(m.group(2))/60
st = {}
for pd in range(10, 100):
    try: j = S.post(B + "top/station", data={"pd": pd}, timeout=60).json()
    except Exception: continue
    for m in j.get("markers", []):
        if m.get("kind") != "station" or not str(m.get("stid", "")).startswith("s") or m.get("ended"): continue
        t = m.get("title", ""); la = re.search(r"北緯：([^\n]+)", t); lo = re.search(r"東経：([^\n]+)", t)
        if la and lo: st[m["stid"]] = {"id": m["stid"], "name": m["stname"], "lat": round(dm(la.group(1)), 4), "lon": round(dm(lo.group(1)), 4), "kansoku": m.get("kansoku")}
    time.sleep(0.3)
st = sorted(st.values(), key=lambda s: s["id"]); print("官署", len(st), flush=True)
T0 = dt.datetime(2024, 11, 30, 15)   # 2024-12-01 00 JST = 11-30 15 UTC
NH = int((dt.datetime(2026, 11, 30, 15) - T0).total_seconds()//3600)
codes = np.full((len(st), NH), -1, np.int16); ok = []
def get(sid, y0, m0, y1, m1, d1):
    d = {"stationNumList": json.dumps([sid]), "aggrgPeriod": "9", "elementNumList": json.dumps([["703", ""]]), "interAnnualType": "1", "ymdList": json.dumps([str(y0), str(y1), str(m0), str(m1), "1", str(d1)]),
         "option": json.dumps({"list": ["obs"], "nyear": 0}), "downloadFlag": "true", "rmkFlag": "1", "disconnectFlag": "1", "youbiFlag": "0", "fukenFlag": "0", "kijiFlag": "0",
         "csvFlag": "1", "jikantaiFlag": "0", "jikantaiList": "[]", "ymdLiteral": "1"}
    for k in range(3):
        try:
            r = S.post(B + "show/table", data=d, timeout=180)
            if "attachment" in (r.headers.get("Content-Disposition") or ""): return r.content.decode("cp932", "replace")
        except Exception as e: print("  再試行", sid, e)
        time.sleep(5)
    return ""
for k, s in enumerate(st):
    n = 0
    for (y0, m0, y1, m1, d1) in ((2024, 12, 2025, 5, 31), (2025, 6, 2025, 11, 30), (2025, 12, 2026, 5, 31), (2026, 6, 2026, 11, 30)):
        for row in csv.reader(io.StringIO(get(s["id"], y0, m0, y1, m1, d1))):
            if not row or not re.match(r"\d{4}/", row[0]) or not row[1].strip(): continue
            dd, hh = row[0].split(" "); y, m, d = map(int, dd.split("/")); h = int(hh.split(":")[0])
            tj = dt.datetime(y, m, d) + dt.timedelta(hours=h); i = int((tj - dt.timedelta(hours=9) - T0).total_seconds()//3600)
            if 0 <= i < NH:
                try: codes[k, i] = int(row[1]); n += 1
                except ValueError: pass
        time.sleep(1.5)
    s["n"] = n; s["thunder"] = int((codes[k] == 15).sum()); print(k, s["id"], s["name"], "時", n, "雷電", s["thunder"], flush=True)
json.dump(st, open("out/stw/stations.json", "w"), ensure_ascii=False, indent=0)
np.savez_compressed("out/stw/wx.npz", codes=codes, t0=np.array(T0.strftime("%Y-%m-%dT%H:%MZ")))
u, c = np.unique(codes[codes >= 0], return_counts=True); print("番号", dict(zip(u.tolist(), c.tolist())))
print("天気のある地点", sum(1 for s in st if s["n"] > 1000), "雷電 合計", int((codes == 15).sum()))
