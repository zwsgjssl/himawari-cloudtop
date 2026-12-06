# 2026-12-06 調べ: 積乱雲情報の設定(xml)と時刻の一覧・データの URL
import requests, re, os, json
os.makedirs("out", exist_ok=True); S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
B = "https://www.data.jma.go.jp/omaad/aviation/jp/cci/"
x = S.get(B + "table/cci.properties__623f864eebb89069c755.xml", timeout=30); x.encoding = "utf-8"
print("xml", x.status_code, len(x.text)); print(x.text[:6000])
open("out/cci.xml", "w").write(x.text)
for u in sorted(set(re.findall(r'(?:https?:)?//[^\s"<>]+|\.{0,2}/[A-Za-z0-9_./{}-]+\.(?:json|png|geojson|xml)', x.text)))[:60]: print("URL らしき", u)
