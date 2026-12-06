# 2026-12-06 調べ: 気象庁「下層悪天予想図(詳細版)」の発雷域・他の公開の発雷の予想がどの形で置かれているか
import requests, re, json, os
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
B = "https://www.data.jma.go.jp/airinfo/data/"
os.makedirs("out", exist_ok=True)
def get(u, show=600):
    try:
        r = S.get(u, timeout=30); print("GET", u, r.status_code, r.headers.get("content-type"), len(r.content))
        if show and r.ok and "text" in (r.headers.get("content-type") or "") or u.endswith((".js", ".json")): print(r.text[:show])
        return r
    except Exception as e: print("ERR", u, e)
seen = set()
def crawl(u, depth=0):
    if u in seen or depth > 2: return
    seen.add(u); r = get(u, 0)
    if not r or not r.ok: return
    t = r.text
    open("out/" + re.sub(r"[^A-Za-z0-9._-]", "_", u.split("jma.go.jp/")[-1])[:120], "w").write(t)
    refs = set(re.findall(r'''(?:src|href)=["']([^"']+\.(?:js|json)[^"']*)["']''', t)) | set(re.findall(r'''["']([^"'\s]+\.(?:json|js|png|gif|webp)(?:\?[^"']*)?)["']''', t))
    for x in sorted(refs):
        v = requests.compat.urljoin(u, x); print("  参照", x, "→", v)
        if v.endswith((".js", ".json")) and "jma.go.jp" in v: crawl(v, depth + 1)
for p in ["awfo_low-level_detailed-sigwx.html", "awfo_low-level_sigwx.html"]: crawl(B + p)
