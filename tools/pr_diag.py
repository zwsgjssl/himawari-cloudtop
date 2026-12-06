# 2026-12-06 調べ: 数値予報課報告・別冊 51・50 号の発雷確率の所
import requests, subprocess, re
subprocess.run(["sudo", "apt-get", "-qq", "install", "-y", "poppler-utils"], check=False, capture_output=True)
for no, u in (("51", "https://www.jma.go.jp/jma/kishou/books/nwptext/51/No51.pdf"), ("50", "https://www.jma.go.jp/jma/kishou/books/nwptext/50/No50_all.pdf")):
    r = requests.get(u, headers={"User-Agent": "Mozilla/5.0 (diag)"}, timeout=180); print("####", no, r.status_code, len(r.content))
    if not r.ok: continue
    open("/tmp/a.pdf", "wb").write(r.content)
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", "/tmp/a.pdf"], capture_output=True, text=True).stdout).group(1)); hits = []
    for p in range(1, n + 1):
        t = subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout
        c = t.count("発雷") + t.count("PoT")
        if c: hits.append((p, c))
        if c >= 2: print(f"\n===== {no} p{p}({c})\n" + "\n".join(l for l in t.splitlines() if l.strip()))
    print("####", no, "出るページ", hits)
