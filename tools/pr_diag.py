import requests, re
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
js = S.get("https://www.data.jma.go.jp/risk/obsdl/web/dist/top.bundle.js", timeout=60).text
for k in ("function yb(", "function wp(", "function Cb("):
    i = js.find(k); print("##", k, js[i:i + 1500].replace("\n", " "))
