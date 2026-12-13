"""Season downloads for IMPACT v3.0: one CSV per regular season, data/v3/csv/<season>.csv.

  python3 scripts/v3/export_csv.py [--data data] [<season> ...]     (no seasons: every season with a v3 file)

One row per player per team. Ratings are per 100 possessions; NET = O - D (for D, lower is better).
"""
import os, sys, csv, json, glob, argparse

COLS = ["season", "team", "player_id", "player", "games", "minutes", "possessions",
        "actual_o", "actual_d", "actual_net", "actual_own_share",
        "projected_o", "projected_d", "projected_net", "projected_this_season_share",
        "adjusted_onoff_o", "adjusted_onoff_d", "adjusted_onoff_net",
        "raw_onoff_o", "raw_onoff_d", "raw_onoff_net"]

def hist_abbr(a, y):
    """the site's historical team abbreviations (same rules as impact.js histAbbr)"""
    if a == "BKN" and y <= 2011: return "NJN"
    if a == "OKC" and y <= 2007: return "SEA"
    if a == "MEM" and y <= 2000: return "VAN"
    if a == "WAS" and y <= 1996: return "WSB"
    if a == "CHA" and y <= 2001: return "CHH"
    if a == "NOP" and y <= 2012: return "NOK" if y in (2005, 2006) else "NOH"
    return a

def export(season, data):
    v = json.load(open(f"{data}/v3/{season}.json"))
    if not v["meta"].get("published"): return 0
    s = json.load(open(f"{data}/{season}_rs.json"))
    teams = {str(t["id"]): t for t in s["teams"]}
    os.makedirs(f"{data}/v3/csv", exist_ok=True); n = 0
    with open(f"{data}/v3/csv/{season}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(COLS)
        for tid, rows in v["teams"].items():
            t = teams.get(tid, {"abbr": tid, "players": {}})
            for r in sorted(rows, key=lambda r: -(r["act"][0] - r["act"][1])):
                p = t["players"].get(r["id"], ["", "", ""])
                f2 = lambda x: round(x, 2)
                w.writerow([season, hist_abbr(t["abbr"], int(season[:4])), r["id"], p[0], p[1], p[2], r["poss"],
                            f2(r["act"][0]), f2(r["act"][1]), f2(r["act"][0] - r["act"][1]), r["own"],
                            f2(r["proj"][0]), f2(r["proj"][1]), f2(r["proj"][0] - r["proj"][1]), "" if r["pshare"] is None else r["pshare"],
                            f2(r["adj"][0]), f2(r["adj"][1]), f2(r["adj"][0] - r["adj"][1]),
                            f2(r["raw"][0]), f2(r["raw"][1]), f2(r["raw"][0] - r["raw"][1])]); n += 1
    return n

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("seasons", nargs="*"); ap.add_argument("--data", default="data"); a = ap.parse_args()
    seasons = a.seasons or sorted(os.path.basename(f)[:7] for f in glob.glob(f"{a.data}/v3/[0-9]*.json"))
    for s in seasons: print(s, export(s, a.data), "rows")
