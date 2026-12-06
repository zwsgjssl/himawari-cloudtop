# 2026-12-06 調べ: 過去の気象データ・ダウンロード(obsdl)で 1 時間ごとの「天気」が取れるか。要素の一覧・地点の一覧
import requests, re
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
B = "https://www.data.jma.go.jp/risk/obsdl/"
r = S.get(B + "index.php", timeout=60); r.encoding = "utf-8"; t = r.text
sid = re.search(r'id="sid" value="([^"]+)"', t); print("index", r.status_code, len(t), "sid", bool(sid))
for f in re.findall(r'(?:src|href)="([^"]+\.js[^"]*)"', t)[:20]: print(" js", f)
e = S.post(B + "top/element", data={"aggrgPeriod": 9, "isTypeNumber": 1}, timeout=60); e.encoding = "utf-8"
print("\n要素(1時間)", e.status_code, len(e.text))
for m in re.finditer(r'<input[^>]*id="([^"]*)"[^>]*value="([^"]*)"[^>]*>\s*(?:<[^>]+>)*\s*([^<]{0,20})', e.text): print("  ", m.group(1), m.group(2), m.group(3).strip())
st = S.post(B + "top/station", data={"pd": 82}, timeout=60); st.encoding = "utf-8"
print("\n地点(福岡県)", st.status_code, len(st.text))
for m in re.finditer(r'<div[^>]*class="station"[^>]*>.*?</div>', st.text, re.S):
    s = m.group(0); nm = re.search(r'name="stid" value="([^"]+)"', s); hid = re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', s)
    print("  ", nm.group(1) if nm else "", dict(hid))
print(st.text[:1500])
