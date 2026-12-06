import requests, re
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
js = S.get("https://www.data.jma.go.jp/risk/obsdl/web/dist/top.bundle.js", timeout=60).text
for k in ("show/table", "top/station", "kansoku", "ymdList", "FormData", "method:\"POST\"", "fetch("):
    for m in list(re.finditer(re.escape(k), js))[:4]: print("##", k, "…", js[max(0, m.start() - 300): m.start() + 400].replace("\n", " "))
