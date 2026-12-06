# 2026-12-06 調べ: 新しい obsdl の API(top.bundle.js から)
import requests, re, json
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
B = "https://www.data.jma.go.jp/risk/obsdl/"
js = S.get(B + "web/dist/top.bundle.js", timeout=60).text; print("js", len(js))
for p in sorted(set(re.findall(r'["`](/?(?:risk/obsdl/)?(?:top|show|api)[A-Za-z0-9_/\-\.]*)["`]', js))): print(" path", p)
for k in ("aggrgPeriod", "elementNumList", "stationNumList", "interAnnualType", "weather", "天気", "csvFlag", "rmkFlag", "disconnectFlag", "youbiFlag", "fufooFlag", "jikantaiFlag", "ymdLiteral", "kijiFlag", "huukouFlag", "kijiFlag"):
    for m in list(re.finditer(re.escape(k), js))[:3]: print(" ", k, "…", js[max(0, m.start() - 120): m.start() + 160].replace("\n", " "))
st = S.post(B + "top/station", data={"pd": 82}, timeout=60).json()
print(json.dumps([m for m in st["markers"] if m.get("kind") == "station"][:3], ensure_ascii=False)[:1500])
print("福岡県の地点", len(st["markers"]), sorted(set(m.get("kansoku") for m in st["markers"])))
