# 2026-12-06 調べ: 数値予報課報告・別冊 52 号の発雷確率ガイダンスの所(ページ番号と行)
import requests, subprocess, re, os
os.makedirs("out", exist_ok=True)
r = requests.get("https://www.jma.go.jp/jma/kishou/books/nwptext/52/No52_all.pdf", headers={"User-Agent": "Mozilla/5.0 (diag)"}, timeout=120)
print("GET", r.status_code, len(r.content)); open("/tmp/a.pdf", "wb").write(r.content)
subprocess.run(["sudo", "apt-get", "-qq", "install", "-y", "poppler-utils"], check=False, capture_output=True)
n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", "/tmp/a.pdf"], capture_output=True, text=True).stdout).group(1)); print("pages", n)
hits = []
for p in range(1, n + 1):
    t = subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout
    c = t.count("発雷")
    if c: hits.append((p, c))
    if c >= 3 or re.search(r"発雷確率.{0,20}(係数|回帰式)", t): print(f"\n===== p{p}(発雷 {c})\n" + t)
print("発雷の出るページ", hits)
