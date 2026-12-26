# 2026-12-06 ユーザー「全て進めて」(気象庁の発雷確率ガイダンスにならった SkAI の発雷確率)
#   ブランチ ltg-data の data/feat/*.npz(tools/ltg_eval.py が 3 時間ごとに残す材料と答え)から、−10℃ の高さで層別したロジスティック回帰の式を作り、
#   tools/ltg_coef.json に書く(ukmo_build.py が UKMET のデータと一緒に Map へ渡す)。
#   気象庁と同じ: 必ず使う = 雨の強さ(pr)・CAPE・SSI(−10℃ が 3km 未満は 925-700hPa、ほかは 850-500hPa)、残り 3 つを候補から AIC で選ぶ。
#   作るときの層別は境目を重ねる(3.5km 未満・2.5〜5.5km・4.5km 以上の午前・午後)。答えは 30km 以内・前後 1 時間半の雷(lab3)。
#   2026-12-26 --stations があるときは、式は 4 つの層別とも気象台 2 年分から作り、LIDEN(上の npz)は確率の大きさ合わせと確かめに使う(下の stations)。
#   使い方: python3 tools/ltg_fit.py <npz のフォルダ> [...] [--out tools/ltg_coef.json] [--label lab3|lab1] [--stations <ltg-data の data/stw>]
import os, sys, glob, json, itertools, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import ltg_feat as lf
CAND = ["crh", "h10", "ul", "vl", "shr", "vor", "lap", "cp", "cvg"]
MINPOS = 150   # 層別ごとに要る雷の升の数(足りない層別は式を作らない → Map は今の決め方)
def load(dirs, label):
    rows = []
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, "*.npz"))):
            z = np.load(f, allow_pickle=False); meta = json.loads(str(z["meta"]))
            if label == "lab3" and meta.get("frames3", 0) < 30: continue   # 前後 1 時間半の雷がそろっていない回は使わない
            # 2026-12-06 Actions が遅れて動くと、気象庁の雷の画面(約 3 時間分しか残らない)が消えていて、雷なしの答えになっていた(12-05 21Z・12-06 00Z)。
            #   前後 30 分の画面がそろっていない回は lab1 でも使わない(古い材料は frames1 が無いので frames3 で見る)
            if label == "lab1" and meta.get("src") != "backfill" and meta.get("frames1", 13 if meta.get("frames3", 0) >= 24 else 0) < 12: continue
            if label not in z.files: continue
            names = list(z["names"]); X = z["X"].astype("f8"); y = z[label].astype(bool)
            v = dt.datetime.strptime(meta["valid"], "%Y-%m-%dT%H:%MZ")
            land = np.asarray(z["land"]).astype(bool) if "land" in z.files else np.zeros(len(y), bool)
            # 2026-12-06 気象庁と同じく、海岸から 60km より遠い升は使わない(別冊 48 号)。11-24〜12-05 の確かめで BSS 0.04 → 0.17/0.02、ETS 0.18/0.15(今の決め方 0.14/0.13)
            m = lf.coast_mask(z["lat"], z["lon"])
            rows.append((names, X[m], y[m], v, land[m]))
    return rows
def irls(X, y, lam=1e-3, it=30):
    n, k = X.shape; A = np.c_[np.ones(n), X]; b = np.zeros(k + 1)
    for _ in range(it):
        z = A @ b; p = 1/(1 + np.exp(-np.clip(z, -30, 30))); W = np.maximum(p*(1 - p), 1e-6)
        H = A.T @ (A*W[:, None]) + lam*np.eye(k + 1); g = A.T @ (y - p) - lam*b
        d = np.linalg.solve(H, g); b += d
        if np.max(np.abs(d)) < 1e-6: break
    z = A @ b; p = 1/(1 + np.exp(-np.clip(z, -30, 30)))
    ll = float(np.sum(np.where(y, np.log(np.maximum(p, 1e-12)), np.log(np.maximum(1 - p, 1e-12)))))
    return b, ll
def design(D, vars_):
    cols = [lf.tf(v, D[v], D["h10"]) for v in vars_]; M = np.stack(cols, 1)
    mu = np.nanmean(M, 0); sd = np.nanstd(M, 0); sd = np.where(sd > 1e-9, sd, 1)
    return np.nan_to_num((M - mu)/sd), mu, sd
