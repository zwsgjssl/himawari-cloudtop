#!/usr/bin/env python3
# 2026-12-27 ユーザー「sheveluchは今オレンジなのにオレンジで表示されないよ」→ カラーコードの取り先の候補(スミソニアンの週報の RSS/CAP)を見る(読むだけ)
import re, time, requests, datetime as dt
UA = {"User-Agent": "skai-diag/1.0 (personal, non-commercial)"}
print("now", dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ"))
for u in ("https://volcano.si.edu/robots.txt", "https://volcano.si.edu/news/WeeklyVolcanoRSS.xml", "https://volcano.si.edu/news/WeeklyVolcanoCAP.xml"):
    time.sleep(1)
    try: r = requests.get(u, headers=UA, timeout=40)
    except Exception as e: print("NG", u, repr(e)[:150]); continue
    print("==", r.status_code, len(r.content), r.headers.get("content-type"), r.headers.get("last-modified"), u)
    t = r.text
    if u.endswith("robots.txt"): print(t[:900]); continue
    print("HEAD", t[:700].replace("\n", " "))
    items = re.findall(r"<item>[\s\S]*?</item>|<info>[\s\S]*?</info>", t); print("items", len(items))
    for it in items:
        ti = re.search(r"<(?:title|headline)>([\s\S]*?)</", it); s = re.sub(r"<[^>]+>|&lt;.*?&gt;", " ", it)
        cc = re.findall(r"[^.]*(?:Colou?r Code)[^.]*\.", s)
        print("-", (ti.group(1).strip() if ti else "?")[:90], "| CC:", " / ".join(re.sub(r"\s+", " ", c).strip()[:170] for c in cc)[:420])
    i = t.find("Sheveluch"); print("RAW", t[max(0, i-300):i+2200] if i >= 0 else "Sheveluch なし")
