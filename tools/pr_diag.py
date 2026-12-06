# 2026-12-06 調べ: IMOC の発雷確率の図の左の凡例(色の四角と数字)を文字の絵で見る(画像は保存しない)
import requests, io
from PIL import Image
r = requests.get("https://www.imocwx.com/guid/gd300jp.png", headers={"User-Agent": "Mozilla/5.0 (diag)", "Referer": "https://www.imocwx.com/guid.php?Type=3"}, timeout=60)
im = Image.open(io.BytesIO(r.content)).convert("RGB"); px = im.load()
M = {(0,0,192):"N", (0,96,192):"B", (0,192,192):"C", (0,192,0):"G", (192,192,0):"Y", (192,96,0):"O", (192,0,192):"M", (192,96,96):"P", (192,0,0):"R", (0,0,0):"#", (192,192,192):".", (255,255,255):" "}
for y in range(0, 225):
    print(f"{y:3d} " + "".join(M.get(px[x, y], "?") for x in range(0, 110)))
