# 2026-12-06 調べ: obsdl の天気の番号 → etrn の天気の名前(同じ日時で突き合わせ)
import requests, json, re, collections, io, csv, time
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) diag", "Referer": "https://www.data.jma.go.jp/risk/obsdl/", "Origin": "https://www.data.jma.go.jp"})
B = "https://www.data.jma.go.jp/risk/obsdl/"; S.get(B, timeout=60)
def get(st, y, m):
    d = {"stationNumList": json.dumps([st]), "aggrgPeriod": "9", "elementNumList": json.dumps([["703", ""]]), "interAnnualType": "1", "ymdList": json.dumps([str(y), str(y), str(m), str(m), "1", "31"]),
         "option": json.dumps({"list": ["obs"], "nyear": 0}), "downloadFlag": "true", "rmkFlag": "1", "disconnectFlag": "1", "youbiFlag": "0", "fukenFlag": "0", "kijiFlag": "0",
         "csvFlag": "1", "jikantaiFlag": "0", "jikantaiList": "[]", "ymdLiteral": "1"}
    r = S.post(B + "show/table", data=d, timeout=120); t = r.content.decode("cp932", "replace")
    return [row for row in csv.reader(io.StringIO(t)) if row and re.match(r"\d{4}/", row[0])]
ex = {}; cnt = collections.Counter()
for st, pn, bn in (("s47807", 82, 47807), ("s47662", 44, 47662), ("s47936", 91, 47936)):
    for y, m in ((2025, 7), (2025, 8), (2025, 12)):
        for row in get(st, y, m):
            c = row[1]; cnt[c] += 1
            if c and c not in ex: ex[c] = (st, pn, bn, row[0])
        time.sleep(1)
print("番号の数", sorted(cnt.items(), key=lambda x: -x[1]))
E = "https://www.data.jma.go.jp/stats/etrn/view/hourly_s1.php?prec_no={}&block_no={}&year={}&month={}&day={}&view="
for c, (st, pn, bn, ts) in sorted(ex.items(), key=lambda x: int(x[0]) if x[0].isdigit() else 999):
    dd, hh = ts.split(" "); y, m, d = map(int, dd.split("/")); h = int(hh.split(":")[0])
    if h == 0: h = 24; import datetime as dt; z = dt.date(y, m, d) - dt.timedelta(days=1); y, m, d = z.year, z.month, z.day
    r = S.get(E.format(pn, bn, y, m, d), timeout=60); r.encoding = "utf-8"
    nm = "?"
    for row in re.findall(r'<tr class="mtx"[^>]*>(.*?)</tr>', r.text, re.S):
        hm = re.search(r"<td[^>]*>(\d+)</td>", row)
        if hm and int(hm.group(1)) == h: a = re.findall(r'alt="([^"]+)"', row); nm = "/".join(a) or "(なし)"
    print(c, "→", nm, st, ts); time.sleep(1)
