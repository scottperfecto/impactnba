"""NBA shot quality per lineup, for the WOWY Viewer and Time Splits: the per-shot rows from sq_fetch.py joined to the
same pbpstats parse of NBA.com play-by-play that wowy_rows.py uses, so every graded shot lands in the same
(period, team, five-man lineup) entry as the rest of that lineup's stats.

  python3 scripts/v3/sq_rows.py --games data/2026-27_rs_games.json --sq data/v3/sq/2026-27 --out data/v3/wowy/2026-27/sq [--pbp /tmp/pbp]

Join key: (game, play-by-play actionNumber). pbpstats' live events keep actionNumber as event_num, and the report's
ngssEventId is the same number (155 of 155 on Dec 31, 2026, plus 9 more games checked). A row counts only if the
event is a field goal by the same shooter.

Writes <out>/<gid>.json: {"e": [[period, team, lineup, pl, vs], ...], "gt": [the same, garbage-time possessions only],
"n": [rows, joined]}, never rewritten once built. Same keys and garbage-time rule as the g/ files (wowy_rows.py), so a
page can subtract "gt" the same way. Lineup is sorted ids joined by "-".
  pl  {player id: counts} for the shooters on offense, and for the closest defender on defense (the d* keys)
  vs  the opponents' shooting counts while this lineup was on defense (the s* keys, summed)
Counts (xeFG = xFG, times 1.5 on threes; contest distance is in inches in the report):
  sA sM sX sXe sP   graded attempts, makes, sum of xFG, sum of xeFG, points scored on them (2 or 3 per make)
  s3A s3M s3X       the same for threes (twos = totals minus threes)
  sD                sum of closest-defender distance (inches)
  sT sO             tight (defender under 4 ft) and open (6 ft or more) attempts
  sH sE             hard (xeFG under 45%) and easy (65% or more) attempts; average = the rest
  dA dM dX dXe dP   shots the player was the closest defender on (attempts, makes, xFG, xeFG, points)
Data: NBA.com (shot model) and pbpstats.com (lineups). (Jan 1, 2027: first version; same day, garbage-time entries.)
"""
import sys, os, json, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wowy_rows import _lu, garbage_possessions

TIGHT, OPEN, HARD, EASY = 48, 72, 0.45, 0.65


def shot_counts(r):
    """one report row as a Counter of the s* keys"""
    c = collections.Counter(); x = r["xfg"]; pts = r["pts"]; xe = x * (1.5 if pts == 3 else 1)
    c.update({"sA": 1, "sM": r["made"], "sX": x, "sXe": xe, "sP": pts * r["made"]})
    if pts == 3: c.update({"s3A": 1, "s3M": r["made"], "s3X": x})
    if r["cdist"] is not None:
        c["sD"] += r["cdist"]
        if r["cdist"] < TIGHT: c["sT"] += 1
        elif r["cdist"] >= OPEN: c["sO"] += 1
    if xe < HARD: c["sH"] += 1
    elif xe >= EASY: c["sE"] += 1
    return c


def game_sq(game, shots, only=None):
    """entries for one parsed pbpstats game (or for the possessions whose id() is in only), given its report rows as
    dicts; returns (entries, rows joined)"""
    from pbpstats.resources.enhanced_pbp import FieldGoal
    by_ev = {r["ev"]: r for r in shots if r["xfg"] is not None}
    E = {}; joined = 0
    def ent(per, team, lu):
        k = (per, int(team), lu)
        if k not in E: E[k] = [collections.defaultdict(collections.Counter), collections.Counter()]
        return E[k]
    for p in game.possessions.items:
        if only is not None and id(p) not in only: continue
        for e in p.events:
            if not isinstance(e, FieldGoal): continue
            r = by_ev.get(e.event_num)
            if r is None or int(getattr(e, "player1_id", 0) or 0) != int(r["shooter"]): continue
            lus = e.lineup_ids; off = e.team_id
            opp = next((t for t in lus if t != off), None)
            if off not in lus or opp is None: continue
            c = shot_counts(r); per = e.period; joined += 1
            mine = ent(per, off, _lu(lus[off])); theirs = ent(per, opp, _lu(lus[opp]))
            mine[0][str(r["shooter"])].update(c)
            theirs[1].update(c)
            if r["defender"]:
                d = {"dA": 1, "dM": r["made"], "dX": r["xfg"], "dXe": c["sXe"], "dP": c["sP"]}
                theirs[0][str(r["defender"])].update(d)
    rnd = lambda c: {k: round(v, 3) for k, v in c.items() if v}
    return [[per, t, lu, {pid: rnd(c) for pid, c in pl.items() if c}, rnd(vs)] for (per, t, lu), (pl, vs) in E.items()], joined


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--games", required=True); ap.add_argument("--sq", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--pbp", default="/tmp/pbp"); ap.add_argument("--limit", type=int, default=5000)
    a = ap.parse_args()
    G = json.load(open(a.games)); os.makedirs(a.out, exist_ok=True)
    have = {f[:-5] for f in os.listdir(a.out) if f.startswith("00")}
    todo = [g[0] for g in G["games"] if g[0] not in have and os.path.exists(f"{a.sq}/{g[0]}.json")][: a.limit]
    print(G["season"], "shot files", sum(os.path.exists(f"{a.sq}/{g[0]}.json") for g in G["games"]), "built", len(have), "to build", len(todo), flush=True)
    if todo:
        import pbp_update as u
        u.patch_pbpstats()
        tot = [0, 0]; fails = {}
        for gid in todo:
            S = json.load(open(f"{a.sq}/{gid}.json")); shots = [dict(zip(S["cols"], r)) for r in S["shots"]]
            try:
                def both(client, g):
                    game = client.Game(g); E, j = game_sq(game, shots); gp = garbage_possessions(game)
                    return E, j, (game_sq(game, shots, gp)[0] if gp else [])
                (E, j, GT), _ = u.build_game(gid, a.pbp, web=True, fn=both)
                d = {"e": E, "n": [len(shots), j]}
                if GT: d["gt"] = GT
                json.dump(d, open(f"{a.out}/{gid}.json", "w"), separators=(",", ":"))
                tot[0] += len(shots); tot[1] += j
            except Exception as ex: fails[gid] = repr(ex)[:200]
        print("joined", tot[1], "of", tot[0], "report rows", f"({tot[1] / max(1, tot[0]):.1%})", "| failed games", len(fails), flush=True)
        for k, v in list(fails.items())[:10]: print(" ", k, v)
