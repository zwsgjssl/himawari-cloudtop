# 2026-12-06 ユーザー「(気象庁の発雷確率ガイダンスの資料)ここらへん参考にならない?」「全て進めて」
#   → 気象庁の発雷確率ガイダンス(ロジスティック回帰・−10℃高度で層別化)にならった SkAI の発雷確率の材料を、UKMET の格子で計算する。
#   Map(descent_planner.html の ltgFeat)と同じ式。どちらかを直したら両方を直す。
#   入力: Tc[L,ny,nx](℃)・U, V[L,ny,nx](kt、東向き・北向き)・RHw[L,ny,nx](% 水に対する)・cape・pr(全部の雨雪 mm/h)・rc・sc(対流性の雨・雪 mm/h)[ny,nx]・lat・lon
#   出力: 名前 → [ny,nx](3×3 升の平均でならした値。約 30km)
import numpy as np

EPS = 0.622
def es_w(Tc): return 6.112*np.exp(17.67*Tc/(Tc + 243.5))   # hPa
def z_isa(p): return 44330.8*(1 - (p/1013.25)**0.190263)/1000.0   # km
def moist_T(T0K, p0, p1, step=5.0):
    """飽和した空気塊を p0 から p1(<p0)まで持ち上げた温度(K)。T0K・p0 は同じ形の配列でよい"""
    T = np.array(T0K, dtype="f8"); p = np.array(p0, dtype="f8") + 0*T
    p1 = np.broadcast_to(np.asarray(p1, dtype="f8"), T.shape)
    Rd, cp, Lv = 287.04, 1005.7, 2.501e6
    for _ in range(400):
        m = p > p1 + 1e-6
        if not m.any(): break
        dp = np.where(m, -np.minimum(step, p - p1), 0.0)
        def rate(Tk, pp):
            es = es_w(Tk - 273.15); rs = EPS*es/np.maximum(pp - es, 1.0)
            return (Rd*Tk + Lv*rs)/(cp + Lv*Lv*rs*EPS/(Rd*Tk*Tk))/pp
        k1 = rate(T, p); Tm = T + 0.5*dp*k1; k2 = rate(Tm, p + 0.5*dp)
        T = T + dp*k2; p = p + dp
    return T
def parcel_T(Tc0, Td0, p0, p1):
    """p0 の空気塊(気温 Tc0・露点 Td0 ℃)を p1 まで持ち上げた温度(℃)。持ち上げ凝結高度(Bolton)までは乾燥断熱、その上は湿潤断熱"""
    T0 = Tc0 + 273.15; Td = np.minimum(Td0, Tc0) + 273.15
    Tl = 1.0/(1.0/(Td - 56.0) + np.log(T0/Td)/800.0) + 56.0
    pl = p0*(Tl/T0)**(1/0.2857)
    dry = pl <= p1   # 凝結高度が p1 より上 → 乾燥のまま
    Tdry = T0*(p1/p0)**0.2857
    Tm = moist_T(Tl, pl, np.full_like(Tl, p1))
    return np.where(dry, Tdry, Tm) - 273.15
def box3(A):
    A = np.asarray(A, dtype="f8"); s = np.zeros_like(A); n = np.zeros_like(A)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            B = np.roll(np.roll(A, dj, 0), di, 1); ok = np.isfinite(B); s += np.where(ok, B, 0); n += ok
    return np.where(n > 0, s/np.maximum(n, 1), np.nan)