def fit_class(D, y, ssi, must=None, cand=None, k=3, H=None):
    """must(無ければ 雨・CAPE・SSI)+ cand から k 個を AIC で選ぶ。H[n, q] があれば、その列(時刻のダミー)も一緒に入れて、その係数を hx に返す"""
    must = must or ["pr", "cape", ssi]; cand = CAND if cand is None else cand; q = 0 if H is None else H.shape[1]; best = None
    for c in itertools.combinations([v for v in cand if v not in must], k):
        vars_ = must + list(c); X, mu, sd = design(D, vars_); b, ll = irls(X if H is None else np.c_[X, H], y)
        aic = -2*ll + 2*(len(vars_) + 1 + q)
        if best is None or aic < best[0]: best = (aic, vars_, b, mu, sd)
    aic, vars_, b, mu, sd = best; n = len(vars_)
    out = {"vars": vars_, "b0": float(b[0]), "b": [float(x) for x in b[1:1 + n]], "mu": [float(x) for x in mu], "sd": [float(x) for x in sd], "aic": float(aic)}
    if q: out["hx"] = [float(x) for x in b[1 + n:]]
    return out
def cls_masks(h10, hr):
    pm = (hr >= 3) & (hr < 12)
    return {0: h10 < 3.5, 1: (h10 >= 2.5) & (h10 < 5.5), 2: (h10 >= 4.5) & ~pm, 3: (h10 >= 4.5) & pm}
def build(rows, sel_rows, dry=False):
    names = rows[0][0]; idx = {n: i for i, n in enumerate(names)}
    X = np.concatenate([rows[r][1] for r in sel_rows]); y = np.concatenate([rows[r][2] for r in sel_rows])
    hr = np.concatenate([np.full(len(rows[r][2]), rows[r][3].hour) for r in sel_rows])
    D = {n: X[:, idx[n]] for n in names}
    wet = (D["pr"] >= 0.1) | (D["cp"] >= 0.05)   # 雨も対流性の雨も無い所は確率 0 にするので、式は雨のある所だけで作る
    if dry:   # 2026-12-26 雨の無い所の式(下の DRY)を当てる升
        mo = np.concatenate([np.full(len(rows[r][2]), rows[r][3].month) for r in sel_rows]); wet = lf.dry_gate(DRY, D, mo)
    return {n: v[wet] for n, v in D.items()}, y[wet], hr[wet]
MINSPLIT = 2000   # 2026-12-06 ユーザー「00Z までは塗られてるのに 03Z からほとんど塗られてない」→ −10℃ が 5km 以上の 午前/午後 は、どちらかの雷の升がこれより少なければ分けない
def fit_all(rows, sel_rows, log=print):
    D, y, hr = build(rows, sel_rows); out = {}
    M = cls_masks(D["h10"], hr)
    #   冬は午後(03〜12UTC)の −10℃ 5km 以上の雷が少なく(南西諸島くらい)、午後の式が弱いので、03Z で同じ雨雲の確率が急に下がっていた。
    #   気象庁が午前・午後を分けるのは夏の熱雷のため(別冊 40 号)。データが足りないうちは 1 つの式にして 2・3 に同じ物を入れる
    #   11-24〜12-05 の確かめ(式の無い層別も埋めて全部の升で): 分けない 0.12/0.13、3km で 2 つ 0.20/0.16、3・5km で 3 つ 0.19/0.10、気象庁の 4 つ 0.18/0.17(10% で区切った ETS。今の決め方 0.14/0.15)
    #   → 冬のうちは「3km 未満・以上」の 2 つ(5km 以上の層別にも 3km 以上の式を入れる)。午前・午後どちらも雷の升が MINSPLIT 以上たまったら気象庁と同じ 4 つ
    if min(int(y[M[2]].sum()), int(y[M[3]].sum())) < MINSPLIT:
        M = {0: D["h10"] < 3.5, 1: D["h10"] >= 2.5}; log(f"  −10℃ は 3km 未満・以上の 2 つだけ(5km 以上の午前・午後の雷の升が {MINSPLIT} 未満)")
    for c, m in M.items():
        npos = int(y[m].sum())
        if npos < MINPOS: log(f"  層別 {c}: 雷の升 {npos}(足りないので式なし)"); out[str(c)] = None; continue
        out[str(c)] = fit_class({n: v[m] for n, v in D.items()}, y[m], "ssi97" if c == 0 else "ssi85")
        log(f"  層別 {c}: 升 {int(m.sum())}・雷の升 {npos}・使う材料 {out[str(c)]['vars']}")
    if "2" not in out: out["2"] = out["1"]
    if "3" not in out: out["3"] = out["2"]
    return out
