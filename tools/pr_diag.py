# 2026-12-06 調べ: obsdl(Referer・Origin・cookie を付けて)
import requests, json, re
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) diag", "Referer": "https://www.data.jma.go.jp/risk/obsdl/", "Origin": "https://www.data.jma.go.jp"})
B = "https://www.data.jma.go.jp/risk/obsdl/"
r0 = S.get(B, timeout=60); print("cookie", S.cookies.get_dict().keys(), r0.status_code)
S.post(B + "top/station", data={"pd": 82}, timeout=60); S.post(B + "top/element", data={"aggrgPeriod": 9, "isTypeNumber": 1}, timeout=60)
print("cookie2", list(S.cookies.get_dict().keys()))
for ymd in (["2026", "2026", "12", "12", "5", "6"], ["2025", "2025", "8", "8", "1", "31"]):
    d = {"stationNumList": json.dumps(["s47807"]), "aggrgPeriod": "9", "elementNumList": json.dumps([["703", ""]]), "interAnnualType": "1", "ymdList": json.dumps(ymd),
         "option": json.dumps({"list": ["obs"], "nyear": 0}), "downloadFlag": "true", "rmkFlag": "1", "disconnectFlag": "1", "youbiFlag": "0", "fukenFlag": "0", "kijiFlag": "0",
         "csvFlag": "1", "jikantaiFlag": "0", "jikantaiList": "[]", "ymdLiteral": "1"}
    r = S.post(B + "show/table", data=d, timeout=120, headers={"Accept": "text/html,application/xhtml+xml"})
    print(r.status_code, r.headers.get("Content-Type"), r.headers.get("Content-Disposition"), len(r.content))
    if "html" in (r.headers.get("Content-Type") or ""): t = r.content.decode("utf-8", "replace"); print(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t[t.find("<body"):]))[:400])
    else: print(r.content.decode("cp932", "replace")[:900])