def feats(LV, Tc, U, V, RHw, cape, pr, rc, sc, lat, lon):
    LV = np.asarray(LV, dtype="f8"); k = {int(p): i for i, p in enumerate(LV)}
    Td = lambda i: (lambda e: 243.5*np.log(e/6.112)/(17.67 - np.log(e/6.112)))(np.maximum(np.clip(RHw[i], 1, 100)/100*es_w(Tc[i]), 1e-3))
    F = {}
    F["pr"] = np.nan_to_num(pr); F["cp"] = np.nan_to_num(rc) + np.nan_to_num(sc); F["cape"] = np.nan_to_num(cape)
    # SSI = 500(700)hPa の気温 − 850(925)hPa の空気塊を持ち上げた温度
    F["ssi85"] = Tc[k[500]] - parcel_T(Tc[k[850]], Td(k[850]), 850.0, 500.0)
    F["ssi97"] = Tc[k[700]] - parcel_T(Tc[k[925]], Td(k[925]), 925.0, 700.0)
    # −10℃ の高さ(km、標準大気の気圧 → 高さ)。下から見て初めて −10℃ 以下になる面と 1 つ下の面の間を log p で直線に
    below = Tc > -10; kk = np.clip(np.argmin(below, axis=0), 1, len(LV) - 1)
    t0 = np.take_along_axis(Tc, (kk - 1)[None], 0)[0]; t1 = np.take_along_axis(Tc, kk[None], 0)[0]
    f = np.clip((t0 + 10)/np.where(t0 - t1 == 0, 1e-6, t0 - t1), 0, 1)
    lp = np.log(LV[kk - 1]) + f*(np.log(LV[kk]) - np.log(LV[kk - 1]))
    F["h10"] = np.where(below.all(0), z_isa(LV[-1]), np.where(~below[0], 0.0, z_isa(np.exp(lp))))
    # 気柱相対湿度 = 1000〜300hPa の 水蒸気の混合比 ÷ 飽和の混合比(気圧の厚さで重み)
    ii = [i for i, p in enumerate(LV) if 300 <= p <= 1000]; pp = LV[ii]
    w = np.abs(np.gradient(pp)); es = es_w(Tc[ii]); e = np.clip(RHw[ii], 0, 100)/100*es
    r = EPS*e/np.maximum(pp[:, None, None] - e, 1); rs = EPS*es/np.maximum(pp[:, None, None] - es, 1)
    F["crh"] = (r*w[:, None, None]).sum(0)/np.maximum((rs*w[:, None, None]).sum(0), 1e-9)
    # 下層の風(1000〜700hPa の平均、kt)・850〜500hPa のシアー(kt)
    lo = [i for i, p in enumerate(LV) if 700 <= p <= 1000]
    F["ul"] = np.nanmean(U[lo], axis=0); F["vl"] = np.nanmean(V[lo], axis=0)
    F["shr"] = np.hypot(U[k[500]] - U[k[850]], V[k[500]] - V[k[850]])
    # 500hPa の渦度・925/850hPa の収束(1e-5/s)
    lat = np.asarray(lat, dtype="f8"); dlat = (lat[-1] - lat[0])/(len(lat) - 1); dlon = (lon[-1] - lon[0])/(len(lon) - 1)
    R = 6371e3; dy = R*np.deg2rad(dlat); dx = R*np.cos(np.deg2rad(lat))[:, None]*np.deg2rad(dlon); ms = 0.514444
    F["vor"] = (np.gradient(V[k[500]]*ms, axis=1)/dx - np.gradient(U[k[500]]*ms, axis=0)/dy)*1e5
    F["cvg"] = -np.mean([np.gradient(U[k[p]]*ms, axis=1)/dx + np.gradient(V[k[p]]*ms, axis=0)/dy for p in (925, 850)], axis=0)*1e5
    # 下層の気温減率(1000〜850hPa、K/km)
    F["lap"] = (Tc[k[1000]] - Tc[k[850]])/(z_isa(850.0) - z_isa(1000.0))
    return {n: box3(a).astype("f4") for n, a in F.items()}
# 回帰に入れるときの形(Map と同じ)
# 2026-12-06 ユーザーが送った数値予報課報告・別冊 52 号の付録 A.2.6(発雷確率ガイダンスの説明変数)に合わせた:
#   CAPE は ×1/1000(前は平方根)、下層の風は −10℃ の高さが 3km 以上のとき ±15 m/s(29.2kt)まで、500hPa 渦度は ±99×10⁻⁶/s(= ±9.9 ×10⁻⁵)まで。
#   11-24〜12-05 の答え合わせで、確かめ 2 回とも BSS が正(−0.007/0.034 → 0.045/0.040)、一番よい ETS も今の決め方を上回った(0.104・0.128 対 0.075・0.100)
def tf(name, x, h10=None):
    x = np.asarray(x, dtype="f8")
    if name in ("pr", "cp"): return np.log1p(np.maximum(x, 0))
    if name == "cape": return np.maximum(x, 0)/1000
    if name in ("ul", "vl"): return x if h10 is None else np.where(np.asarray(h10) >= 3, np.clip(x, -29.2, 29.2), x)
    if name == "vor": return np.clip(x, -9.9, 9.9)
    return x
def h10class(h10, hourUTC):
    """−10℃ の高さの層別(気象庁と同じ): 0 = 3km 未満、1 = 3〜5km、2 = 5km 以上の午前(15〜03UTC)、3 = 5km 以上の午後(03〜12UTC)"""
    pm = (hourUTC >= 3) & (hourUTC < 12)
    return np.where(h10 < 3, 0, np.where(h10 < 5, 1, np.where(pm, 3, 2)))
