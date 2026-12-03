# 2026-12-03 ユーザー「ukmet って 1 時間ごとにデータあるの!?」「とりあえずデータがあるのか確かめてみて」
#   → 公開の UKMET(AWS)で、使っているファイルが予報 0〜24 時間の 1 時間ごとに置いてあるかを、新しい回 2 つと 1 週間前の回で確かめる
import os, sys, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
import ukmo_build as ub
names = sorted(set(list(ub.FILES.values()) + [ub.CAPE_FILE] + list(ub.PR_FILES) + ["wind_vertical_velocity_on_pressure_levels", "cloud_amount_of_total_convective_cloud", "CIN_most_unstable_below_500hPa"]))
now = dt.datetime.utcnow(); r0 = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=now.hour % 6)
runs = []
for back in range(0, 36, 6):
    r = r0 - dt.timedelta(hours=back); run = r.strftime("%Y%m%dT%H%MZ")
    if ub.exists(ub.key_of(run, 24, ub.FILES["T"]))[0]: runs.append(run)
    if len(runs) == 2: break
runs.append((dt.datetime.strptime(runs[0], "%Y%m%dT%H%MZ") - dt.timedelta(days=7)).strftime("%Y%m%dT%H%MZ"))
print("回", runs)
for run in runs:
    print(f"\n== {run}(予報 0〜24 時間。○ = ある・× = 無い。数字はファイルの大きさ MB)")
    for nm in names:
        row = []; mb = []
        for L in range(0, 25):
            ok, sz = ub.exists(ub.key_of(run, L, nm)); row.append("○" if ok else "×"); mb.append(sz)
        print(f"  {nm[:46]:46} {''.join(row)}  1 時間目 {mb[1]/1e6:.1f}MB・3 時間目 {mb[3]/1e6:.1f}MB")
