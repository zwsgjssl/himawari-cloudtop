# 2026-12-06 調べ: IMOC の GSM ガイダンス(発雷確率)の図の色の段階だけを調べる(画像そのものは保存しない・コミットしない)
import requests, io, collections
from PIL import Image
r = requests.get("https://www.imocwx.com/guid/gd300jp.png", headers={"User-Agent": "Mozilla/5.0 (diag)", "Referer": "https://www.imocwx.com/guid.php?Type=3"}, timeout=60)
print("GET", r.status_code, len(r.content))
im = Image.open(io.BytesIO(r.content)).convert("RGB"); W, H = im.size; print("size", W, H)
px = im.load(); cnt = collections.Counter(); box = {}
for y in range(H):
    for x in range(W):
        c = px[x, y]; cnt[c] += 1
        b = box.get(c); box[c] = [min(b[0], x), min(b[1], y), max(b[2], x), max(b[3], y)] if b else [x, y, x, y]
for c, n in cnt.most_common(40): print(c, n, box[c])
# 凡例らしい所: 同じ色が 8〜40 画素の四角に固まっている物
print("小さい四角の色")
for c, n in cnt.items():
    b = box[c]; w, h = b[2] - b[0] + 1, b[3] - b[1] + 1
    if 30 <= n <= 4000 and w <= 80 and h <= 80 and n >= 0.6*w*h: print(c, n, b)
