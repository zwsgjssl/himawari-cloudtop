# 2026-12-05 那覇の 12 日朝: どの回が何時間先まであるかを確かめる
import os, sys, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
import ukmo_build as ub
print("今", dt.datetime.utcnow().strftime("%m-%d %H:%MZ"))
for run in ("20261204T0000Z", "20261204T0600Z", "20261204T1200Z", "20261204T1800Z", "20261205T0000Z", "20261205T0600Z"):
    row = []
    for L in (54, 60, 66, 72, 96, 120, 144, 150, 156, 162, 168):
        row.append(f"{L}:{'○' if ub.exists(ub.key_of(run, L, 'precipitation_rate'))[0] else '×'}")
    print(run, " ".join(row), flush=True)