def score(rows, sel_rows, coef, log=print, tag=""):
    D, y, hr = build(rows, sel_rows)
    cls = lf.h10class(D["h10"], hr); p = np.zeros(len(y)); has = np.zeros(len(y), bool)
    for c, m in coef.items():
        if not m: continue
        s = cls == int(c); z = np.full(s.sum(), m["b0"])
        for n, b, mu, sd in zip(m["vars"], m["b"], m["mu"], m["sd"]): z += b*(lf.tf(n, D[n][s], D["h10"][s]) - mu)/sd
        p[s] = 1/(1 + np.exp(-z)); has[s] = True
    old = (D["cape"] >= 100) & (D["cp"] >= 0.3) & (D["cvg"] >= 3)
    clim = y[has].mean() if has.any() else 0
    bs = float(np.mean((p[has] - y[has])**2)) if has.any() else np.nan; bs0 = float(np.mean((clim - y[has])**2)) if has.any() else np.nan
    res = {"cells": int(has.sum()), "pos": int(y[has].sum()), "bss": (1 - bs/bs0) if bs0 else None, "th": {}}
    def ets(M, Y):
        a = int((M & Y).sum()); b = int((M & ~Y).sum()); c = int((~M & Y).sum()); n = len(Y); ar = (a + b)*(a + c)/max(n, 1)
        return {"hit_rate": a/max(a + b, 1), "pod": a/max(a + c, 1), "ets": (a - ar)/max(a + b + c - ar, 1e-9), "n": a + b}
    for th in (0.1, 0.2, 0.3, 0.4, 0.5): res["th"][str(th)] = ets(has & (p >= th), y & has)
    res["old"] = ets(has & old, y & has)
    log(f"  {tag} 升 {res['cells']}・雷の升 {res['pos']}・BSS {res['bss']:.3f}" if res["bss"] is not None else f"  {tag} 式なし")
    for th, r in res["th"].items(): log(f"    確率 {float(th)*100:.0f}% 以上: 当たり {r['hit_rate']*100:.0f}%・拾えた {r['pod']*100:.0f}%・ETS {r['ets']:.3f}・升 {r['n']}")
    r = res["old"]; log(f"    (今の決め方 CAPE100・対流性の雨 0.3・収束 3): 当たり {r['hit_rate']*100:.0f}%・拾えた {r['pod']*100:.0f}%・ETS {r['ets']:.3f}・升 {r['n']}")
    return res

# ---- 2026-12-06 ユーザー「(気象庁の過去の気象データ)ここからデータ使えない?」「よろしく。時間はかけていいよ」----
#   夏型(−10℃ 5km 以上、午前・午後)の式は、冬の LIDEN だけでは作れない。そこで 官署 153 地点の 1 時間ごとの天気(2024-12〜2026-11、番号 15 = 雷電)と、
#   同じ時刻・地点の UKMET の材料(AWS に残っている回から作り直した物)で作る。答えは「その地点で前後 1 時間に雷電」。
#   地点の確率は「30km 以内」より小さいので、LIDEN の −10℃ 5km 以上・午前の升で a + s×(式の値) に合わせ直し、午前・午後の両方に使う
#   (午後の升は冬の南西諸島ばかりで合わせ直しが崩れたため)。確かめ(年を入れ替え): 夏の最良 ETS 0.127・0.095(LIDEN だけの式 0.090・0.066、前の決め方 0.045・0.044)
OBS_ONLY = True
def load_st(stdir, dry=False):
    import glob as _g
    W = np.load(os.path.join(stdir, "wx.npz")); codes = W["codes"]; T0 = np.datetime64(str(W["t0"]).replace("Z", ""))
    allst = json.load(open(os.path.join(stdir, "stations.json"))); st = json.load(open(os.path.join(stdir, "feat", "stations.json")))
    idx = np.array([[x["id"] for x in allst].index(x["id"]) for x in st]); Xs, Vs = [], []; names = None
    for f in sorted(_g.glob(os.path.join(stdir, "feat", "st_*.npz"))):
        z = np.load(f); names = [str(n) for n in z["names"]]; Xs.append(z["X"].astype("f4")); Vs.append(np.array([np.datetime64(str(v).replace("Z", "")) for v in z["valid"]]))
    if not Xs: return None
    X = np.concatenate(Xs); V = np.concatenate(Vs); h = ((V - T0)/np.timedelta64(1, "h")).astype(int); C = codes[idx]
    # 2026-12-26 2 年で雷電(番号 15)を 1 回も報告していない地点は使わない(153 地点のうち 95。特別地域気象観測所などで、自動の天気に雷電が無い)。
    #   入れると「雷があったのに雷電なし」が 6 割の地点で混ざる(雷電のある 58 地点 = 気象台・測候所)
    if OBS_ONLY: ob = (C == 15).any(1); X = X[:, ob]; C = C[ob]
    win = np.stack([C[:, np.clip(h + d, 0, C.shape[1] - 1)] for d in (-1, 0, 1)]); have = (win >= 0).any(0).T; thun = (win == 15).any(0).T
    nt, ns, _ = X.shape; tt = np.repeat(np.arange(nt), ns); m = have.ravel()
    D = {n: X[:, :, i].ravel()[m].astype("f8") for i, n in enumerate(names)}; hr = (V[tt[m]].astype("datetime64[h]").astype(int) % 24)
    wet = (D["pr"] >= 0.1) | (D["cp"] >= 0.05)
    if dry:   # 2026-12-26 雨の無い所の式を作る組(作るときは −10℃ の高さの境目を 0.5km 重ねる。雨のある所の層別と同じ考え)
        mo = V[tt[m]].astype("datetime64[M]").astype(int) % 12 + 1; wet = lf.dry_gate({**DRY, "h10": DRY["h10"] - 0.5}, D, mo)
    return {n: v[wet] for n, v in D.items()}, thun.ravel()[m][wet], hr[wet]
