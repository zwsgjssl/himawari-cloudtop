#!/usr/bin/env python3
# 2026-12-08 ユーザー「ukmet精度を落とさずに圧縮して容量を小さくしたりできない?」→ 全球の区画 1 時刻分で、値を変えない圧縮の大きさを比べる
import gzip, lzma, os, sys, tempfile, time, zlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ukmo_build as ub, ukmo_global as ug
import brotli, zstandard, zopfli.gzip as zg

def planes_pred(a2, mode):
    """a2: [planes, ny, nx] int → 残差(int32)"""
    a = a2.astype("i4"); r = a.copy()
    if mode == "x": r[:, :, 1:] = a[:, :, 1:] - a[:, :, :-1]
    elif mode == "2d":   # 左+上−左上
        r[:, :, 1:] = a[:, :, 1:] - a[:, :, :-1]
        r[:, 1:, 0] = a[:, 1:, 0] - a[:, :-1, 0]
        r[:, 1:, 1:] = a[:, 1:, 1:] - (a[:, 1:, :-1] + a[:, :-1, 1:] - a[:, :-1, :-1])
    elif mode == "med":  # PNG/LOCO-I の中央値予測
        L, U, UL = a[:, 1:, :-1], a[:, :-1, 1:], a[:, :-1, :-1]
        p = np.where(UL >= np.maximum(L, U), np.minimum(L, U), np.where(UL <= np.minimum(L, U), np.maximum(L, U), L + U - UL))
        r[:, :, 1:] = a[:, :, 1:] - a[:, :, :-1]; r[:, 1:, 0] = a[:, 1:, 0] - a[:, :-1, 0]; r[:, 1:, 1:] = a[:, 1:, 1:] - p
    return r

def pack16(r):   # 残差 → zigzag → 下位・上位のバイトを分けて並べる
    z = ((r << 1) ^ (r >> 31)).astype("u4"); z = np.minimum(z, 65535).astype("<u2")
    return z.astype("u1").tobytes() + (z >> 8).astype("u1").tobytes()

def pack8(r):
    return ((r << 1) ^ (r >> 31)).astype("u1").tobytes()

def main():
    run = next((r for r in ub.list_runs(2) if ub.run_ready(r)), None); lead = 12
    for SY, SX in [(3, 2), (1, 1)]:
        ug.SY, ug.SX = SY, SX; t0 = time.time()
        with tempfile.TemporaryDirectory() as w: lat, lon, Tc, U, V, TPh, rhb, CAPE, PRS = ug.build(run, lead, w)
        print(f"== 回 {run} PT{lead} 間引き {SY}x{SX} 格子 {len(lat)}x{len(lon)} 読み {time.time()-t0:.0f}秒", flush=True)
        tl = ug.tiles(lat, lon, Tc, U, V, TPh, rhb, CAPE, PRS)
        keys = sorted(tl); 
        keys = keys[::24] if SY == 1 else keys[::8]   # 時間がかかるので区画を減らす(割合を見る)
        S = {}; T = {}
        def add(k, b, t): S[k] = S.get(k, 0) + len(b); T[k] = T.get(k, 0) + t
        for key in keys:
            raw = gzip.decompress(tl[key][0]); n16, n8, nx = np.frombuffer(raw[4:16], "<u4"); nx = int(nx)
            body = raw[16:16 + 2*n16]
            # 元(差分→バイト分け)を取り出し、値に戻す
            by = np.frombuffer(body, "u1"); d = (by[:n16].astype("u2") | (by[n16:].astype("u2") << 8)).view("<i2").reshape(-1, nx)
            a16 = np.cumsum(d.astype("i4"), axis=1).astype("<i2")
            e = np.frombuffer(raw[16+2*n16:], "u1").reshape(-1, nx); a8 = np.cumsum(e.astype("u4"), axis=1).astype("u1")
            ny = a8.shape[0] // 25
            p16 = a16.reshape(-1, ny, nx); p8 = a8.reshape(25, ny, nx)
            pre = raw   # 今の並べ方(gzip を取ったもの)
            t = time.time(); add("今: gzip-9", gzip.compress(pre, 9, mtime=0), time.time()-t)
            if SY > 1: t = time.time(); add("今の並べ: zopfli(gzip のまま)", zg.compress(pre, numiterations=5), time.time()-t)
            t = time.time(); add("今の並べ: brotli-11", brotli.compress(pre, quality=11, lgwin=24), time.time()-t)
            t = time.time(); add("今の並べ: zstd-19", zstandard.ZstdCompressor(level=19).compress(pre), time.time()-t)
            if SY == 1: pass
            else: t = time.time(); add("今の並べ: xz-9e", lzma.compress(pre, preset=9 | lzma.PRESET_EXTREME), time.time()-t)
            for mode in ["2d", "med"]:
                r16 = planes_pred(p16, mode); r8 = planes_pred(p8.astype("i2"), mode) & 255
                r8 = np.where(r8 > 127, r8 - 256, r8)
                pay = pack16(r16) + pack8(r8.astype("i4"))
                t = time.time(); add(f"{mode} 予測: gzip-9", gzip.compress(pay, 9, mtime=0), time.time()-t)
                if SY > 1: t = time.time(); add(f"{mode} 予測: zopfli", zg.compress(pay, numiterations=5), time.time()-t)
                t = time.time(); add(f"{mode} 予測: brotli-11", brotli.compress(pay, quality=11, lgwin=24), time.time()-t)
                if SY > 1: t = time.time(); add(f"{mode} 予測: xz-9e", lzma.compress(pay, preset=9 | lzma.PRESET_EXTREME), time.time()-t)
            # 戻るかの確かめ(med・16bit)
            r = planes_pred(p16, "med")
        base = S["今: gzip-9"]
        print(f"区画 {len(keys)} 個(全体 {len(tl)})。今の 1 時刻全体の目安 {base*len(tl)/len(keys)/1e6:.1f}MB")
        for k in S: print(f"  {k:28s} {S[k]/base*100:5.1f}%  ({S[k]/1e6:7.2f}MB, {T[k]:6.1f}秒)")
main()
