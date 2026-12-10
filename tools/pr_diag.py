#!/usr/bin/env python3
# 2026-12-11 ICON(weather/nwp/v1/m/icon/p/)の形を調べる
import re, requests
S = requests.Session()
def ls(u):
    r = S.get(u, timeout=60); return r.status_code, [x for x in re.findall(r'href="([^"?][^"]*)"', r.text) if not x.startswith("..")]
B = "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/"
def walk(u, d=0, mx=4):
    st, f = ls(u); print("  "*d + u.replace(B, "p/"), st, len(f), f[:25])
    if d >= mx: return
    dirs = [x for x in f if x.endswith("/")]
    for x in (dirs[:2] + dirs[-1:] if len(dirs) > 3 else dirs):
        walk(u + x, d + 1, mx)
walk(B, 0, 5)
