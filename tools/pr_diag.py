# 2026-12-06 調べ: obsdl で福岡の 1 時間ごとの天気(703)を CSV で取る
import requests, json
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
B = "https://www.data.jma.go.jp/risk/obsdl/"
S.get(B, timeout=60)
st = S.post(B + "top/station", data={"pd": 82}, timeout=60).json()
print([ (m["stid"], m["stname"], m["kansoku"]) for m in st["markers"] if m.get("kind") == "station" and m["stid"].startswith("s")][:10])
for ymd in (["2026", "2026", "12", "12", "5", "6"],):
    d = {"stationNumList": json.dumps(["s47807"]), "aggrgPeriod": "9", "elementNumList": json.dumps([["703", ""]]), "interAnnualType": "1", "ymdList": json.dumps(ymd),
         "option": json.dumps({"list": ["obs"], "nyear": 0}), "downloadFlag": "true", "rmkFlag": "1", "disconnectFlag": "1", "youbiFlag": "0", "fukenFlag": "0", "kijiFlag": "0",
         "csvFlag": "1", "jikantaiFlag": "0", "jikantaiList": "[]", "ymdLiteral": "1"}
    r = S.post(B + "show/table", data=d, timeout=120)
    print(r.status_code, r.headers.get("Content-Type"), r.headers.get("Content-Disposition"), len(r.content))
    import re; t = r.content.decode("utf-8", "replace"); print(re.sub(r"<[^>]+>", " ", t[t.find("<body"):])[:1500])
