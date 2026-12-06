# 2026-12-06 調べ: 数値予報課報告・別冊(nwptext)を全部読んで、発雷確率ガイダンスの所を抜き出す
import requests, subprocess, re, os, json, urllib.parse as up
os.makedirs("out/nwp", exist_ok=True); S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (diag)"
subprocess.run(["sudo", "apt-get", "-qq", "install", "-y", "poppler-utils"], check=False, capture_output=True)
IDX = "https://www.jma.go.jp/jma/kishou/books/nwptext/nwptext.html"
r = S.get(IDX, timeout=60); r.encoding = r.apparent_encoding; print("index", r.status_code, len(r.text))
open("out/nwp/index.html", "w").write(r.text)
links = [up.urljoin(IDX, h) for h in re.findall(r'href="([^"]+)"', r.text)]
pdfs, pages = [], []
for l in links:
    if "/nwptext/" not in l: continue
    if l.lower().endswith(".pdf"): pdfs.append(l)
    elif l.endswith((".html", "/")) and l != IDX: pages.append(l)
for p in sorted(set(pages)):
    try:
        q = S.get(p, timeout=60); q.encoding = q.apparent_encoding
        for h in re.findall(r'href="([^"]+\.pdf)"', q.text, re.I): pdfs.append(up.urljoin(p, h))
        print("page", p, q.status_code)
    except Exception as e: print("ERR", p, e)
pdfs = sorted(set(pdfs)); print("PDF", len(pdfs))
summ = []
for u in pdfs:
    try: b = S.get(u, timeout=300).content
    except Exception as e: print("ERR", u, e); continue
    open("/tmp/a.pdf", "wb").write(b)
    info = subprocess.run(["pdfinfo", "/tmp/a.pdf"], capture_output=True, text=True).stdout; m = re.search(r"Pages:\s+(\d+)", info)
    if not m: print("not pdf", u); continue
    n = int(m.group(1)); full = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout.split("\f")
    hits = [(i + 1, t.count("発雷") + t.count("PoT") + t.count("雷監視")) for i, t in enumerate(full)]; hits = [h for h in hits if h[1]]
    tot = sum(h[1] for h in hits); summ.append((u, n, tot, hits)); print(f"{u} ページ {n} 発雷 {tot} {hits[:12]}", flush=True)
    keep = [i for i, c in hits if c >= 2]
    if keep:
        name = re.sub(r"[^A-Za-z0-9]+", "_", u.split("/nwptext/")[1])[:80]
        open(f"out/nwp/{name}.txt", "w").write("\n".join(f"\n===== p{i}\n" + "\n".join(l.rstrip() for l in full[i - 1].splitlines() if l.strip()) for i in keep))
json.dump(summ, open("out/nwp/summary.json", "w"), ensure_ascii=False, indent=0)
