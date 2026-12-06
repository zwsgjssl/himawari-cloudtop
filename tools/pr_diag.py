# 2026-12-06 調べ: 今の UKMET で SkAI の発雷確率(Map と同じ式・海岸 60km)がどう出るか。塗られない理由を探す
import os, sys, json, tempfile, datetime as dt
import numpy as np, requests
sys.path.insert(0, os.path.dirname(__file__))
import ukmo_build as ub, ltg_feat as lf
coef = json.load(open(os.path.join(os.path.dirname(__file__), "ltg_coef.json"))); print("式", coef["made"], coef["ok"], coef["th"], {k: (v["vars"] if v else None) for k, v in coef["cls"].items()})
now = dt.datetime.utcnow()
run = next(r for r in ub.list_runs(1) if ub.exists(ub.key_of(r, 6, ub.FILES["RH"]))[0]); r0 = dt.datetime.strptime(run, "%Y%m%dT%H%MZ")
NOWC = "https://www.jma.go.jp/bosai/jmatile/data/nowc"; UA = {"User-Agent": "diag"}
tt = requests.get(NOWC + "/targetTimes_N3.json", headers=UA, timeout=30).json()
for lead in [int(round((now - r0).total_seconds()/3600/3))*3 - 3, int(round((now - r0).total_seconds()/3600/3))*3]:
    V = r0 + dt.timedelta(hours=lead); print("\n==== 回", run, "予報", lead, "時刻", V)
    F = {}
    with tempfile.TemporaryDirectory() as w:
        for k, nm in {"cape": "CAPE_most_unstable_below_500hPa", "rc": "rainfall_rate_from_convection", "sc": "snowfall_rate_from_convection", "pr": "precipitation_rate"}.items():
            p = os.path.join(w, k); ub.download(ub.key_of(run, lead, nm), p); lat, lon, a, u, _ = ub.cut(p, False)
            if k in ("rc", "sc", "pr"): a = ub.pr_mmh(a, u)
            F[k] = np.nan_to_num(a)
        P3 = {}
        for k in ("T", "RH", "S", "D"):
            p = os.path.join(w, k); ub.download(ub.key_of(run, lead, ub.FILES[k]), p); _, _, a, u, _ = ub.cut(p, True); P3[k] = a; P3[k + "_u"] = u
    LV = np.array(ub.LEVELS_HPA, float); Tc = P3["T"] - 273.15 if np.nanmean(P3["T"]) > 150 else P3["T"]
    RHw = P3["RH"]*100 if np.nanmax(P3["RH"]) <= 1.5 else P3["RH"]; rad = np.deg2rad(P3["D"])
    Sk = P3["S"] if str(P3.get("S_u", "")).strip().lower() in ("kt", "knots", "knot") else P3["S"]/0.514444
    FE = lf.feats(LV, Tc, -Sk*np.sin(rad), -Sk*np.cos(rad), RHw, F["cape"], F["pr"], F["rc"], F["sc"], lat, lon)
    LA, LO = np.meshgrid(lat, lon, indexing="ij"); cm = lf.coast_mask(LA, LO, 60)
    P = lf.prob(coef, FE, V.hour); wet = (FE["pr"] >= 0.1) | (FE["cp"] >= 0.05)
    use = cm & wet & np.isfinite(P); print("升", LA.size, "海岸60km", int(cm.sum()), "雨あり", int(wet.sum()), "両方", int(use.sum()))
    pp = P[use]*100
    print("確率の分布(海岸・雨): 最大 %.1f  99%% %.1f  90%% %.1f  中央 %.1f" % (pp.max(), np.percentile(pp, 99), np.percentile(pp, 90), np.median(pp)))
    for t in (5, 10, 20, 30, 50): print(f"  {t}% 超え {int((pp > t).sum())} 升")
    cls = lf.h10class(FE["h10"], V.hour); print("層別の升(海岸・雨)", [int((use & (cls == c)).sum()) for c in range(4)])
    old = (FE["cape"] >= 100) & (FE["cp"] >= 0.3) & (FE["cvg"] >= 3); print("今の決め方で塗る升(海岸)", int((old & cm).sum()), "(全部)", int(old.sum()))
    o = np.argsort(-np.where(use, P, -1).ravel())[:12]
    for k in o:
        j, i = np.unravel_index(k, P.shape)
        print(f"   {lat[j]:.2f}N {lon[i]:.2f}E p={P[j,i]*100:.1f}% 層{cls[j,i]} pr={FE['pr'][j,i]:.2f} cp={FE['cp'][j,i]:.2f} cape={FE['cape'][j,i]:.0f} ssi85={FE['ssi85'][j,i]:.1f} ssi97={FE['ssi97'][j,i]:.1f} h10={FE['h10'][j,i]:.2f}")
    # 雷の点(前後 1 時間)
    n = 0; box = {}
    for e in tt:
        v = dt.datetime.strptime(e["validtime"], "%Y%m%d%H%M%S")
        if abs((v - V).total_seconds()) > 3600: continue
        r = requests.get(f"{NOWC}/{e['basetime']}/none/{e['validtime']}/surf/liden/data.geojson", headers=UA, timeout=30)
        if r.ok:
            for f in (r.json().get("features", []) if isinstance(r.json(), dict) else r.json()):
                c = f["geometry"]["coordinates"]; n += 1; key = (round(c[1]), round(c[0])); box[key] = box.get(key, 0) + 1
    print("前後 1 時間の雷の点", n, sorted(box.items(), key=lambda x: -x[1])[:8])
