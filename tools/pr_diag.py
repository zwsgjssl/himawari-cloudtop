# 2026-12-06 調べ: 気象庁「積乱雲情報」(航空気象情報 > 気象衛星プロダクト)の形
import requests, re, os
os.makedirs("out", exist_ok=True); S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
r = S.get("https://www.data.jma.go.jp/airinfo/index.html", timeout=30); r.encoding = r.apparent_encoding
for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([^<]*)</a>', r.text):
    if any(k in m.group(2) for k in ("積乱雲", "霧")): print("リンク", m.group(2), m.group(1))
links = [requests.compat.urljoin(r.url, m.group(1)) for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([^<]*積乱雲[^<]*)</a>', r.text)]
seen = set()
def crawl(u, d=0):
    if u in seen or d > 2: return
    seen.add(u)
    try: r = S.get(u, timeout=30)
    except Exception as e: print("ERR", u, e); return
    r.encoding = r.apparent_encoding; print("GET", u, r.status_code, r.headers.get("content-type"), len(r.content))
    if not r.ok: return
    ct = r.headers.get("content-type") or ""
    if "image" in ct: open("out/" + re.sub(r"[^A-Za-z0-9._-]", "_", u.split("jma.go.jp/")[-1])[-100:], "wb").write(r.content); return
    t = r.text; open("out/" + re.sub(r"[^A-Za-z0-9._-]", "_", u.split("jma.go.jp/")[-1])[-100:] + ".txt", "w").write(t)
    for x in sorted(set(re.findall(r'''["']([^"'\s<>]+\.(?:js|json|html|png|jpg|gif)(?:\?[^"']*)?)["']''', t))):
        v = requests.compat.urljoin(u, x)
        if "jma.go.jp" not in v or "/com/" in v or "logo" in v: continue
        print("  参照", v)
        if v.endswith((".js", ".json")) or ("cb" in v.lower() and v.endswith((".png", ".jpg", ".html"))): crawl(v, d + 1)
for u in links: crawl(u)