def zof(m, D):
    z = np.full(len(D["h10"]), m["b0"])
    for n, b, mu, sd in zip(m["vars"], m["b"], m["mu"], m["sd"]): z += b*(lf.tf(n, D[n], D["h10"]) - mu)/sd
    return z
# ---- 2026-12-26 ユーザー「発雷確率については、気象台 2 年分から作って。全季節分」----
#   層別 0〜3 の式を全部、気象台 2 年分(4 つの季節を 2 回ずつ)から作る。前は −10℃ 5km 未満(0・1)だけ LIDEN(2026-12 に集め始めた冬の分だけ)で作っていた。
#   LIDEN は確率の大きさ合わせ(気象台の「その地点・前後 1 時間」→「30km 以内・前後 1 時間半」)にだけ使う。a + s×(式の値) を係数に畳み込む:
#     0・1 … その層別の雷の升が MINCAL 以上あれば自分の升で。足りないか s が 0.2〜3 の外なら、全部の層別の升で合わせた値
#     2・3 … 前(2026-12-06 の summer)と同じ。−10℃ 5km 以上・午前の升で合わせて、午前・午後の両方に使う
#   確かめ 1(気象台を年で入れ替え: 片方の年で作り、もう片方の年の雷電で見る。式の変わる 0・1 の所の AUC。前 = 2026-12-20 の LIDEN の式。雷電を報告する 58 地点):
#     冬 0.87 → 0.93・春 0.89 → 0.93・夏 0.89 → 0.90・秋 0.84 → 0.91(1 年 0.88 → 0.93。2・3 は前から気象台なので変わらない)
#   確かめ 2(LIDEN 12-11〜25。その日より前の日だけで作って確かめる。海岸から 60km までの升ぜんぶで、予報に雨の無い所の雷も数える):
#     BSS 0.05 → 0.21・20% 以上の ETS 0.15 → 0.25・10% 以上で拾えた雷 38 → 67%(当たり 20 → 25%)。
#     LIDEN だけの式は、作る期間に無かった型の雷(12-17 の日本海側 721 升)を 1 つも拾えなかった(気象台の式は 83%)
#   Map(ltgFeatProb)は変えなくてよい(係数の形は同じ。作り物の場で Map と Python の確率が同じになるのを確かめた)
MINCAL = 1000   # 100 だと嵐 2〜3 個ぶんの升で合わせることになる(確かめ 2 で 100 → 1000: BSS 0.20 → 0.21、12-21〜25 だけなら 0.14 → 0.16)
_BASE = {}
def st_base(STD, log=print):
    """気象台から作った層別 0〜3 の式(大きさを合わせる前)。作るのは 1 回だけ"""
    if not _BASE:
        Ds, ys, hs = STD; M = cls_masks(Ds["h10"], hs)
        for k in (0, 1, 2, 3):
            _BASE[k] = fit_class({n: v[M[k]] for n, v in Ds.items()}, ys[M[k]], "ssi97" if k == 0 else "ssi85")
            log(f"  気象台 層別 {k}: 組 {int(M[k].sum())}・雷電 {int(ys[M[k]].sum())}・使う材料 {_BASE[k]['vars']}")
    return _BASE
