#!/usr/bin/env python3
# 2026-12-26 ユーザー「下層を改善する方法について検証して」
#   → Met Office の全球 10km(公開データ)に、下層の揺れの材料になりそうな面(地上の風・突風・地形の高さ・境界層の高さなど)があるか。名前と大きさの一覧と、日本付近の値の幅を出す
import os, sys, re, tempfile, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); import ukmo_build as ub
runs = ub.list_runs(2); run = next(r for r in runs if ub.exists(ub.key_of(r, 6, ub.FILES["RH"]))[0]); print("回", run)
for lead in (0, 6):
    pre = ub.key_of(run, lead, "X")[:-4]; names = []; token = None
    while True:
        q = {"list-type": "2", "prefix": pre}
        if token: q["continuation-token"] = token
        r = ub.s3req("GET", ub.S3 + "/", params=q); r.raise_for_status()
        names += re.findall(r"<Key>[^<]*?-PT\d{4}H\d{2}M-([^<]+)\.nc</Key><LastModified>[^<]*</LastModified><ETag>[^<]*</ETag>(?:<ChecksumAlgorithm>[^<]*</ChecksumAlgorithm>)?(?:<ChecksumType>[^<]*</ChecksumType>)?<Size>(\d+)</Size>", r.text)
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", r.text)
        if not m: break
        token = m.group(1)
    print(f"\n== 予報 +{lead} 時間のファイル {len(names)} 個 ==")
    for n, sz in sorted(names): print(f"  {n}  {int(sz)/1e6:.1f}MB")
    if not names: print(r.text[:600])
cands = ["height_of_orography", "landsea_mask", "wind_speed_at_10m", "wind_direction_at_10m", "wind_gust_at_10m", "wind_gust_at_10m_max-PT01H", "temperature_at_screen_level", "temperature_at_surface", "pressure_at_surface", "pressure_at_mean_sea_level",
         "height_AGL_at_boundary_layer_top", "boundary_layer_depth", "height_ASL_on_pressure_levels", "sensible_heat_flux_at_surface", "cloud_amount_of_low_cloud", "height_AGL_at_cloud_base_where_cloud_cover_2p5_oktas", "CIN_most_unstable_below_500hPa", "visibility_at_screen_level", "radiation_flux_in_shortwave_direct_downward_at_surface"]
with tempfile.TemporaryDirectory() as w:
    for nm in cands:
        for lead in (6, 0):
            k = ub.key_of(run, lead, nm)
            try:
                ok, sz = ub.exists(k)
                if not ok: continue
                p = os.path.join(w, "x.nc"); ub.download(k, p)
                try: lat, lon, a, u, _ = ub.cut(p, "pressure_levels" in nm)
                except Exception as e: print(nm, f"+{lead}", "読めない", repr(e)[:160]); os.remove(p); break
                os.remove(p); a = np.asarray(a, float); print(f"{nm} +{lead}: 形 {a.shape}・単位 {u}・最小 {np.nanmin(a):.3g}・中央 {np.nanmedian(a):.3g}・最大 {np.nanmax(a):.3g}・{sz/1e6:.1f}MB"); break
            except Exception as e: print(nm, f"+{lead}", "失敗", repr(e)[:160])
        else: print(nm, "なし")
