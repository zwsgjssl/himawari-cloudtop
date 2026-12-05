# 2026-12-05 ユーザー「12日 13日の那覇の天気って ukmet でどうなってるかわかる?」
#   → 一番新しい 7 日先まである UKMET の回で、那覇(北緯 26.2・東経 127.65)のまわりの地上の予報を、予報の最後まで出す
import os, sys, json, tempfile, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import ukmo_build as ub
LA, LO = 26.20, 127.65
# 地上の要素の名前を、ある回のファイルの一覧から探す
now = dt.datetime.utcnow(); r0 = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=now.hour % 12)
run = None
for back in range(0, 72, 12):
    r = (r0 - dt.timedelta(hours=back)).strftime("%Y%m%dT%H%MZ")
    if ub.exists(ub.key_of(r, 168, "precipitation_rate"))[0]: run = r; break
print("回", run)
k = ub.key_of(run, 168, "precipitation_rate"); pre = k.rsplit("/", 1)[0] + "/"
q = {"list-type": "2", "prefix": pre}
import urllib.parse
txt = ub.s3req("GET", ub.S3 + "/?" + urllib.parse.urlencode(q)).text
import re
names = sorted(set(re.findall(r"PT0168H00M-([A-Za-z0-9_]+)\.nc", txt)))
print("168 時間目のファイル", len(names)); print(" ".join(names))
want = [n for n in names if any(w in n for w in ("temperature_at_screen", "precipitation_rate", "wind_speed_at_10m", "wind_direction_at_10m", "wind_gust", "cloud_amount_of_total_cloud", "cloud_amount_of_low", "pressure_at_mean_sea", "relative_humidity_at_screen", "rainfall_rate_from_convection"))]
print("使う", want)
leads = [L for L in range(96, 169, 3)]
out = {}
with tempfile.TemporaryDirectory() as w:
    for nm in want:
        row = []
        for L in leads:
            key = ub.key_of(run, L, nm)
            if not ub.exists(key)[0]: row.append(None); continue
            p = os.path.join(w, "x.nc"); ub.download(key, p); lat, lon, a, u, _ = ub.cut(p, False); os.remove(p)
            j = np.argmin(abs(lat - LA)); i = np.argmin(abs(lon - LO))
            box = a[max(0, j - 2):j + 3, max(0, i - 2):i + 3]
            v = float(np.nanmean(box)); vmax = float(np.nanmax(box))
            if "precipitation" in nm or "rainfall" in nm: v, vmax = float(np.nanmean(ub.pr_mmh(box, u))), float(np.nanmax(ub.pr_mmh(box, u)))
            row.append([round(v, 2), round(vmax, 2), u])
        out[nm] = row
for idx, L in enumerate(leads):
    t = dt.datetime.strptime(run, "%Y%m%dT%H%MZ") + dt.timedelta(hours=L); jst = t + dt.timedelta(hours=9)
    cells = []
    for nm in want:
        x = out[nm][idx]
        cells.append(f"{nm[:22]}={'-' if x is None else (str(x[0]) + '/' + str(x[1]) + ' ' + str(x[2]))}")
    print(f"+{L:3}h {t:%m-%d %H}Z(日本 {jst:%m-%d %H}時) " + " | ".join(cells), flush=True)
