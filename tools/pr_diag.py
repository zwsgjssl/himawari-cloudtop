# 2026-12-06 調べ: etrn の気象台の「天気」に雷が入るか(福岡 12-05・12-06、大阪 12-06)
import requests, re
UA = {"User-Agent": "Mozilla/5.0 (diag)"}
for name, pn, bn, d in (("福岡", 82, 47807, 5), ("福岡", 82, 47807, 6), ("大阪", 62, 47772, 6), ("熊本", 86, 47819, 6)):
    u = f"https://www.data.jma.go.jp/stats/etrn/view/hourly_s1.php?prec_no={pn}&block_no={bn}&year=2026&month=12&day={d}&view="
    r = requests.get(u, headers=UA, timeout=60); r.encoding = "utf-8"; t = r.text
    rows = re.findall(r'<tr class="mtx"[^>]*>(.*?)</tr>', t, re.S); out = []
    for row in rows:
        h = re.search(r"<td[^>]*>(\d+)</td>", row); alts = re.findall(r'alt="([^"]+)"', row)
        if h and alts: out.append(f"{h.group(1)}時:{'/'.join(alts)}")
    print(name, f"12-{d:02d}", r.status_code, "行", len(rows), " ".join(out) or "天気の記録なし")
