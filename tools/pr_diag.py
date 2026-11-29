# 診断(2026-11-29): 冬型の日の日本海側の雪雲で、対流雲の数値(雲の中の湿った安定度 K/km。Map と同じ式)はどれくらいか。FL100 より下も。公開の UKMET だけ
#   冬型 = 850hPa -6℃ 以下・風 250〜360° 15kt 以上。日本海側 = 北緯 35〜44°・東経 131〜141.5° で脊梁山脈のおおよその線より西・北。
#   雲 = Map と同じ雲量 30%(-20℃ 以上 90.2%・未満 92.65%。0℃ 未満は氷に対する湿度)。層 = となりの気圧面の間
import os, sys, tempfile, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); import ukmo_build as ub
P = np.array(ub.LEVELS_HPA, float)
esi = lambda Tc: 6.112*np.exp(22.46*Tc/(272.62 + Tc)); esw = lambda Tc: 6.112*np.exp(17.67*Tc/(Tc + 243.5))
def the(Tc, p):
    e = np.where(Tc < 0, esi(Tc), esw(Tc)); rs = 0.622*e/(p - e); TK = Tc + 273.15
    return TK*(1000/p)**0.2857*np.exp(np.where(Tc < 0, 2.834e6, 2.5e6)*rs/(1004*TK))
SP = np.array([[34, 131.0], [35, 134.0], [35.5, 136.0], [36.3, 137.5], [37, 139.0], [38.5, 140.4], [40.5, 140.9], [42, 140.7], [43, 141.5], [44.5, 142.3], [46, 142.0]])
FLv = np.array([145366.45*(1 - (p/1013.25)**0.190284)/100 for p in P])
CASES = [("20250109T1200Z", 0), ("20250110T0000Z", 0), ("20250204T1200Z", 0), ("20250205T0000Z", 0), ("20250205T1200Z", 0), ("20250207T0000Z", 0),
         ("20251223T0000Z", 0), ("20260108T0000Z", 0), ("20260121T0000Z", 0), ("20260125T0000Z", 0), ("20260205T0000Z", 0)] + \
        [(f"202611{d:02d}T{h:02d}00Z", 0) for d in range(23, 30) for h in (0, 12)]
BIN = [(-99, -1), (-1, -0.5), (-0.5, 0), (0, 0.5), (0.5, 1), (1, 2), (2, 99)]
def dist(v):
    v = v[np.isfinite(v)]
    if len(v) < 20: return f"{len(v)} 個(少ない)"
    return f"{len(v):6} 個: " + "・".join(f"{((v > a) & (v <= b)).mean()*100:3.0f}" for a, b in BIN) + f" % / 0.5 以下 {(v <= 0.5).mean()*100:3.0f}%・中央値 {np.median(v):+.2f}"
print("層の安定度の分け方(K/km): -1 以下・-1〜-0.5・-0.5〜0・0〜0.5・0.5〜1・1〜2・2 より上")
ALL = {}
for run, lead in CASES:
    try:
        with tempfile.TemporaryDirectory() as w:
            def get(nm):
                p = os.path.join(w, "x.nc"); ub.download(ub.key_of(run, lead, nm), p); r = ub.cut(p, True); os.remove(p); return r
            lat, lon, T, _, _ = get(ub.FILES["T"]); S, uS = get(ub.FILES["S"])[2:4]; D = get(ub.FILES["D"])[2]; RH = get(ub.FILES["RH"])[2]
    except Exception as e: print(run, "取れない", str(e)[:80], flush=True); continue
    Tc = T - 273.15 if np.nanmean(T) > 150 else T
    Rr = np.frombuffer(ub.rh_bytes(RH, Tc, lead)[0], dtype="u1").reshape(Tc.shape).astype("f4"); Rr[Rr == 255] = np.nan
    Skt = S if uS.strip().lower() in ("kt", "knots", "knot") else S*ub.KT; rad = np.deg2rad(D); U, V = -Skt*np.sin(rad), -Skt*np.cos(rad)
    p = P[:, None, None]; TK = Tc + 273.15; dz = 29.2712*(TK[:-1] + TK[1:])/2*np.log(p[:-1]/p[1:])
    ms = (the(Tc[1:], p[1:]) - the(Tc[:-1], p[:-1]))/(dz/1000)
    cl = Rr >= np.where(Tc < -20, 92.65, 90.2); inc = cl[:-1] & cl[1:]
    k85 = int(np.argmin(abs(P - 850))); wd = (np.degrees(np.arctan2(-U[k85], -V[k85])) + 360) % 360
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    js = (LA >= 35) & (LA <= 44) & (LO >= 131) & (LO <= 141.5) & (LO < np.interp(LA, SP[:, 0], SP[:, 1]))
    wint = (Tc[k85] <= -6) & (wd >= 250) & (np.hypot(U[k85], V[k85]) >= 15)
    m2 = js & wint
    flm = (FLv[:-1] + FLv[1:])/2
    top = np.where(cl.any(0), FLv[len(P) - 1 - np.argmax(cl[::-1], 0)], -1)
    print(f"\n{run} +{lead}: 日本海側の升 {js.sum()}・冬型 {m2.sum()}({m2.sum()/max(js.sum(),1)*100:.0f}%)", flush=True)
    if m2.sum() < 30: continue
    print(f"  冬型の升の雲頂: 雲なし {(top[m2] < 0).mean()*100:.0f}%・FL050 未満 {((top[m2] >= 0) & (top[m2] < 50)).mean()*100:.0f}%・FL050〜100 {((top[m2] >= 50) & (top[m2] < 100)).mean()*100:.0f}%・FL100〜150 {((top[m2] >= 100) & (top[m2] < 150)).mean()*100:.0f}%・FL150 以上 {(top[m2] >= 150).mean()*100:.0f}%")
    for nm, a, b in (("FL000〜050", 0, 50), ("FL050〜100", 50, 100), ("FL100〜150", 100, 150), ("FL150〜200", 150, 200)):
        ks = [k for k in range(len(P) - 1) if a <= flm[k] < b]
        v = np.concatenate([ms[k][m2 & inc[k]] for k in ks]); ALL.setdefault(nm, []).append(v)
        print(f"  冬型・雲の中 {nm}: {dist(v)}")
    vo = np.concatenate([ms[k][~wint & inc[k] & (LA >= 25) & (LA <= 45) & (LO >= 125) & (LO <= 150)] for k in range(len(P) - 1) if flm[k] < 100])
    ALL.setdefault("冬型でない・FL100 未満", []).append(vo); print(f"  (比べ)冬型でない所の雲の中 FL100 未満: {dist(vo)}")
print("\nまとめ(全部の回)")
for k, L in ALL.items(): print(f"  {k}: {dist(np.concatenate(L))}")
