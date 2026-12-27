#!/usr/bin/env python3
# 2026-12-27 obs_build.py の SIGMET の取り先を sigmet に替えた(main の a070819)。その関数を main から取って動かし、福岡 FIR の記録が今までと同じ形で取れるかを確かめる(読むだけ。何も書き込まない)
import subprocess, sys, os, importlib.util, json
subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "main"], check=True)
os.makedirs("/tmp/m", exist_ok=True)
for f in ("tools/obs_build.py",):
    open("/tmp/m/" + os.path.basename(f), "wb").write(subprocess.run(["git", "show", "FETCH_HEAD:" + f], check=True, capture_output=True).stdout)
src = open("/tmp/m/obs_build.py", encoding="utf-8").read()
print("main の obs_sigmet に sigmet がある:", 'awc("sigmet"' in src, "・isigmet の控えがある:", 'awc("isigmet"' in src)
sys.path.insert(0, "/tmp/m"); sys.argv = ["obs_build.py"]
spec = importlib.util.spec_from_file_location("ob", "/tmp/m/obs_build.py"); ob = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(ob)
except SystemExit as e:
    print("読み込みで終了:", e)
out = ob.obs_sigmet()
print("福岡 FIR の SIGMET", len(out), "件", json.dumps(out[:1], ensure_ascii=False)[:500])
new, old = ob.awc("sigmet", format="json"), ob.awc("isigmet", format="json")
k = lambda j: sorted(str(s.get("firId")) + "/" + str(s.get("seriesId")) + "/" + str(s.get("validTimeFrom")) for s in j if "RJJJ" in (str(s.get("firId") or s.get("icaoId") or "") + " " + str(s.get("firName") or "")) or "FUKUOKA" in str(s.get("firName") or "").upper())
print("全体: 新しい取り先", len(new), "件・前の取り先", len(old), "件 / 福岡 FIR: 新", k(new), "前", k(old), "同じ:", k(new) == k(old))
ks = ("firId", "seriesId", "hazard", "qualifier", "base", "top", "validTimeFrom", "validTimeTo", "dir", "spd", "chng", "coords", "rawSigmet")
print("記録に使う項目が新しい取り先に全部ある:", all(all(x in s for x in ks) for s in new[:50]))
