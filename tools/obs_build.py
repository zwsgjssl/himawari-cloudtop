#!/usr/bin/env python3
# v206 ユーザー「(事後検証)いいね!赤外やレーダーも既に取得済みのデータだから使えるね」
#   Claude の定時の解析が「前の回の予想が当たったか」を確かめるための、実際の観測の記録。毎時(nwp.yml の実行のたび)1 回分を足す。
#   ブランチ nwp-obs の obs/<YYYYMMDD>.json に { "hours": { "<HH>Z": 記録 } }(UTC。3 日分だけ残す)。sigmet/ に SIGMET の図(気象庁 QGMA98、新しくなったときだけ)
#   記録(時刻 H = その時の正時。雷は H の前 1 時間、ほかは H ごろの値。升 = 緯度・経度 1° の四角、キー "緯度,経度"(南西の角、整数)):
#     ltg   … 雷(気象庁 雷ナウキャスト liden)の数(5 分ごとの記録の合計)
#     rad   … レーダー(気象庁 hrpns、H の直前の 1 枚、z6)の升ごとの一番強い段階(1 = 1mm/h 未満 … 5 = 20〜30、6 = 30〜50、7 = 50〜80、8 = 80 以上)と、段階 5 以上の画素の数(rad20)
#     irmin … ひまわり B13 の一番低い温度(K、KV hima:latest の赤外。CB の目安: 215K 以下)、ctop … 雲頂 FL の一番高い所(同じく雲頂)
#     metar … 主な空港の METAR(aviationweather.gov)、sigmet … 福岡 FIR(RJJJ)の SIGMET(aviationweather.gov の国際 SIGMET)、pirep … 日本付近の PIREP・AIREP(乱気流・着氷)
#     taf   … 主な空港の TAF(aviationweather.gov)。v219 ユーザー「WX 解析の答え合わせに TAF って有用じゃない?」。
#             新しく出た TAF だけ(同じ空港・同じ発表時刻をその日と前の日の記録で見たら入れない)。{id, issue, from, to, raw}
#   どれかが取れなくても、取れた物だけで記録する(ログに理由)。同じ時刻をもう記録していれば、足りない物だけ取り直す
import argparse, warnings, datetime as dt, email.utils, gzip, io, json, math, os, sys, time
import numpy as np, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nwp_build import KV, unpack, UA, log

JMA = os.environ.get("JMA_BASE", "https://www.jma.go.jp/bosai/").rstrip("/") + "/"
AWC = os.environ.get("AWC_BASE", "https://aviationweather.gov/api/data/").rstrip("/") + "/"
AIR = os.environ.get("AIRINFO_BASE", "https://www.data.jma.go.jp/airinfo/data/pict/").rstrip("/") + "/"
LAT0, LAT1, LON0, LON1 = 20, 50, 118, 152
AIRPORTS = "RJCC,RJCH,RJCB,RJEC,RJSS,RJSN,RJAA,RJTT,RJGG,RJNK,RJBB,RJOO,RJOA,RJOM,RJOT,RJFF,RJFK,RJFT,RJFM,ROAH,ROIG"
KEEP_DAYS = 3
# 気象庁のレーダーの色(Map の RAD_LV と同じ)
RAD_RGB = np.array([[242, 242, 255], [160, 210, 255], [33, 140, 255], [0, 65, 255], [250, 245, 0], [255, 153, 0], [255, 40, 0], [180, 0, 104]], float)

def box(lat, lon): return f"{int(math.floor(lat))},{int(math.floor(lon))}"
def inside(lat, lon): return LAT0 <= lat < LAT1 and LON0 <= lon < LON1
def get(url, **kw):
    r = requests.get(url, headers=UA, timeout=kw.pop("timeout", 60), **kw); r.raise_for_status(); return r
def jt(s): return dt.datetime.strptime(s, "%Y%m%d%H%M%S")

def targets(k):
    f = {"n1": "jmatile/data/nowc/targetTimes_N1.json", "n3": "jmatile/data/nowc/targetTimes_N3.json"}[k]
    return get(JMA + f, timeout=30).json()

def obs_ltg(H):
    """H の前 1 時間の雷の数(升ごと)"""
    L = [e for e in targets("n3") if e.get("basetime") == e.get("validtime") and "liden" in (e.get("elements") or [])]
    L = [e for e in L if H - dt.timedelta(hours=1) < jt(e["validtime"]) <= H]
    out, n = {}, 0
    for e in L:
        j = get(f"{JMA}jmatile/data/nowc/{e['basetime']}/none/{e['validtime']}/surf/liden/data.geojson", timeout=30).json()
        for f in j.get("features", []):
            c = (f.get("geometry") or {}).get("coordinates") or []
            if len(c) >= 2 and inside(c[1], c[0]): k = box(c[1], c[0]); out[k] = out.get(k, 0) + 1; n += 1
    log(f"雷: {len(L)} 個の記録、{n} 回")
    return {"frames": len(L), "box": out}

