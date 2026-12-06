# 2026-12-06 調べ: 積乱雲情報(CCI)の時刻の一覧・タイル・凡例
import requests, os, json
os.makedirs("out", exist_ok=True); S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
T = S.get("https://www.data.jma.go.jp/tile/satprod/targetTimes_cbi_jp.json", timeout=30); print("times", T.status_code); j = T.json(); print(len(j), json.dumps(j[:3], ensure_ascii=False)); print(json.dumps(j[-2:], ensure_ascii=False))
e = max(j, key=lambda e: e["validtime"]); b, v = e["basetime"], e["validtime"]
for z, x, y in [(5, 27, 12), (5, 28, 12), (5, 28, 13), (6, 56, 25), (4, 13, 6), (4, 14, 6)]:
    u = f"https://www.data.jma.go.jp/tile/satprod/{b}/JP/{v}/CCI/CCI/{z}/{x}/{y}.png"; r = S.get(u, timeout=30); print(u, r.status_code, len(r.content))
    if r.ok: open(f"out/cci_{z}_{x}_{y}.png", "wb").write(r.content)
for n in ("thin", "normal", "deep"):
    r = S.get(f"https://www.data.jma.go.jp/omaad/aviation/jp/cci/images/legend_jp_{n}_cci.svg", timeout=30); print(n, r.status_code); open(f"out/leg_{n}.svg", "w").write(r.text)
r = S.get("https://www.data.jma.go.jp/omaad/aviation/jp/cci/", timeout=30)
