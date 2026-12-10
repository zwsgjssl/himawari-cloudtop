#!/usr/bin/env python3
# 2026-12-11 ユーザー「ecmwfとicfnのデータとも比較して精度の高いものを調べられる？」「よろしく」「保存容量は大丈夫？」
#   → DWD の ICON 全球(13km)は公開サーバーに 1 日ほどしか残らないので、揺れの答え合わせ用に日本付近だけ取りためる。
#   取る物: 回(00/06/12/18Z)ごとに予報 +0h・+3h、気圧面 15 面(1000〜100hPa)の気温・風(東西・南北)・湿度。
#   置き場: R2(skai-wx)の icon/<回>/PT00N.npz(緯度・経度・面・int16 で 0.01 刻み)。1 回分 数 MB。40 日より古い物は消す。
#   場所: https://opendata.dwd.de/weather/nwp/v1/m/icon/p/<要素>/lvt1/100/lv1/<Pa>/r/<回>/s/PT<時間>H00M.grib2
import os, io, re, sys, json, datetime as dt, numpy as np, requests, eccodes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ukmo_global import R2

B = "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/"
LV = [1000, 950, 925, 900, 850, 800, 700, 600, 500, 400, 300, 250, 200, 150, 100]
VARS = {"T": "T", "U": "U", "V": "V", "RELHUM": "RH"}
STEPS = [0, 3]
BOX = (18.0, 50.0, 118.0, 152.0)   # 南・北・西・東
KEEP_DAYS = 40
S = requests.Session()

def log(*a): print(dt.datetime.utcnow().strftime("%H:%M:%S"), *a, flush=True)

def grib_values(url):
    for k in range(4):
        try:
            r = S.get(url, timeout=120)
            if r.status_code == 404: return None
            r.raise_for_status(); g = eccodes.codes_new_from_message(r.content)
            try: return eccodes.codes_get_values(g)
            finally: eccodes.codes_release(g)
        except Exception as e:
            if k == 3: raise
            log("やり直し", url.split("/p/")[1], e)

def runs():
    r = S.get(B + "T/lvt1/100/lv1/50000/r/", timeout=60); r.raise_for_status()
    return sorted(set(re.findall(r'href="(\d{4}-\d\d-\d\dT\d\d%3A00)/"', r.text)))

def main():
    r2 = R2(); done = 0
    for run in runs():
        rid = run.replace("%3A", ":")[:13].replace("-", "").replace("T", "T") + "Z"   # 例 20261210T00Z
        for st in STEPS:
            key = f"icon/{rid}/PT{st:02d}.npz"
            try: r2.c.head_object(Bucket=r2.b, Key=key); continue
            except Exception: pass
            lat = grib_values(B + f"CLAT/r/{run}/s/PT000H00M.grib2"); lon = grib_values(B + f"CLON/r/{run}/s/PT000H00M.grib2")
            if lat is None or lon is None: log(rid, "格子の緯度経度がまだありません"); break
            lon = np.where(lon > 180, lon - 360, lon)
            sel = np.where((lat >= BOX[0]) & (lat <= BOX[1]) & (lon >= BOX[2]) & (lon <= BOX[3]))[0]
            out = {"lat": lat[sel].astype("f4"), "lon": lon[sel].astype("f4"), "lv": np.array(LV, "i2")}; ok = True
            for v, nm in VARS.items():
                a = np.full((len(LV), len(sel)), -32768, "i2")
                for i, p in enumerate(LV):
                    x = grib_values(B + f"{v}/lvt1/100/lv1/{p*100}/r/{run}/s/PT{st:03d}H00M.grib2")
                    if x is None: ok = False; break
                    a[i] = np.clip(np.round(x[sel]*100), -32767, 32767).astype("i2")
                if not ok: break
                out[nm] = a
            if not ok: log(rid, f"+{st}h まだそろっていません"); continue
            bio = io.BytesIO(); np.savez_compressed(bio, **out); r2.put(key, bio.getvalue()); done += 1
            log(rid, f"+{st}h 置きました {len(sel)} 点 {len(bio.getvalue())/1e6:.1f}MB")
    # 古い物を消す
    old = (dt.datetime.utcnow() - dt.timedelta(days=KEEP_DAYS)).strftime("%Y%m%d"); dels = []
    for pg in r2.c.get_paginator("list_objects_v2").paginate(Bucket=r2.b, Prefix="icon/"):
        for o in pg.get("Contents", []):
            m = re.match(r"icon/(\d{8})T", o["Key"])
            if m and m.group(1) < old: dels.append(o["Key"])
    if dels: r2.delete_many(dels); log("古い物を消しました", len(dels))
    log("おわり。新しく置いた数", done)

if __name__ == "__main__":
    main()