def stations(STD, rows, sel_rows, log=print):
    """層別 0〜3 の式を気象台から作り、sel_rows の LIDEN の升で大きさを合わせて返す(係数に畳み込む)"""
    base = st_base(STD, log); D, y, hr = build(rows, sel_rows); c = lf.h10class(D["h10"], hr); z = np.zeros(len(y))
    for k in (0, 1, 2, 3):
        s = c == k; z[s] = zof(base[k], {n: v[s] for n, v in D.items()})
    def cal(s):   # 合わせる升が足りない(冬の確かめの片方など)ときは 2026-12-06 に全部の回で合わせた値
        return np.array(irls(z[s][:, None], y[s])[0]) if y[s].sum() >= 100 else np.array([1.3, 0.9])
    allc = cal(np.ones(len(y), bool)); ab = {}; how = {}
    for k in (0, 1):
        s = c == k; ab[k] = allc; how[k] = "全部の升"
        if y[s].sum() >= MINCAL:
            own = cal(s)
            if 0.2 <= own[1] <= 3: ab[k] = own; how[k] = "自分の升"
    ab[2] = ab[3] = cal(c == 2); how[2] = how[3] = "5km 以上・午前の升"
    res = {}
    for k in (0, 1, 2, 3):
        m = base[k]; s = c == k
        res[str(k)] = {**m, "b0": float(ab[k][0] + ab[k][1]*m["b0"]), "b": [float(ab[k][1]*b) for b in m["b"]], "src": "stations"}
        log(f"  層別 {k}: LIDEN の升 {int(s.sum())}・雷 {int(y[s].sum())} → {how[k]}で合わせ直し a={ab[k][0]:.2f} s={ab[k][1]:.2f}")
    return res, allc
# ---- 2026-12-26 ユーザー「よろしく」(雨の予報の無い所にも発雷確率を出す)----
#   「予報に雨も対流性の雨も無い所は確率 0」の決まりで、気象台 2 年分の雷電の 33%(冬 18・春 31・夏 38・秋 29%)は最初から出せなかった。
#   雨は無いが CAPE 100 以上の所には、気象台 2 年分から作った別の式(dry)を当てる。雨のある所の式(層別 0〜3)は変えない。
#   決め方(気象台を年で入れ替えて、全部の所 = 雨の有る無しに関わらず で確かめた):
#     ・1 つの式で雨あり・なしをまとめるより、分けた方がよい(まとめると雨のある所の確率まで悪くなる)
#     ・当てる所 = CAPE 100 以上・−10℃ の高さ 3km 以上・3〜11 月。冬(12〜2 月)は 2 年で雷電 5 回だけで、LIDEN の 12 月では出しすぎた(足すと BSS 0.21 → 0.20)ので当てない。
#       −10℃ 3km 未満(冬型)も 2 年で 14 回だけなので当てない
#     ・式は 午前(12〜03UTC)・午後(03〜12UTC)の 2 つ。CAPE・SSI(850-500)+ 候補から 4 つ + 時刻(3 時間ごと)の上げ下げ(hb)。
#       雨の無い所の雷は午後の熱雷が多く、時刻で 7 倍ちがう(地点の雷電 09UTC 4.5%、00UTC 0.6%)。時刻と 4 つ目の材料を入れると、その所の AUC 0.884 → 0.894
#   確かめ(雷電を報告する 58 地点。同じ広さ = 全部の所の上から 10% を塗ったとき拾える雷電。今 → dry を足す): 春 68 → 88%・夏 58 → 70%・秋 68 → 83%・冬は同じ(1 年 65 → 86%)。
#     上から 5% では 58 → 68%・2% では 40 → 42%、AUC 0.79 → 0.95。dry の所だけの AUC は 2 年とも 0.90。ただし雷電の多さは年で 2 倍ちがう(992 回と 452 回)ので、大きさは LIDEN で合わせる
#   分かっている弱み: 南西諸島(北緯 30 度より南)は、雨のある所の式も dry も約 2 倍(夏は 2.5 倍)出しすぎ(島の上は同じ不安定でも雷が少ない)。直すなら式に地域の項が要る(未実施)
#   大きさ合わせ: 当てる月の LIDEN の雷の升が MINCAL 以上たまったら自分の升で、それまでは雨のある所ぜんぶで合わせた値(stations の allc)。
#     LIDEN の材料は 2026-12 からなので、最初の春までは確かめられない。たまってからは dry_ok(何も出さないより悪ければ出さない)で見張る
DRY = {"cape": 100, "h10": 3.0, "months": [3, 4, 5, 6, 7, 8, 9, 10, 11]}
DRY_SLOTS = {"am": [12, 15, 18, 21, 0], "pm": [3, 6, 9]}   # 最初の時刻が基準(hb = 0)
DRY_CAND = CAND + ["pr", "ssi97"]   # cp(対流性の雨)は CAND に入っている
DRY_MINCHK = 100
_DBASE = {}
def dry_base(STDD, log=print):
    """気象台から作った雨の無い所の式(大きさを合わせる前)。作るのは 1 回だけ"""
    if not _DBASE:
        Ds, ys, hs = STDD; s3 = lf.slot3(hs)
        for key, slots in DRY_SLOTS.items():
            m = np.isin(s3, slots); H = np.stack([(s3[m] == t).astype("f8") for t in slots[1:]], 1)
            f = fit_class({n: v[m] for n, v in Ds.items()}, ys[m], None, must=["cape", "ssi85"], cand=DRY_CAND, k=4, H=H)
            f["hb"] = {str(slots[0]): 0.0, **{str(t): x for t, x in zip(slots[1:], f.pop("hx"))}}; _DBASE[key] = f
            log(f"  気象台 雨の無い所 {key}: 組 {int(m.sum())}・雷電 {int(ys[m].sum())}・使う材料 {f['vars']}・時刻の上げ下げ {dict((t, round(x, 2)) for t, x in f['hb'].items())}")
    return _DBASE
