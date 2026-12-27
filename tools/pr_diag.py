#!/usr/bin/env python3
# 2026-12-27 ユーザー「anchorage vaacの情報にあるはずだよ?」→ Anchorage VAAC(米国気象局)の公式の出し方を全部見て、SHEVELUCH のカラーコードがどこに書かれているかを確かめる(読むだけ)
import re, time, os, requests, datetime as dt
UA = {"User-Agent": "skai-diag/1.0 (personal, non-commercial)"}
os.makedirs("out/ak", exist_ok=True)
print("now", dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ"))
def get(u):
    time.sleep(1)
    try: r = requests.get(u, headers=UA, timeout=40)
    except Exception as e: print("NG", u, repr(e)[:150]); return None
    print("==", r.status_code, len(r.content), r.headers.get("content-type"), r.headers.get("last-modified"), r.url); return r
def show(t, n=3500):
    t = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", t); t = re.sub(r"<[^>]+>", " ", t); print(re.sub(r"[ \t]*\n\s*", "\n", t)[:n])
r = get("https://tgftp.nws.noaa.gov/data/raw/fv/")
if r is not None and r.ok:
    for nm in sorted(set(re.findall(r'href="([^"/]*(?:pawu|pafa|paaq|knes|rjtd)[^"/]*\.txt)"', r.text))):
        q = get("https://tgftp.nws.noaa.gov/data/raw/fv/" + nm)
        if q is not None and q.ok and re.search("SHEVELUCH|COLOU?R", q.text, re.I): print(q.text[:2500])
for u in ("https://www.weather.gov/vaac/", "https://vaac.arh.noaa.gov/", "https://vaac.arh.noaa.gov/list_vaas.php", "https://www.weather.gov/vaac/VAA"):
    r = get(u)
    if r is not None and r.ok:
        open("out/ak/" + re.sub(r"\W+", "_", u) + ".html", "wb").write(r.content); show(r.text)
        print("LINKS", [x for x in dict.fromkeys(re.findall(r'(?:href|src)="([^"]+)"', r.text)) if re.search("vaa|volc|ash|vona|xml|json", x, re.I)][:60])
r = get("https://api.weather.gov/products/types/VAA")
if r is not None and r.ok:
    g = r.json().get("@graph", []); print("VAA products", len(g), [(x.get("wmoCollectiveId"), x.get("issuingOffice"), x.get("issuanceTime")) for x in g[:25]])
    n = 0
    for x in g:
        if n >= 6: break
        if not re.search("PAWU|PAFC|AAWU", str(x.get("issuingOffice")) + str(x.get("wmoCollectiveId"))): continue
        n += 1; q = get(x["@id"])
        if q is not None and q.ok: print(q.json().get("productText", "")[:2500])
