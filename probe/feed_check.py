"""Compare the NBA.com live play-by-play action keys for a 2025-26 game and a 2026-27 game."""
import json, collections, requests
out = {}
for gid in ["0022500001", "0022600001"]:
    url = f"https://nba-prod-us-east-1-mediaops-stats.s3.amazonaws.com/NBA/liveData/playbyplay/playbyplay_{gid}.json"
    r = requests.get(url, timeout=60); acts = r.json()["game"]["actions"]
    keys = collections.Counter(k for a in acts for k in a)
    ex = {}
    for a in acts:
        t = a.get("actionType")
        if t not in ex: ex[t] = a
    out[gid] = {"status": r.status_code, "n": len(acts), "keys": dict(keys), "examples": ex}
json.dump(out, open("probe/feed_check.json", "w"), indent=1)
print(json.dumps({g: sorted(v["keys"]) for g, v in out.items()}, indent=1))