def merc_x(lon, n): return (lon + 180) / 360 * n
def merc_y(lat, n): r = math.radians(lat); return (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n
def obs_rad(H):
    """H の直前のレーダー 1 枚(z6)の升ごとの一番強い段階と、20mm/h 以上の画素の数"""
    from PIL import Image
    L = [e for e in targets("n1") if e.get("basetime") == e.get("validtime") and "hrpns" in (e.get("elements") or []) and jt(e["validtime"]) <= H]
    if not L: return None
    e = max(L, key=lambda x: x["validtime"]); z = 6; n = 2 ** z
    X0, X1, Y0, Y1 = int(merc_x(122, n)), int(merc_x(150, n)), int(merc_y(47, n)), int(merc_y(24, n))
    mx, c20 = {}, {}
    for tx in range(X0, X1 + 1):
        for ty in range(Y0, Y1 + 1):
            try: r = get(f"{JMA}jmatile/data/nowc/{e['basetime']}/none/{e['validtime']}/surf/hrpns/{z}/{tx}/{ty}.png", timeout=30)
            except requests.HTTPError: continue
            a = np.asarray(Image.open(io.BytesIO(r.content)).convert("RGBA")).astype(float)
            m = a[..., 3] > 100
            if not m.any(): continue
            px = a[..., :3][m]; d = ((px[:, None, :] - RAD_RGB[None, :, :]) ** 2).sum(-1); lv = d.argmin(1) + 1; lv[d.min(1) > 90 * 90] = 0
            yy, xx = np.nonzero(m)
            lon = (tx * 256 + xx + 0.5) / (256 * n) * 360 - 180
            lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * (ty * 256 + yy + 0.5) / (256 * n)))))
            for la, lo, v in zip(np.floor(lat).astype(int), np.floor(lon).astype(int), lv):
                if v == 0 or not inside(la, lo): continue
                k = f"{la},{lo}"
                if v > mx.get(k, 0): mx[k] = int(v)
                if v >= 5: c20[k] = c20.get(k, 0) + 1
    log(f"レーダー: {e['validtime']} 升 {len(mx)}、20mm/h 以上の升 {len(c20)}")
    return {"t": e["validtime"], "max": mx, "c20": c20}

def obs_hima(kv):
    """KV hima:latest の赤外(I)の升ごとの一番低い温度、雲頂(L)の一番高い FL"""
    b = kv.get("hima:latest")
    if not b: return None, None
    head, parts = unpack(b); ir = ct = None
    if "I" in parts and head.get("ir_grid") and head.get("ir"):
        g = head["ir_grid"]; a = np.frombuffer(gzip.decompress(parts["I"]), "u1").reshape(g["ny"], g["nx"]).astype(int)
        ok = (a > 0) & (a < 255); K = np.where(ok, a + 150, 999)
        lat = g["lat0"] + g["dlat"] * np.arange(g["ny"]); lon = g["lon0"] + g["dlon"] * np.arange(g["nx"])
        out = {}
        for i in range(LAT0, LAT1):
            r = (lat >= i) & (lat < i + 1)
            if not r.any(): continue
            for j in range(LON0, LON1):
                c = (lon >= j) & (lon < j + 1)
                if not c.any(): continue
                v = int(K[np.ix_(r, c)].min())
                if v < 999: out[f"{i},{j}"] = v
        ir = {"t": head["ir"][0]["t"], "box": out}
    if "L" in parts and head.get("grid") and head.get("times"):
        g = head["grid"]; n = g["ny"] * g["nx"]; a = np.frombuffer(parts["L"][:n], "u1").reshape(g["ny"], g["nx"]).astype(int)
        F = np.where((a > 0) & (a < 255), a * 2, -1)
        lat = g["lat0"] + g["dlat"] * np.arange(g["ny"]); lon = g["lon0"] + g["dlon"] * np.arange(g["nx"])
        out = {}
        for i in range(LAT0, LAT1):
            r = (lat >= i) & (lat < i + 1)
            if not r.any(): continue
            for j in range(LON0, LON1):
                c = (lon >= j) & (lon < j + 1)
                if not c.any(): continue
                v = int(F[np.ix_(r, c)].max())
                if v > 0: out[f"{i},{j}"] = v
        ct = {"t": head["times"][0]["t"], "box": out}
    log(f"赤外 {ir and ir['t']}・雲頂 {ct and ct['t']}")
    return ir, ct