def dry(STDD, rows, sel_rows, pool, log=print):
    """雨の無い所の式を、sel_rows の LIDEN の升(当てる月だけ)で大きさを合わせて返す。足りなければ pool(雨のある所ぜんぶで合わせた値)"""
    base = dry_base(STDD, log); D, y, hr = build(rows, sel_rows, dry=True); ab = np.array(pool, dtype="f8"); how = "雨のある所ぜんぶの値"
    if y.sum() >= MINCAL:
        own = np.array(irls(lf.dry_z(base, D, hr)[:, None], y)[0])
        if 0.2 <= own[1] <= 3: ab = own; how = "自分の升"
    out = dict(DRY)
    for key, m in base.items():
        out[key] = {**m, "b0": float(ab[0] + ab[1]*m["b0"]), "b": [float(ab[1]*b) for b in m["b"]], "hb": {t: float(ab[1]*x) for t, x in m["hb"].items()}, "src": "stations"}
    log(f"  雨の無い所: LIDEN の升 {len(y)}・雷 {int(y.sum())} → {how}で合わせ直し a={ab[0]:.2f} s={ab[1]:.2f}")
    return out
def score_dry(rows, sel_rows, d, log=print, tag=""):
    D, y, hr = build(rows, sel_rows, dry=True)
    if not len(y): log(f"  {tag} 雨の無い所: 当てる月の LIDEN がまだ無い"); return {"cells": 0, "pos": 0}
    p = 1/(1 + np.exp(-lf.dry_z(d, D, hr))); bs = float(np.mean((p - y)**2)); bs0 = float(np.mean(y)); res = {"cells": int(len(y)), "pos": int(y.sum()), "bs": bs, "bs_zero": bs0, "th": {}}
    for th in (0.1, 0.2, 0.3):
        M = p >= th; res["th"][str(th)] = {"n": int(M.sum()), "hit_rate": float(y[M].mean()) if M.any() else 0.0, "pod": float(y[M].sum()/max(y.sum(), 1))}
    log(f"  {tag} 雨の無い所: 升 {res['cells']}・雷の升 {res['pos']}・ブライア {bs:.5f}(何も出さないと {bs0:.5f})・" + "・".join(f"{float(t)*100:.0f}% 以上 当たり {r['hit_rate']*100:.0f}% 拾えた {r['pod']*100:.0f}% 升 {r['n']}" for t, r in res["th"].items()))
    return res
