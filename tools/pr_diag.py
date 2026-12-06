import requests, re
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
js = S.get("https://www.data.jma.go.jp/risk/obsdl/web/dist/top.bundle.js", timeout=60).text
for k in ("SET_YMD_LIST\",payload", "type:\"SET_YMD_LIST\"", "csrf", "token", "PHPSESSID", "sid", "ea=", "const ea", "Ly(", "function Ly"):
    for m in list(re.finditer(re.escape(k), js))[:2]: print("##", k, "…", js[max(0, m.start() - 400): m.start() + 500].replace("\n", " "))
