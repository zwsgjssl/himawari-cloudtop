# 2026-12-06 ユーザー「福岡周辺が実際より少し南にズレていたのは ukmet の前線の位置の予測ずれ?」
#   12-05 21Z・12-06 00Z・03Z: アメダス(気象庁 bosai)の風・気温で前線(風の変わり目)の緯度を出し、UKMET(12-05 12Z・18Z の回)の 925hPa の風・850hPa の相当温位・対流性の雨と比べる。経度 129.8〜131.2E の帯
import os, sys, json, tempfile, datetime as dt
import numpy as np, requests
sys.path.insert(0, os.path.dirname(__file__)); import ukmo_build as ub
UA = {"User-Agent": "Mozilla/5.0 (diag)"}; LO0, LO1 = 129.8, 131.2
tab = requests.get("https://www.jma.go.jp/bosai/amedas/const/amedastable.json", headers=UA, timeout=60).json()
def ll(v): return v[0] + v[1]/60
for V in ("20261205210000", "20261206000000", "20261206030000"):
    tj = (dt.datetime.strptime(V, "%Y%m%d%H%M%S") + dt.timedelta(hours=9)).strftime("%Y%m%d%H%M%S")
    r = requests.get(f"https://www.jma.go.jp/bosai/amedas/data/map/{tj}.json", headers=UA, timeout=60); print("\n==== 実況", V[:10], "Z(", tj[:10], "JST)", r.status_code)
    if not r.ok: continue
    d = r.json(); rows = []
    for k, o in d.items():
        t = tab.get(k)
        if not t or "wind" not in o or "windDirection" not in o: continue
        la, lo = ll(t["lat"]), ll(t["lon"])
        if LO0 <= lo <= LO1 and 31.0 <= la <= 34.6: rows.append((la, lo, t["kjName"], o.get("temp", [None])[0], o["windDirection"][0], o["wind"][0], (o.get("precipitation1h") or [None])[0]))
    rows.sort(key=lambda x: -x[0])
    for b in np.arange(34.4, 31.0, -0.2):
        sel = [x for x in rows if b - 0.2 < x[0] <= b and x[4] is not None]
        if not sel: continue
        dirs = [x[4]*22.5 for x in sel if x[4]]; u = np.mean([-np.sin(np.radians(a)) for a in dirs]) if dirs else 0; v = np.mean([-np.cos(np.radians(a)) for a in dirs]) if dirs else 0
        tt = [x[3] for x in sel if x[3] is not None]; pr = [x[6] for x in sel if x[6] is not None]
        print(f"  {b-0.2:.1f}〜{b:.1f}N 地点 {len(sel):2d} 気温 {np.mean(tt) if tt else float('nan'):5.1f} 風の向き(平均) {(np.degrees(np.arctan2(-u, -v)) % 360) if dirs else float('nan'):5.0f}° 南北成分 {v:+.2f} 1時間雨 最大 {max(pr) if pr else 0:4.1f}")
    for run in ("20261205T1200Z", "20261205T1800Z"):
        r0 = dt.datetime.strptime(run, "%Y%m%dT%H%MZ"); lead = int((dt.datetime.strptime(V, "%Y%m%d%H%M%S") - r0).total_seconds()//3600)
        print(f"  -- UKMET {run} +{lead}h")
        try:
            with tempfile.TemporaryDirectory() as w:
                P = {}
                for k in ("T", "RH", "S", "D"):
                    p = os.path.join(w, k); ub.download(ub.key_of(run, lead, ub.FILES[k]), p); lat, lon, a, u_, _ = ub.cut(p, True); P[k] = a; P[k + "u"] = u_
                p = os.path.join(w, "rc"); ub.download(ub.key_of(run, lead, "rainfall_rate_from_convection"), p); _, _, rc, uu, _ = ub.cut(p, False); rc = ub.pr_mmh(rc, uu)
                p = os.path.join(w, "pr"); ub.download(ub.key_of(run, lead, "precipitation_rate"), p); _, _, prr, uu, _ = ub.cut(p, False); prr = ub.pr_mmh(prr, uu)
        except Exception as e: print("   取れない", repr(e)[:120]); continue
        LV = list(ub.LEVELS_HPA); i9, i8 = LV.index(925), LV.index(850)
        T = P["T"] - 273.15 if np.nanmean(P["T"]) > 150 else P["T"]; RH = P["RH"]*100 if np.nanmax(P["RH"]) <= 1.5 else P["RH"]
        Sk = P["S"] if str(P["Su"]).lower() in ("kt", "knots", "knot") else P["S"]/0.514444; rad = np.deg2rad(P["D"]); U = -Sk*np.sin(rad); Vv = -Sk*np.cos(rad)
        es = 6.112*np.exp(17.67*T[i8]/(T[i8] + 243.5)); e = RH[i8]/100*es; q = 0.622*e/(850 - e); th = (T[i8] + 273.15)*(1000/850)**0.2854; the = th*np.exp(2.5e6*q/(1004*(T[i8] + 273.15)))
        jx = (lon >= LO0) & (lon <= LO1)
        for b in np.arange(34.4, 31.0, -0.2):
            jy = (lat > b - 0.2) & (lat <= b); m = np.ix_(jy, jx)
            uu_, vv_ = np.nanmean(U[i9][m]), np.nanmean(Vv[i9][m])
            print(f"   {b-0.2:.1f}〜{b:.1f}N 925hPa 風 {np.degrees(np.arctan2(-uu_, -vv_)) % 360:5.0f}° {np.hypot(uu_, vv_):4.0f}kt 気温 {np.nanmean(T[i9][m]):5.1f} 850 相当温位 {np.nanmean(the[m]):5.1f}K 雨 {np.nanmax(prr[m]):4.1f} うち対流性 最大 {np.nanmax(rc[m]):4.1f}mm/h")