def main():
    a = sys.argv[1:]; out = "tools/ltg_coef.json"; label = "lab3"
    if "--out" in a: i = a.index("--out"); out = a[i + 1]; del a[i:i + 2]
    if "--label" in a: i = a.index("--label"); label = a[i + 1]; del a[i:i + 2]
    stdir = None
    if "--stations" in a: i = a.index("--stations"); stdir = a[i + 1]; del a[i:i + 2]
    rows = load(a, label)
    STD = load_st(stdir) if stdir else None
    if STD: print(f"気象台: 雨のある組 {len(STD[1])}・雷電 {int(STD[1].sum())}")
    STDD = load_st(stdir, dry=True) if stdir else None
    if STDD: print(f"気象台: 雨の無い所の式を作る組({DRY['months'][0]}〜{DRY['months'][-1]} 月・CAPE {DRY['cape']} 以上・−10℃ {DRY['h10'] - 0.5}km 以上){len(STDD[1])}・雷電 {int(STDD[1].sum())}")
    if not rows: print("材料がありません"); return
    days = np.array([r[3].day for r in rows]); print(f"回 {len(rows)}({rows[0][3]:%m-%d %H}Z〜{rows[-1][3]:%m-%d %H}Z)・答え {label}")
    # 2026-12-26 気象台の材料があれば 4 つの層別とも気象台から(LIDEN だけで作るのは、気象台の材料を渡さなかったときだけ)
    def make(sel):   # → 雨のある所の式(層別 0〜3)と、雨の無い所の式(気象台の材料があるときだけ)
        if not STD: return fit_all(rows, sel), None
        cls, pool = stations(STD, rows, sel); return cls, (dry(STDD, rows, sel, pool) if STDD else None)
    # 確かめ: 日の偶数・奇数で分けて作り、もう片方で当たりを見る
    ev = {}; evd = {}
    for f in (0, 1):
        tr = [k for k in range(len(rows)) if days[k] % 2 != f]; te = [k for k in range(len(rows)) if days[k] % 2 == f]
        if not tr or not te: continue
        print(f"確かめ {f + 1}: 作る {len(tr)} 回 → 確かめる {len(te)} 回")
        c, d = make(tr); ev[str(f)] = score(rows, te, c, tag="確かめ")
        if d: evd[str(f)] = score_dry(rows, te, d, tag="確かめ")
    # 2026-12-06 最初の式(11-24〜12-05 の 102 回、答えは雷のその時刻の 1 回分)は、確かめで 20% 以上の ETS が今の決め方より低かった(0.092/0.063 対 0.075/0.100)。
    #   今の決め方に両方の確かめで負けない式だけを Map に出す(ok)。出さないときは Map は今の決め方のまま
    # 2026-12-06 答えが「その時刻の前後」(lab1)のうちは確率が低めに出るので、10% を境に比べる(lab3 は気象庁と同じ 20%)
    t0 = "0.1" if label == "lab1" else "0.2"
    ok = bool(ev) and all(e["th"][t0]["ets"] >= e["old"]["ets"] for e in ev.values())
    print("Map に出す" if ok else f"Map には出さない({float(t0)*100:.0f}% 以上の ETS が今の決め方に届かない)")
    # 2026-12-26 雨の無い所の式: LIDEN で確かめられる回(その所の雷の升が DRY_MINCHK 以上)で「何も出さない」より悪ければ、Map に出さない(今までどおり雨のある所だけ)
    dry_ok = all(not (e.get("pos", 0) >= DRY_MINCHK and e["bs"] >= e["bs_zero"]) for e in evd.values())
    if evd and not dry_ok: print("雨の無い所の式は Map に出さない(何も出さないより悪い)")
    print("全部の回で作る")
    coef, d = make(list(range(len(rows))))
    json.dump({"made": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "label": label, "n_times": len(rows),
               "span": [rows[0][3].strftime("%Y-%m-%dT%H:%MZ"), rows[-1][3].strftime("%Y-%m-%dT%H:%MZ")],
               "th": [float(t0)], "ok": ok, "coast_km": lf.COAST_KM, "stations": bool(STD), "cls": coef, "dry": d if d and dry_ok else None, "check": ev, "dry_check": evd}, open(out, "w"), ensure_ascii=False, indent=1)
    print("書いた", out)
if __name__ == "__main__": main()
