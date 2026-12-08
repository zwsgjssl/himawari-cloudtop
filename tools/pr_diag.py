# 2026-12-08 那覇(26.21N 127.68E)の 12・13 日(日本時間)の UKMET。最新の長い回(00Z/12Z)の 3 時間ごと
import os, sys, tempfile, datetime as dt, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); import ukmo_build as ub
LA, LO = 26.21, 127.68
run = None
for r in ub.list_runs(3):
    if r[9:11] in ("00", "12") and ub.exists(ub.key_of(r, 132, "precipitation_rate"))[0]: run = r; break
print("回", run); r0 = dt.datetime.strptime(run, "%Y%m%dT%H%MZ")
for jst in range(0, 48, 3):
    V = dt.datetime(2026, 12, 12, 0) + dt.timedelta(hours=jst) - dt.timedelta(hours=9); lead = int((V - r0).total_seconds()//3600)
    out = []
    try:
        with tempfile.TemporaryDirectory() as w:
            vals = {}
            for k, nm in (("pr", "precipitation_rate"), ("rc", "rainfall_rate_from_convection"), ("cape", "CAPE_most_unstable_below_500hPa")):
                p = os.path.join(w, k); ub.download(ub.key_of(run, lead, nm), p); lat, lon, a, u, _ = ub.cut(p, False)
                if k != "cape": a = ub.pr_mmh(a, u)
                j, i = int(np.argmin(np.abs(lat - LA))), int(np.argmin(np.abs(lon - LO))); vals[k] = (float(a[j, i]), float(np.nanmax(a[max(0, j-3):j+4, max(0, i-3):i+4])))
            for k in ("T", "S", "D"):
                p = os.path.join(w, k); ub.download(ub.key_of(run, lead, ub.FILES[k]), p); _, _, a, u, _ = ub.cut(p, True)
                vals[k] = (float(a[0, j, i]), str(u))
        T = vals["T"][0] - 273.15 if vals["T"][0] > 150 else vals["T"][0]; S = vals["S"][0] if vals["S"][1].lower() in ("kt", "knots") else vals["S"][0]/0.514444
        print(f"{(V + dt.timedelta(hours=9)).strftime('%d日 %H時')} JST (+{lead}h) 雨 {vals['pr'][0]:.1f}mm/h(近く最大 {vals['pr'][1]:.1f}) 対流性 {vals['rc'][0]:.1f} CAPE {vals['cape'][0]:.0f} 1000hPa {T:.1f}℃ 風 {vals['D'][0]:.0f}° {S*0.514444:.0f}m/s")
    except Exception as e: print(V, lead, "取れない", repr(e)[:100])
