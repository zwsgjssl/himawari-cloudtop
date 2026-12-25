#!/usr/bin/env python3
# 2026-12-25 ユーザー「今日の朝 6 時くらい、羽田に東から進入するとき、降下中の対流雲ってどんな予想だった？」
#   → 2026-12-24 20〜22Z、羽田の東(房総〜銚子沖)の降下の通り道で、Map の対流雲(雲量 30% の雲の中、湿った安定度 ≦0.5 K/km 疎・≦0 密)を、
#     12Z の回と 18Z の回で。あわせて雲の上端・下端、CAPE、対流性の雨
import os, sys, tempfile, datetime as dt, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); import ukmo_build as ub
P = np.array(ub.LEVELS_HPA, float)
def fl_of(p): return (1 - (p/1013.25)**0.190284)*145366.45/100
FLv = np.array([fl_of(p) for p in P])
esi = lambda Tc: 6.112*np.exp(22.46*Tc/(272.62 + Tc)); esw = lambda Tc: 6.112*np.exp(17.67*Tc/(Tc + 243.5))
def the(Tc, p):
    e = np.where(Tc < 0, esi(Tc), esw(Tc)); rs = 0.622*e/(p - e); TK = Tc + 273.15
    return TK*(1000/p)**0.2857*np.exp(np.where(Tc < 0, 2.834e6, 2.5e6)*rs/(1004*TK))
# 通り道: 東(141.6E)から羽田(139.78E)へ。緯度は 35.35〜35.85 の帯
LON = [141.6, 141.2, 140.8, 140.4, 140.1, 139.8]; LA = (35.35, 35.85)
def get(run, lead, nm, w):
    p = os.path.join(w, "x.nc"); ub.download(ub.key_of(run, lead, nm), p); r = ub.cut(p, True); os.remove(p); return r
with tempfile.TemporaryDirectory() as w:
    for run in ("20261224T1200Z", "20261224T1800Z", "20261224T0600Z"):
        for v in (20, 21, 22):
            lead = int((dt.datetime(2026, 12, 24, v) - dt.datetime.strptime(run, "%Y%m%dT%H%MZ")).total_seconds()//3600)
            try:
                if not ub.exists(ub.key_of(run, lead, ub.FILES["RH"]))[0]: print(run, f"+{lead}", "なし"); continue
                lat, lon, T, _, _ = get(run, lead, ub.FILES["T"], w); RH = get(run, lead, ub.FILES["RH"], w)[2]
            except Exception as e: print(run, lead, "失敗", e); continue
            Tc = T - 273.15 if np.nanmean(T) > 150 else T
            Rr = np.frombuffer(ub.rh_bytes(RH, Tc, lead)[0], dtype="u1").reshape(Tc.shape).astype("f4"); Rr[Rr == 255] = np.nan
            p = P[:, None, None]; TK = Tc + 273.15; dz = 29.2712*(TK[:-1] + TK[1:])/2*np.log(p[:-1]/p[1:])
            cl30 = Rr >= np.where(Tc < -20, 92.65, 90.2); inc = cl30[:-1] & cl30[1:]
            ms = (the(Tc[1:], p[1:]) - the(Tc[:-1], p[:-1]))/(dz/1000)
            try:
                pc = os.path.join(w, "c.nc"); ub.download(ub.key_of(run, lead, ub.CAPE_FILE), pc); cape = ub.cut(pc, False)[2]; os.remove(pc)
            except Exception: cape = None
            try:
                pc = os.path.join(w, "r.nc"); ub.download(ub.key_of(run, lead, ub.PR_FILES[1]), pc); _, _, ra, ru, _ = ub.cut(pc, False); os.remove(pc); crain = ub.pr_mmh(ra, ru)
            except Exception: crain = None
            print(f"\n== {run} +{lead}h → 2026-12-24 {v:02d}Z({(v + 9) % 24:02d}L)")
            iy = np.where((lat >= LA[0]) & (lat <= LA[1]))[0]
            for lo in LON:
                ix = np.where(np.abs(lon - lo) <= 0.2)[0]
                sub = lambda a: a[..., iy[:, None], ix[None, :]]
                I = sub(inc); M = sub(ms); C = sub(cl30)
                fr = lambda m: ", ".join(f"FL{FLv[k]:.0f}-{FLv[k + 1]:.0f}({m[k].mean()*100:.0f}%)" for k in range(len(P) - 1) if m[k].mean() >= 0.1 and FLv[k + 1] <= 260) or "なし"
                sp = I & (-(-M) >= -9) & (M <= 0.5); dn = I & (M <= 0.0)
                cf = C.mean(axis=(1, 2)); lay = [FLv[k] for k in range(len(P)) if cf[k] >= 0.3 and FLv[k] <= 300]
                cs = f"雲(升の 30% 以上) FL{min(lay):.0f}〜{max(lay):.0f}" if lay else "雲 なし"
                ex = ""
                if cape is not None: ex += f" CAPE最大 {np.nanmax(sub(np.asarray(cape, float))):.0f}"
                if crain is not None: ex += f" 対流性の雨最大 {np.nanmax(sub(np.nan_to_num(np.asarray(crain, float)))):.1f}mm/h"
                print(f"  {lo:.1f}E: {cs}{ex}\n     対流雲 ≦0.5: {fr(sp)}\n     密 ≦0  : {fr(dn)}")