def prob(coef, F, hourUTC):
    """係数(ltg_coef.json)で発雷確率 [ny,nx](0〜1、式の無い層別は nan)"""
    cls = h10class(F["h10"], hourUTC); out = np.full(F["h10"].shape, np.nan)
    for c, m in coef.get("cls", {}).items():
        c = int(c); sel = cls == c
        if not sel.any() or not m: continue
        z = np.full(sel.sum(), m["b0"])
        for n, b, mu, sd in zip(m["vars"], m["b"], m["mu"], m["sd"]):
            z += b*(tf(n, F[n][sel], F["h10"][sel]) - mu)/sd
        out[sel] = 1/(1 + np.exp(-z))
    return out
# ---- 2026-12-26 ユーザー「よろしく」(雨の予報の無い所にも発雷確率を出す)----
#   今までは「予報に雨(0.1mm/h)も対流性の雨(0.05mm/h)も無い所は確率 0」。気象台 2 年分では雷電の 33%(夏 38%)がその所で起きていた。
#   雨は無いが CAPE がある所(係数の dry: cape 以上・−10℃ の高さ h10 以上・months の月)には、別の式(dry の am・pm、時刻ごとの上げ下げ hb)を当てる。
#   雨のある所の式(cls)は変えない。Map(ltgFeatProb)と同じ決まり。どちらかを直したら両方を直す。
def slot3(hourUTC):
    """一番近い 3 時間ごとの時刻(0・3・…・21)"""
    return (np.round(np.asarray(hourUTC, dtype="f8")/3).astype(int)*3) % 24
def dry_gate(d, F, month):
    """雨の無い所の式を当てる所。month は数か F と同じ形の配列"""
    wet = (F["pr"] >= 0.1) | (F["cp"] >= 0.05)
    return np.isin(month, d.get("months", [])) & ~wet & (F["cape"] >= d["cape"]) & (F["h10"] >= d["h10"])
def dry_z(d, F, hourUTC):
    """雨の無い所の式の値(確率にする前)。hourUTC は数か F と同じ形の配列。式の無い所は nan"""
    shp = np.shape(F["h10"]); h = np.broadcast_to(slot3(hourUTC), shp); pm = (h >= 3) & (h < 12); z = np.full(shp, np.nan)
    for key, sel in (("am", ~pm), ("pm", pm)):
        m = d.get(key)
        if not m or not np.any(sel): continue
        zz = np.full(int(np.sum(sel)), m["b0"], dtype="f8")
        for n, b, mu, sd in zip(m["vars"], m["b"], m["mu"], m["sd"]): zz += b*(tf(n, np.asarray(F[n])[sel], np.asarray(F["h10"])[sel]) - mu)/sd
        hb = m.get("hb") or {}
        for hh in np.unique(h[sel]): zz[h[sel] == hh] += float(hb.get(str(int(hh)), 0.0))
        z[sel] = zz
    return z
def prob2(coef, F, hourUTC, month):
    """Map と同じ決まりで仕上げた発雷確率 [ny,nx](0〜1): 雨のある所 = 層別の式(prob)、雨の無い所 = dry の式(あれば)、ほかは 0。海岸からの距離は見ない"""
    wet = (F["pr"] >= 0.1) | (F["cp"] >= 0.05); p = np.where(wet, np.nan_to_num(prob(coef, F, hourUTC)), 0.0)
    d = coef.get("dry")
    if d:
        g = dry_gate(d, F, month)
        if np.any(g):
            z = dry_z(d, {n: np.asarray(v)[g] for n, v in F.items()}, np.broadcast_to(np.asarray(hourUTC), np.shape(F["h10"]))[g])
            p[g] = np.nan_to_num(1/(1 + np.exp(-z)))
    return p
# 2026-12-06 ユーザー「やってみて!」(別冊 48 号: 海岸から離れた格子は回帰式の作成に使わない)→ 陸から km 以内の升(島を含む)。
#   陸かどうかは global-land-mask(1km)。その点と、まわり 20・40・60km の 8 方向に陸があれば内
COAST_KM = 60
def coast_mask(lat, lon, km=COAST_KM):
    from global_land_mask import globe
    lat = np.asarray(lat, dtype="f8"); lon = np.asarray(lon, dtype="f8"); out = np.zeros(lat.shape, bool)
    for r in sorted(set([0, 20, 40, km])):
        for a in (np.arange(0, 360, 45) if r else [0]):
            dl = r/111*np.cos(np.radians(a)); dn = r/111*np.sin(np.radians(a))/np.cos(np.radians(lat))
            out |= globe.is_land(np.clip(lat + dl, -89, 89), ((lon + dn + 180) % 360) - 180)
    return out
