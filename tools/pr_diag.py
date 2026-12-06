# 2026-12-06 調べ: 下層悪天予想図(詳細版)の画像を 2 枚取って見る(九州・関東)
import requests, os
os.makedirs("out", exist_ok=True); S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
for a in ("Fig801", "Fig305"):
    for t in ("Lsigp_", "Lsigw_", "Lsig_"):
        u = f"https://www.data.jma.go.jp/airinfo/data/pict/low-level_sigwx_p/{t}{a}.png"; r = S.get(u, timeout=30)
        print(u, r.status_code, len(r.content), r.headers.get("last-modified"))
        if r.ok: open(f"out/{t}{a}.png", "wb").write(r.content)
