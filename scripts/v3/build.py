"""Build IMPACT v3.0 files for one or more regular seasons.

  python3 scripts/v3/build.py <season> [<season> ...] --pp <folder with pp_<season>.json.gz> [--out data/v3]

Writes data/v3/<season>.json (ratings) and data/v3/summary/<season>.json (what later seasons need as history:
per player main team, possessions, fix-A-only O and D, 3PM, 3PA). Seasons must be built oldest first, because
each season reads the three previous summaries. 2019-20 has no possession data and is skipped as history.
"""
import sys, os, json, gzip, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3

def prev(s, k): y = int(s[:4]) - k; return f"{y}-{str(y + 1)[2:]}"

def load_summary(out, s):
    f = f"{out}/summary/{s}.json"
    return json.load(open(f)) if os.path.exists(f) else None

def build(season, pp_dir, out, games_filter=None):
    src = json.load(gzip.open(f"{pp_dir}/pp_{season}.json.gz", "rt"))
    rows = src["rows"]
    if games_filter is not None: rows = [r for r in rows if r[0] in games_filter]
    priors = [load_summary(out, prev(season, k)) for k in (1, 2, 3)]
    ratings, summary = v3.season(rows, priors)
    tg = collections.Counter()
    for g in {(r[0], r[3]) for r in rows} | {(r[0], r[4]) for r in rows}: tg[g[1]] += 1
    meta = dict(summary["meta"], season=season, version="3.0", history=[prev(season, k) for k in (1, 2, 3) if priors[k - 1]],
                max_team_games=max(tg.values()) if tg else 0)
    meta["published"] = meta["max_team_games"] >= v3.MIN_TEAM_GAMES
    os.makedirs(f"{out}/summary", exist_ok=True)
    json.dump({"meta": meta, "teams": ratings}, open(f"{out}/{season}.json", "w"), separators=(",", ":"))
    json.dump(summary, open(f"{out}/summary/{season}.json", "w"), separators=(",", ":"))
    return meta

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("seasons", nargs="+"); ap.add_argument("--pp", required=True)
    ap.add_argument("--out", default="data/v3"); a = ap.parse_args()
    for s in a.seasons: print(json.dumps(build(s, a.pp, a.out)), flush=True)
