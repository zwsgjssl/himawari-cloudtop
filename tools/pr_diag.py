#!/usr/bin/env python3
# 2026-12-11 ICON v1 の気圧面の要素(T・U・V・RELHUM)の形と大きさ
import re, requests, subprocess, sys
S = requests.Session()
def ls(u):
    r = S.get(u, timeout=60); return r.status_code, [x for x in re.findall(r'href="([^"?][^"]*)"', r.text) if not x.startswith("..")]
B = "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/"
st, allp = ls(B); print("要素", allp)
def walk(u, d=0, mx=7):
    st, f = ls(u); print("  "*d + u.replace(B, "p/"), st, len(f), f[:30])
    if d >= mx or not f: return
    dirs = [x for x in f if x.endswith("/")]
    if dirs: walk(u + dirs[0], d + 1, mx)
    else:
        r = S.head(u + f[0]); print("  "*d, "大きさ", f[0], r.headers.get("Content-Length"))
for v in ["T/", "U/", "RELHUM/", "CLAT/"]:
    walk(B + v)
