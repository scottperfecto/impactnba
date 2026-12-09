"""Holdout B data (frozen plan, Dec 8 2026): pbpstats lineup totals per team in 14-day blocks from opening
night, plus LineupOpponent and Player totals per team for each half (blocks 0-5 / 6+). One season per run.
Throttled to ~8 requests/minute (Darryl Blackport's guidance). Writes probe/hb_<season>.json.gz."""
import sys, json, gzip, time, datetime as dt, urllib.request, urllib.parse
API = "https://api.pbpstats.com"; season = sys.argv[1]
def get(path, params):
    url = f"{API}/{path}?" + urllib.parse.urlencode(params)
    for k in range(5):
        try:
            with urllib.request.urlopen(url, timeout=150) as r: out = json.load(r)
            time.sleep(7.5); return out
        except Exception as ex:
            print("retry", params, ex, flush=True); time.sleep(20 * (k + 1))
    return None
games = get("get-games/nba", {"Season": season, "SeasonType": "Regular Season"})["results"]
dates = sorted(g["Date"] for g in games); start, end = dt.date.fromisoformat(dates[0]), dt.date.fromisoformat(dates[-1])
teams = [t["id"] for t in get("get-teams/nba", {})["teams"]]
out = {"season": season, "start": str(start), "end": str(end), "games": games, "blocks": {}, "opp_half": {}, "player_half": {}}
b, d = 0, start
while d <= end:
    e = min(d + dt.timedelta(days=13), end)
    for t in teams:
        r = get("get-totals/nba", {"Season": season, "SeasonType": "Regular Season", "Type": "Lineup", "TeamId": t, "FromDate": str(d), "ToDate": str(e)})
        out["blocks"][f"{t}_{b:02d}"] = {"from": str(d), "to": str(e), "rows": (r or {}).get("multi_row_table_data", []), "ok": r is not None}
    print(season, "block", b, "done", flush=True); b += 1; d = e + dt.timedelta(days=1)
mid = start + dt.timedelta(days=84)
for h, (f0, t0) in enumerate([(start, mid - dt.timedelta(days=1)), (mid, end)]):
    for t in teams:
        for typ, key in (("LineupOpponent", "opp_half"), ("Player", "player_half")):
            r = get("get-totals/nba", {"Season": season, "SeasonType": "Regular Season", "Type": typ, "TeamId": t, "FromDate": str(f0), "ToDate": str(t0)})
            out[key][f"{t}_{h}"] = {"rows": (r or {}).get("multi_row_table_data", []), "ok": r is not None}
    print(season, "half", h, "done", flush=True)
with gzip.open(f"probe/hb_{season}.json.gz", "wt") as f: json.dump(out, f)
bad = sum(not v["ok"] for k in ("blocks", "opp_half", "player_half") for v in out[k].values())
print(season, "ALL DONE; failed requests:", bad)
