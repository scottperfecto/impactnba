"""One-off check (Dec 14, 2026): can NBA.com tracking box scores be cut to a stretch of a game?
If boxscoreplayertrackv3 honors a time range, tracking stats (touches, passes, contested shots) can be split by the
lineups on the floor, like the play-by-play stats. Prints a summary only; saves nothing."""
import json, time, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
     "Referer": "https://www.nba.com/", "Origin": "https://www.nba.com", "Accept": "application/json, text/plain, */*",
     "x-nba-stats-origin": "stats", "x-nba-stats-token": "true"}
GID = "0022600300"

def get(ep, **p):
    url = f"https://stats.nba.com/stats/{ep}"
    try:
        r = requests.get(url, params=p, headers=H, timeout=40)
        print(ep, p, "->", r.status_code, len(r.content)); r.raise_for_status(); return r.json()
    except Exception as e:
        print(ep, p, "-> ERROR", repr(e)[:200]); return None
    finally: time.sleep(3)

def players(j):
    if not j: return {}
    k = [k for k in j if k.lower().startswith("boxscore")]
    if not k: print("keys", list(j)[:5]); return {}
    b = j[k[0]]; out = {}
    for side in ("homeTeam", "awayTeam"):
        for pl in b.get(side, {}).get("players", []):
            out[pl["personId"]] = (pl.get("familyName"), pl.get("statistics", {}))
    return out

def show(label, P, fields):
    tot = {f: sum((s.get(f) or 0) for _, s in P.values()) for f in fields}
    print(label, "players", len(P), "totals", tot)
    for pid, (n, s) in list(P.items())[:3]: print("   ", n, {f: s.get(f) for f in fields})

TF = ["minutes", "touches", "passes", "contestedFieldGoalsAttempted", "uncontestedFieldGoalsAttempted", "reboundChancesTotal", "distance"]
BF = ["minutes", "points", "fieldGoalsAttempted", "reboundsTotal"]
base = dict(GameID=GID, StartPeriod=0, EndPeriod=0, StartRange=0, EndRange=0, RangeType=0)
show("trad full", players(get("boxscoretraditionalv3", **base)), BF)
show("trad first 6 min (range)", players(get("boxscoretraditionalv3", **{**base, "RangeType": 2, "StartRange": 0, "EndRange": 3600})), BF)
show("track full", players(get("boxscoreplayertrackv3", **base)), TF)
show("track Q1 (period)", players(get("boxscoreplayertrackv3", **{**base, "StartPeriod": 1, "EndPeriod": 1})), TF)
show("track first 6 min (range)", players(get("boxscoreplayertrackv3", **{**base, "RangeType": 2, "StartRange": 0, "EndRange": 3600})), TF)
show("track 6-12 min (range)", players(get("boxscoreplayertrackv3", **{**base, "RangeType": 2, "StartRange": 3600, "EndRange": 7200})), TF)

# Result (Dec 14, 2026): stats.nba.com timed out on every request from GitHub Actions (cloud addresses are blocked).
# Run instead from a home connection (a browser on nba.com), game 0022600300: boxscoretraditionalv3 honors the time
# range (first 6 minutes: 23 points of 230) and the period with RangeType=1 (Q1: 53 points). boxscoreplayertrackv3
# ignores both and always returns the whole game (731 touches, 540 passes, 78 contested shots in every version).
# So NBA.com tracking can't be split by the lineups on the floor; only by whole games played or missed.