# v207 ユーザー「答え合わせに UKMET も使えるんじゃない?」→ UKMET(英国気象局の全球モデル。気象庁とは別のモデル)の回ごとに、
#   解析(T+0)と 12 時間予想(T+12)を 1° の升ごとにまとめて ukmo/<回>.json に(KV の ukmo:meta と ukmo/<回>/<予報時刻>)。新しい回が出たときだけ。
#   jet = FL300〜450 の最大風速(kt)と その FL、vws = FL250〜450 の上下の層の風の差(kt/1000ft)、ti1 = Ellrod TI1(×1e-7/s²、FL250〜450)。vws・ti1 は升の中の 90 パーセンタイルの、一番大きい層の値、
#   trop = 圏界面の FL(升の平均)、fz = 0℃ の高さ(FL、升の平均)、ice = 湿度 85% 以上・気温 0〜−15℃ の層の FL [下, 上]
#   T+0 は観測を取り込んだ直後の値なので、ジェット・シアー・圏界面の「実際に近い姿」として事後検証に使う(観測そのものではない)。T+12 は気象庁の予想と比べる 2 つ目のモデル
UK_V = 8   # v2026-11-15 ユーザー「揺れやすい雲かどうかを天気図も含めて AI で総合的に判定」→ 雲の層(cld)・雲の中の湿った空気での安定度(msz)・CAPE(cape)・雨と対流性の割合(pr)を足した。 v7: v2026-10-20 ユーザー「TI1 廃止で Ri とシアーでいい」→ 高さごとのシアー(vwz)とシアーの分布(vws_dist)を足した。 v2026-10-19 高さごとの TI1(tiz)・Ri(riz)を足した。  # v210 TI1 の分布(ti1_dist。Map のしきい値を決めるため)を足した。 v209 絶対渦度(慣性不安定)を足した。v208 風向・風向の変わり方・Ri を足した。 v208 風向・風向の変わり方・Ri を足した。 まとめ方を変えたら上げる(同じ回でも作り直す)
def p2fl(p): return (1 - (np.asarray(p, float) / 1013.25) ** 0.190263) * 145442.16 / 100
def obs_ukmo(kv, d):
    import warnings; warnings.simplefilter("ignore", RuntimeWarning)   # 全部が欠けの升の nanmax
    m = kv.get("ukmo:meta")
    if not m: return
    m = json.loads(m); run = m.get("run_id"); f = os.path.join(d, "ukmo", f"{run}.json")
    if not run: return
    if os.path.exists(f):
        try:
            if json.load(open(f, encoding="utf-8")).get("v") == UK_V: return
        except Exception: pass
    g, lv = m["grid"], np.array(m["lv"], float); ny, nx, L = g["ny"], g["nx"], len(lv); FL = p2fl(lv)
    lat = g["lat0"] + g["dlat"] * np.arange(ny); lon = g["lon0"] + g["dlon"] * np.arange(nx)
    rows = {i: np.nonzero((lat >= i) & (lat < i + 1))[0] for i in range(LAT0, LAT1)}; cols = {j: np.nonzero((lon >= j) & (lon < j + 1))[0] for j in range(LON0, LON1)}
    out = {"v": UK_V, "run": m.get("run"), "model": "UKMET", "wind_fl": [300, 340, 360, 390, 410], "unit": {"jet": "kt・FL", "vws": "kt/1000ft", "ti1": "1e-7/s2", "trop": "FL", "fz": "FL", "ice": "FL", "cld": "FL [下, 上] の並び", "msz": "K/km(ms_fl の層ごと)", "cape": "J/kg", "pr": "[mm/h, 対流性 %]"}}
    for s in m.get("slices", []):
        if s.get("lead") not in (0, 12): continue
        b = kv.get(s["key"]); ixb = kv.get(s["ix"]) if s.get("ix") else None; rhb = kv.get(s["rh"]) if s.get("rh") else None
        if not b: continue
        a = np.frombuffer(b, "<i2"); n3 = L * 3 * ny * nx
        X = a[:n3].reshape(L, 3, ny, nx).astype(float); X[X == -32768] = np.nan; X /= 10
        T, U, V = X[:, 0], X[:, 1], X[:, 2]; S = np.hypot(U, V)
        tp = a[n3:n3 + ny * nx].reshape(ny, nx).astype(float); tp[tp == -32768] = np.nan; tpfl = p2fl(tp / 10)
        TI = np.frombuffer(ixb, "<i2").reshape(L, 1, ny, nx)[:, 0].astype(float) / 10 if ixb else None
        RH = np.frombuffer(rhb, "u1").reshape(L, ny, nx).astype(float) if rhb else None
        if RH is not None: RH[RH == 255] = np.nan
        # v2026-11-15 圏界面の後ろの面: CAPE(J/kg)、降水・対流性の雨・対流性の雪(mm/h ×10)。古い回には無い
        pl_ = ny * nx; o_ = n3 + pl_; CAPE = PR = None
        if a.size >= o_ + pl_:
            CAPE = a[o_:o_ + pl_].reshape(ny, nx).astype(float); CAPE[CAPE == -32768] = np.nan
        if a.size >= o_ + 4 * pl_:
            PR = a[o_ + pl_:o_ + 4 * pl_].reshape(3, ny, nx).astype(float); PR[PR == -32768] = np.nan; PR /= 10
        # v210 ユーザー「TI1 だとかなり広範囲が塗られる」→ Map の塗りのしきい値を決めるため、日本付近(24〜46N・122〜148E)の FL300〜410 の層の TI1 の格子点の分布
        if TI is not None:
            jl = (lat >= 24) & (lat <= 46); jo = (lon >= 122) & (lon <= 148); lvs = (FL >= 290) & (FL <= 420)
            tv = TI[lvs][:, jl][:, :, jo].ravel(); tv = tv[np.isfinite(tv)]
            if tv.size:
                dist = {"n": int(tv.size), "pct": {str(q): round(float(np.percentile(tv, q)), 1) for q in (50, 75, 90, 95, 98, 99, 99.5)},
                        "ge": {str(t): round(float((tv >= t).mean() * 100), 2) for t in (4, 6, 8, 12, 16, 20, 30, 40)}}
                out.setdefault("ti1_dist", {})["t0" if s.get("lead") == 0 else "f12"] = dist
                log(f"ukmo TI1 分布 lead {s.get('lead')}: {dist}")
        up = (FL >= 300) & (FL <= 450); mid = (FL >= 250) & (FL <= 450)
        Sj = np.where(up[:, None, None], S, np.nan)
        dV = np.hypot(np.diff(U, axis=0), np.diff(V, axis=0)) / (np.diff(FL)[:, None, None] / 10)   # kt / 1000ft
        okv = (mid[:-1] & mid[1:])[:, None, None]; VW = np.where(okv, dV, np.nan)
        # v2026-10-20 シアーの分布(日本付近 24〜46N・122〜148E の FL290〜420 の層。AI の強さの段を決めるため)
        jl = (lat >= 24) & (lat <= 46); jo = (lon >= 122) & (lon <= 148); lmid = (FL[:-1] + FL[1:]) / 2; ls = (lmid >= 290) & (lmid <= 420)
        vv = dV[ls][:, jl][:, :, jo].ravel(); vv = vv[np.isfinite(vv)]
        if vv.size:
            out.setdefault("vws_dist", {})["t0" if s.get("lead") == 0 else "f12"] = {"n": int(vv.size), "pct": {str(q): round(float(np.percentile(vv, q)), 1) for q in (50, 75, 90, 95, 98, 99, 99.5)},
                "ge": {str(t): round(float((vv >= t).mean() * 100), 2) for t in (6, 9, 12, 15)}}
        fzi = np.argmax(T <= 0, axis=0); fz = np.where(np.any(T <= 0, axis=0), FL[fzi], np.nan)
        ic = (RH >= 85) & (T <= 0) & (T >= -15) if RH is not None else None
        # v208 ユーザー「風速は弱いけど風向が変わるからだと思う」→ 風向とその変わり方、リチャードソン数(Ri)も
        #   wind = 升の平均の風 [風向°, kt] を 300・250・225・200・175hPa(≈FL300・340・360・390・410)で
        #   turn = FL300〜450 の上下の層で風向が何度変わるか(どちらの層も 5kt 以上の所。升の 90 パーセンタイル)
        #   ri = FL300〜450 の上下の層の Ri(安定度 ÷ シアーの 2 乗。小さいほど揺れやすい、0.25 未満は乱れやすい目安。升の 10 パーセンタイルの一番小さい層)
        WLV = [k for k, p in enumerate(lv) if p in (300, 250, 225, 200, 175)]
        A1, A2 = np.degrees(np.arctan2(U[:-1], V[:-1])), np.degrees(np.arctan2(U[1:], V[1:]))
        TRN = np.abs((A2 - A1 + 180) % 360 - 180); TRN = np.where((S[:-1] >= 5) & (S[1:] >= 5) & okv, TRN, np.nan)
        TH = (T + 273.15) * (1000 / lv[:, None, None]) ** 0.2857
        dz = 287 * ((T[:-1] + T[1:]) / 2 + 273.15) / 9.81 * np.log(lv[:-1, None, None] / lv[1:, None, None])
        N2 = 9.81 / ((TH[:-1] + TH[1:]) / 2) * np.diff(TH, axis=0) / dz
        SH2 = ((np.diff(U, axis=0) * 0.5144) ** 2 + (np.diff(V, axis=0) * 0.5144) ** 2) / dz ** 2
        RI = np.where(okv, np.clip(N2 / np.maximum(SH2, 1e-9), -5, 50), np.nan)
        # v209 ユーザー「慣性不安定は今回のエリアではどうだった?」→ 絶対渦度 η = ζ + f(×1e-5/s)。北半球で η < 0 = 慣性不安定(高気圧側の CAT の目安。Knox)
        #   avo = FL300〜450 の層ごとの升の 10 パーセンタイルの一番小さい値と、η < 0 の点の割合(%、一番多い層)
        R_E, OM = 6.371e6, 7.292e-5
        yy = np.radians(lat) * R_E; xx = np.radians(lon) * R_E
        coslat = np.cos(np.radians(lat))[:, None]
        Um, Vm = U * 0.5144, V * 0.5144
        dvdx = np.gradient(Vm, xx, axis=2) / coslat; dudy = np.gradient(Um * coslat, yy, axis=1) / coslat
        ETA = (dvdx - dudy + 2 * OM * np.sin(np.radians(lat))[:, None]) * 1e5
        ETA = np.where(up[:, None, None], ETA, np.nan)
        # v2026-11-15 雲の性質(揺れる対流性の雲か、揺れにくい層状の雲か)を AI が判定するための材料:
        #   SAT = 雲の中(湿度 ≧ 95%、−20℃ 未満は ≧ 96.25%。湿度は 0℃ 未満が氷に対する値。Map の雲頂UK と同じ)
        #   MS = 隣の面の間の層の、飽和相当温位 θe*(0℃ 未満は氷に対する飽和・昇華熱)の上下の差 K/km(上下どちらの面も雲の中の点だけ)。
        #        負 = 雲の中で不安定(対流が起きる)、0〜1 = 中立に近い、大きいほど安定(層状で滑らか)
        SAT = MS = None
        if RH is not None:
            SAT = RH >= np.where(T < -20, 96.25, 95)
            TKs = T + 273.15; ew = 6.112 * np.exp(17.67 * T / (T + 243.5)); ei = 6.112 * np.exp(22.46 * T / (272.62 + T)); es = np.where(T < 0, ei, ew)
            rs = 0.622 * es / (lv[:, None, None] - es); Lh = np.where(T < 0, 2.834e6, 2.5e6)
            THE = TKs * (1000 / lv[:, None, None]) ** 0.2857 * np.exp(Lh * rs / (1004 * TKs))
            MS = np.where(SAT[:-1] & SAT[1:], np.diff(THE, axis=0) / (dz / 1000), np.nan)
        LC = [k for k in range(L - 1) if FL[k] >= 30 and FL[k + 1] <= 430]
        out["ms_fl"] = [int(round((FL[k] + FL[k + 1]) / 20) * 10) for k in LC]
        rec = {"t": s["t"], "jet": {}, "vws": {}, "ti1": {}, "trop": {}, "fz": {}, "ice": {}, "wind": {}, "turn": {}, "ri": {}, "avo": {}, "tiz": {}, "riz": {}, "vwz": {}, "cld": {}, "msz": {}, "cape": {}, "pr": {}}
        # v2026-10-19 ユーザー「Ri と TI1 見ても上の方が揺れ小さそうよね」(羽田〜千歳: 芯 FL390 より上は smooth、FL330〜370 は L〜LP)
        #   → AI が CAT の高さの範囲を「芯 ± 5000ft」でなく層で決められるように、高さごとの値も置く:
        #   tiz = prof_fl の各面の TI1(升の 90 パーセンタイル)、riz = ri_fl の各層(隣の面の間)の Ri(升の 10 パーセンタイル)
        MI = [k for k in range(L) if mid[k]]; LI = [k for k in range(L - 1) if mid[k] and mid[k + 1]]
        out["prof_fl"] = [int(round(FL[k] / 10) * 10) for k in MI]; out["ri_fl"] = [int(round((FL[k] + FL[k + 1]) / 20) * 10) for k in LI]
        with np.errstate(all="ignore"):
            for i, ri in rows.items():
                for j, cj in cols.items():
                    if not len(ri) or not len(cj): continue
                    k = f"{i},{j}"; sl = np.ix_(ri, cj)
                    sj = Sj[(slice(None),) + sl]
                    if np.isfinite(sj).any():
                        pl = np.nanmax(sj.reshape(L, -1), axis=1); li = int(np.nanargmax(np.where(np.isfinite(pl), pl, -1)))
                        rec["jet"][k] = [int(np.nanmax(sj)), int(round(FL[li] / 10) * 10)]
                    # シアー・TI1 は 10km の格子で 1 点だけ飛び抜けることがあるので、升の中の上位 10%(90 パーセンタイル)を層ごとに出して、一番大きい層の値
                    vw = VW[(slice(None),) + sl].reshape(VW.shape[0], -1)
                    if np.isfinite(vw).any(): rec["vws"][k] = round(float(np.nanmax(np.nanpercentile(vw, 90, axis=1))), 1)
                    if np.isfinite(vw).any():   # v2026-10-20 vwz = ri_fl の各層のシアー(kt/1000ft、升の 90 パーセンタイル)
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore"); vp = np.nanpercentile(vw, 90, axis=1)
                        rec["vwz"][k] = [None if not np.isfinite(vp[q]) else round(float(vp[q]), 1) for q in LI]
                    if TI is not None:
                        t_ = TI[mid][(slice(None),) + sl].reshape(int(mid.sum()), -1)
                        if t_.size and np.isfinite(t_).any(): rec["ti1"][k] = round(float(np.nanmax(np.nanpercentile(t_, 90, axis=1))), 1)
                    v = np.nanmean(tpfl[sl])
                    if np.isfinite(v): rec["trop"][k] = int(round(v / 10) * 10)
                    v = np.nanmean(fz[sl])
                    if np.isfinite(v): rec["fz"][k] = int(round(v / 5) * 5)
                    uu = np.nanmean(U[WLV][(slice(None),) + sl].reshape(len(WLV), -1), axis=1); vv = np.nanmean(V[WLV][(slice(None),) + sl].reshape(len(WLV), -1), axis=1)
                    if np.isfinite(uu).all(): rec["wind"][k] = [[int(round((np.degrees(np.arctan2(-a_, -b_)) + 360) % 360)), int(round(np.hypot(a_, b_)))] for a_, b_ in zip(uu, vv)]
                    t_ = TRN[(slice(None),) + sl].reshape(TRN.shape[0], -1)
                    if np.isfinite(t_).any(): rec["turn"][k] = int(round(float(np.nanmax(np.nanpercentile(t_, 90, axis=1)))))
                    r_ = RI[(slice(None),) + sl].reshape(RI.shape[0], -1)
                    if np.isfinite(r_).any(): rec["ri"][k] = round(float(np.nanmin(np.nanpercentile(r_, 10, axis=1))), 2)
                    if np.isfinite(r_).any():
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore"); rp = np.nanpercentile(r_, 10, axis=1)
                        rec["riz"][k] = [None if not np.isfinite(rp[q]) else round(float(rp[q]), 2) for q in LI]
                    if TI is not None:
                        tz = TI[MI][(slice(None),) + sl].reshape(len(MI), -1)
                        if np.isfinite(tz).any():
                            with warnings.catch_warnings():
                                warnings.simplefilter("ignore"); tp_ = np.nanpercentile(tz, 90, axis=1)
                            rec["tiz"][k] = [None if not np.isfinite(v_) else round(float(v_), 1) for v_ in tp_]
                    e_ = ETA[(slice(None),) + sl].reshape(L, -1)
                    if np.isfinite(e_).any():
                        rec["avo"][k] = [round(float(np.nanmin(np.nanpercentile(e_, 10, axis=1))), 1), int(round(float(np.nanmax(np.nanmean(np.where(np.isfinite(e_), e_ < 0, np.nan), axis=1)) * 100)))]
                    if ic is not None:
                        lay = np.any(ic[(slice(None),) + sl].reshape(L, -1), axis=1)
                        if lay.any(): rec["ice"][k] = [int(FL[lay].min()), int(FL[lay].max())]
                    if SAT is not None:
                        # cld = 雲の層 [[下の FL, 上の FL], …](升の半分以上の点が雲の中の面が続く所)、msz = ms_fl の層ごとの雲の中の安定度 K/km(升の中央値。雲の中の点が 3 割未満の層は null)
                        sf = np.nanmean(SAT[(slice(None),) + sl].reshape(L, -1), axis=1) >= 0.5; lays = []; k0 = None
                        for q in range(L + 1):
                            on = q < L and sf[q] and FL[q] >= 10
                            if on and k0 is None: k0 = q
                            if not on and k0 is not None: lays.append([int(round(FL[k0] / 10) * 10), int(round(FL[q - 1] / 10) * 10)]); k0 = None
                        if lays: rec["cld"][k] = lays
                        m_ = MS[(slice(None),) + sl].reshape(L - 1, -1); fr = np.mean(np.isfinite(m_), axis=1)
                        if (fr[LC] >= 0.3).any():
                            with warnings.catch_warnings():
                                warnings.simplefilter("ignore"); md = np.nanmedian(m_, axis=1)
                            rec["msz"][k] = [round(float(md[q]), 1) if fr[q] >= 0.3 and np.isfinite(md[q]) else None for q in LC]
                    if CAPE is not None:
                        v = np.nanmax(CAPE[sl])
                        if np.isfinite(v) and v >= 50: rec["cape"][k] = int(round(v / 10) * 10)
                    if PR is not None:
                        tot = PR[0][sl]; cv = PR[1][sl] + np.nan_to_num(PR[2][sl])
                        if np.isfinite(tot).any() and np.nanmax(tot) >= 0.5:   # [升の最大 mm/h, 升の雨のうち対流性の割合 %]
                            rec["pr"][k] = [round(float(np.nanmax(tot)), 1), int(round(100 * min(1.0, float(np.nansum(cv)) / max(1e-6, float(np.nansum(tot))))))]
        out["t0" if s["lead"] == 0 else "f12"] = rec
    if "t0" not in out: return
    os.makedirs(os.path.dirname(f), exist_ok=True); json.dump(out, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    ud = os.path.dirname(f)
    for old in sorted(os.listdir(ud))[:-12]: os.remove(os.path.join(ud, old))   # 3 日分(1 日 4 回)
    log(f"UKMET {run}: 升 {len(out['t0']['jet'])}、最大風速 {max(v[0] for v in out['t0']['jet'].values()) if out['t0']['jet'] else '-'}kt")

def awc(path, **params):
    r = requests.get(AWC + path, params=params, headers=UA, timeout=60)
    if r.status_code == 204: return []
    r.raise_for_status(); return r.json()

def obs_metar():
    j = awc("metar", ids=AIRPORTS, format="json", hours=1)
    out = [{"id": m.get("icaoId"), "t": m.get("reportTime") or m.get("obsTime"), "raw": m.get("rawOb"), "lat": m.get("lat"), "lon": m.get("lon"),
            "wdir": m.get("wdir"), "wspd": m.get("wspd"), "wgst": m.get("wgst"), "wx": m.get("wxString")} for m in j if isinstance(m, dict)]
    log(f"METAR: {len(out)} 通"); return out

def obs_taf(seen):
    """v219 TAF。seen = もう記録した (空港, 発表時刻) の集まり"""
    j = awc("taf", ids=AIRPORTS, format="json")
    out = []
    for m in j if isinstance(j, list) else []:
        if not isinstance(m, dict): continue
        iid, iss, raw = m.get("icaoId"), m.get("issueTime") or m.get("bulletinTime"), m.get("rawTAF") or m.get("rawOb")
        if not iid or not raw or (iid, str(iss)) in seen: continue
        cv = lambda v: dt.datetime.fromtimestamp(v, dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ") if isinstance(v, (int, float)) else v
        out.append({"id": iid, "issue": str(iss), "from": cv(m.get("validTimeFrom")), "to": cv(m.get("validTimeTo")), "raw": raw})
    log(f"TAF: 新しい物 {len(out)} 通(全体 {len(j) if isinstance(j, list) else '?'} 通"
        + (f"、項目 {sorted(j[0].keys())}" if isinstance(j, list) and j and isinstance(j[0], dict) else "") + ")"); return out

def obs_sigmet():
    # 2026-12-27 aviationweather.gov の API の資料で isigmet に廃止予定の印が付いた → 新しい sigmet(国際 + 米国内の書き方の物。項目の名前は同じ)から取る。
    #   取れないときだけ前の isigmet。下で福岡 FIR の物だけ残すので、記録の中身は今までと同じ
    try: j = awc("sigmet", format="json")
    except Exception as e:
        log(f"SIGMET: 新しい取り先(sigmet)が取れない({repr(e)[:80]})→ isigmet"); j = awc("isigmet", format="json")
    out = []
    for s in j if isinstance(j, list) else []:
        if not isinstance(s, dict): continue
        fir = str(s.get("firId") or s.get("icaoId") or "") + " " + str(s.get("firName") or "")
        if "RJJJ" not in fir and "FUKUOKA" not in fir.upper(): continue
        out.append({k: s.get(k) for k in ("firId", "seriesId", "hazard", "qualifier", "base", "top", "validTimeFrom", "validTimeTo", "dir", "spd", "chng", "coords", "rawSigmet") if k in s})
    firs = sorted({str(s.get("firId") or s.get("icaoId")) for s in j if isinstance(s, dict)}) if isinstance(j, list) else []
    log(f"SIGMET(福岡 FIR): {len(out)} 件(全体 {len(j) if isinstance(j, list) else '?'} 件、FIR {len(firs)}: {' '.join(firs)[:300]}"
        + (f"、項目 {sorted(j[0].keys())}" if isinstance(j, list) and j and isinstance(j[0], dict) else "") + ")"); return out

def obs_pirep():
    j = awc("pirep", format="json", bbox=f"{LAT0},{LON0},{LAT1},{LON1}", age=1)
    # 2026-10-14 確かめ: 同じ書き方でアメリカは 44 通返る(書き方は正しい)。日本付近は PIREP・AIREP がほとんど流れていない(0 通が普通)
    out = []
    for p in j if isinstance(j, list) else []:
        if not isinstance(p, dict): continue
        lat, lon = p.get("lat"), p.get("lon")
        if lat is None or lon is None or not inside(float(lat), float(lon)): continue
        q = {k: p.get(k) for k in ("obsTime", "lat", "lon", "fltLvl", "acType", "tbInt1", "tbType1", "tbBas1", "tbTop1", "icgInt1", "icgBas1", "icgTop1", "wxString", "rawOb", "pirepType") if p.get(k) not in (None, "")}
        out.append(q)
    log(f"PIREP・AIREP(日本付近): {len(out)} 通"); return out

def sigmet_png(d):
    """気象庁の SIGMET の図(新しくなったときだけ保存。8 枚まで)"""
    r = get(AIR + "sigmet/QGMA98.png", timeout=60)
    lm = r.headers.get("Last-Modified"); t = email.utils.parsedate_to_datetime(lm).astimezone(dt.timezone.utc).strftime("%Y%m%d%H%M") if lm else dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M")
    sd = os.path.join(d, "sigmet"); os.makedirs(sd, exist_ok=True); f = os.path.join(sd, f"QGMA98_{t}.png")
    if not os.path.exists(f): open(f, "wb").write(r.content); log(f"SIGMET の図: {t}")
    for old in sorted(os.listdir(sd))[:-8]: os.remove(os.path.join(sd, old))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="ブランチ nwp-obs の中身のフォルダ(書き足す)")
    ap.add_argument("--dry-kv", default="", help="KV の代わりのフォルダ(試験用)")
    a = ap.parse_args()
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None); H = now.replace(minute=0, second=0, microsecond=0)
    od = os.path.join(a.dir, "obs"); os.makedirs(od, exist_ok=True)
    f = os.path.join(od, H.strftime("%Y%m%d") + ".json")
    day = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {"hours": {}}
    rec = day["hours"].get(H.strftime("%HZ"), {})
    seen = set()   # v219 もう記録した TAF(その日と前の日)
    pf = os.path.join(od, (H - dt.timedelta(days=1)).strftime("%Y%m%d") + ".json")
    for dd in [day] + ([json.load(open(pf, encoding="utf-8"))] if os.path.exists(pf) else []):
        for hh, r_ in dd.get("hours", {}).items():
            if hh == H.strftime("%HZ") and dd is day: continue
            for t_ in r_.get("taf") or []: seen.add((t_.get("id"), str(t_.get("issue"))))
    jobs = [("ltg", lambda: obs_ltg(H)), ("rad", lambda: obs_rad(H)), ("metar", obs_metar), ("sigmet", obs_sigmet), ("pirep", obs_pirep), ("taf", lambda: obs_taf(seen))]
    for name, fn in jobs:
        if rec.get(name): continue   # 取れている物は取り直さない(空の SIGMET・PIREP は取り直す)
        try:
            v = fn()
            if v is not None: rec[name] = v
        except Exception as e: log(f"{name}: 取れませんでした {e}")
    if "irmin" not in rec or "ctop" not in rec:
        try:
            ir, ct = obs_hima(KV(a.dry_kv or None))
            if ir: rec["irmin"] = ir
            if ct: rec["ctop"] = ct
        except Exception as e: log(f"赤外・雲頂: 取れませんでした {e}")
    try: obs_ukmo(KV(a.dry_kv or None), a.dir)
    except Exception as e: log(f"UKMET: まとめられませんでした {e}")
    try: sigmet_png(a.dir)
    except Exception as e: log(f"SIGMET の図: 取れませんでした {e}")
    rec["at"] = now.strftime("%Y-%m-%dT%H:%MZ")
    day["hours"][H.strftime("%HZ")] = rec
    json.dump(day, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for old in sorted(os.listdir(od)):   # 3 日より古い日を消す
        if old.endswith(".json") and old[:8] < (H - dt.timedelta(days=KEEP_DAYS)).strftime("%Y%m%d"): os.remove(os.path.join(od, old))
    open(os.path.join(a.dir, "README.md"), "w", encoding="utf-8").write("事後検証用の観測の記録(tools/obs_build.py が毎時に書き足す。3 日分)。obs/<UTC の日>.json の hours.<HH>Z\n")
    log(f"{f} に {H.strftime('%HZ')} を記録: " + ", ".join(k for k in rec if k != "at"))

if __name__ == "__main__":
    main()
