"""Branch-only diagnostic: save NBA.com live play-by-play and boxscore JSON for games pbpstats can't parse."""
import json, gzip, os, sys, time, urllib.request
games = sys.argv[1:]
os.makedirs("diag/raw", exist_ok=True)
H = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.nba.com/"}
for g in games:
    for kind in ("playbyplay", "boxscore"):
        url = f"https://nba-prod-us-east-1-mediaops-stats.s3.amazonaws.com/NBA/liveData/{kind}/{kind}_{g}.json"
        data = urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30).read()
        with gzip.open(f"diag/raw/{kind}_{g}.json.gz", "wb") as f: f.write(data)
        print(g, kind, len(data)); time.sleep(0.5)
