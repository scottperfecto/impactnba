"""Weekly dated snapshot of the current season's v3.0 ratings (point-in-time history for later features).

  python3 scripts/v3/weekly_snapshot.py [--data data]

Writes data/v3/snapshots/weekly/<season>/<YYYY-MM-DD>.json: one row per player-team with possessions, raw on/off,
Actual IMPACT and Projected IMPACT (O, D, Net). Never overwrites an existing date.
"""
import os, json, glob, argparse, datetime as dt

ap = argparse.ArgumentParser(); ap.add_argument("--data", default="data"); a = ap.parse_args()
season = sorted(os.path.basename(f)[:7] for f in glob.glob(f"{a.data}/*_rs_games.json"))[-1]
v = json.load(open(f"{a.data}/v3/{season}.json"))
if not v["meta"].get("published"): raise SystemExit(f"{season}: not published yet (fewer than 20 games); no snapshot")
today = dt.datetime.utcnow().date().isoformat()
out = f"{a.data}/v3/snapshots/weekly/{season}/{today}.json"
if os.path.exists(out): raise SystemExit(f"{out} exists")
r2 = lambda x: round(x, 2)
rows = []
for tid, P in v["teams"].items():
    for p in P:
        rows.append({"id": p["id"], "team": int(tid), "poss": p["poss"],
                     "raw": [r2(p["raw"][0]), r2(p["raw"][1]), r2(p["raw"][0] - p["raw"][1])],
                     "actual": [r2(p["act"][0]), r2(p["act"][1]), r2(p["act"][0] - p["act"][1])],
                     "projected": [r2(p["proj"][0]), r2(p["proj"][1]), r2(p["proj"][0] - p["proj"][1])]})
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump({"season": season, "date": today, "version": v["meta"]["version"], "games": v["meta"]["games"],
           "possessions": v["meta"]["possessions"], "players": rows}, open(out, "w"), separators=(",", ":"))
print(out, len(rows), "rows")
