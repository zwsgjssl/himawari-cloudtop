# 2026-12-06 ユーザー「更新を早くする方法ってない?」→ UKMET の回が AWS に出る時刻(予報時間ごとの LastModified)
import requests, re, collections, datetime as dt
S3 = "https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com"
for run in ("20261205T1800Z", "20261206T0000Z", "20261206T0600Z"):
    tok = None; lm = collections.defaultdict(list)
    while True:
        q = {"list-type": "2", "prefix": f"global-deterministic-10km/{run}/"}
        if tok: q["continuation-token"] = tok
        t = requests.get(S3 + "/", params=q, timeout=60).text
        for k, m in re.findall(r"<Key>([^<]+)</Key><LastModified>([^<]+)</LastModified>", t):
            g = re.search(r"-PT(\d+)H\d*M?-", k) or re.search(r"-PT(\d{4})H", k)
            lead = int(re.search(r"PT(\d+)H", k).group(1)) if re.search(r"PT(\d+)H", k) else -1
            lm[lead].append(dt.datetime.strptime(m[:19], "%Y-%m-%dT%H:%M:%S"))
        n = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", t)
        if not n: break
        tok = n.group(1)
    r0 = dt.datetime.strptime(run, "%Y%m%dT%H%MZ"); print("\n==", run, "ファイル", sum(len(v) for v in lm.values()))
    for L in sorted(lm):
        if L > 30: continue
        a, b = min(lm[L]), max(lm[L]); print(f"  予報 {L:3d}h  出始め +{(a - r0).total_seconds()/3600:.2f}h  出そろい +{(b - r0).total_seconds()/3600:.2f}h  ({len(lm[L])} 個)")
