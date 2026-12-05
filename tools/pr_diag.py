# 2026-12-05 ユーザー「12日の朝の情報だけでいいよ」→ 那覇(北緯 26.2・東経 127.65)のまわり ±2 升の地上の予報(12 日 00Z = 日本 9 時ごろまで)
import os, sys, tempfile, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import ukmo_build as ub
LA, LO = 26.20, 127.65
run = None
for r in ("20261205T0000Z", "20261204T1200Z"):
    if ub.exists(ub.key_of(r, 168, "precipitation_rate"))[0]: run = r; break
print("回", run, flush=True)
cand = ["temperature_at_screen_level", "precipitation_rate", "rainfall_rate_from_convection", "wind_speed_at_10m", "wind_direction_at_10m", "wind_gust_at_10m", "cloud_amount_of_total_cloud", "cloud_amount_of_low_cloud", "pressure_at_mean_sea_level"]
want = [n for n in cand if ub.exists(ub.key_of(run, 168, n))[0]]
print("使う", want, flush=True)
leads = [132, 138, 144, 150, 156, 162, 168]
with tempfile.TemporaryDirectory() as w:
    for L in leads:
        t = dt.datetime.strptime(run, "%Y%m%dT%H%MZ") + dt.timedelta(hours=L); cells = []
        for nm in want:
            key = ub.key_of(run, L, nm)
            if not ub.exists(key)[0]: cells.append(f"{nm}=-"); continue
            p = os.path.join(w, "x.nc"); ub.download(key, p); lat, lon, a, u, _ = ub.cut(p, False); os.remove(p)
            j = int(np.argmin(abs(lat - LA))); i = int(np.argmin(abs(lon - LO))); box = np.asarray(a[max(0, j - 2):j + 3, max(0, i - 2):i + 3], float)
            if "rate" in nm: box = ub.pr_mmh(box, u)
            cells.append(f"{nm}={np.nanmean(box):.2f}/{np.nanmax(box):.2f}[{u}]")
        print(f"+{L}h {t:%m-%d %H}Z(日本 {(t + dt.timedelta(hours=9)):%m-%d %H}時) " + " | ".join(cells), flush=True)
