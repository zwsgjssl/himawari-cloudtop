# 2026-12-06 調べ: UKMET(AWS)の残っている一番古い回と数 / 気象庁 etrn の気象台の 1 時間ごとの値に「雷」が入るか
import requests, re, xml.etree.ElementTree as ET
S3 = "https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com"; runs, tok = [], None
while True:
    q = {"list-type": "2", "delimiter": "/", "prefix": "global-deterministic-10km/"}
    if tok: q["continuation-token"] = tok
    r = requests.get(S3 + "/", params=q, timeout=60); t = r.text
    runs += re.findall(r"<Prefix>global-deterministic-10km/([^<]+)/</Prefix>", t)
    m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", t)
    if not m: break
    tok = m.group(1)
print("UKMET の回", len(runs), runs[:3], runs[-3:])
UA = {"User-Agent": "Mozilla/5.0 (diag)"}
# 福岡管区気象台(prec_no=82, block_no=47807) 2026-12-05 の 1 時間ごと
for u in ["https://www.data.jma.go.jp/stats/etrn/view/hourly_s1.php?prec_no=82&block_no=47807&year=2026&month=12&day=5&view=",
          "https://www.data.jma.go.jp/stats/etrn/view/10min_s1.php?prec_no=82&block_no=47807&year=2026&month=12&day=5&view="]:
    r = requests.get(u, headers=UA, timeout=60); r.encoding = "utf-8"; t = r.text
    print("\n", u.split("/view/")[1][:14], r.status_code, len(t))
    hd = re.findall(r"<th[^>]*>([^<]*)</th>", t); print("見出し", [h for h in hd if h.strip()][:40])
    imgs = sorted(set(re.findall(r'<img[^>]+src="([^"]+)"[^>]*alt="([^"]*)"', t))); print("天気の絵", imgs[:20])
    rows = re.findall(r"<tr class=\"mtx\"[^>]*>(.*?)</tr>", t, re.S)
    for row in rows[16:24]: print("  ", re.sub(r"<[^>]+>", "|", row).replace("||", "|")[:300])
