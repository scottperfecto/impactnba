"""Build lineup-vs-lineup possession totals for one regular season from NBA.com play-by-play,
using Darryl Blackport's open-source pbpstats library (live data provider).
Output: probe/poss_<season>.json.gz  rows: [game_id, off_team, off_lineup, def_lineup, poss, pts, opp_pts, 3pm, 3pa, ftm, fta]
(pts = points scored by the offense, opp_pts = points by the defense during the possession, rare)."""
import sys, json, gzip, time, collections, traceback
from pbpstats.client import Client
from pbpstats.resources.enhanced_pbp import FieldGoal, FreeThrow

season = sys.argv[1]                       # e.g. 2023-24
last_game = int(sys.argv[2]) if len(sys.argv) > 2 else 1230
yy = season[2:4]
client = Client({"dir": "/tmp/pbp", "Possessions": {"source": "web", "data_provider": "live"}})
agg = collections.defaultdict(lambda: [0] * 7)
fails, ok = {}, 0
for n in range(1, last_game + 1):
    gid = f"002{yy}{n:05d}"
    try:
        game = client.Game(gid)
        running = collections.defaultdict(int)
        for p in game.possessions.items:
            off = p.offense_team_id
            ev = p.events
            lu0 = ev[0].lineup_ids
            defn = [t for t in lu0 if t != off][0]
            agg[(gid, off, lu0[off], lu0[defn])][0] += 1
            for e in ev:
                lu = e.lineup_ids; key = (gid, off, lu[off], lu[defn]); a = agg[key]
                # scores never go down: ignore events whose recorded score is missing or lower (fixes overcounting)
                new = {t: max(running[t], e.score.get(t, 0)) for t in (off, defn)}
                a[1] += new[off] - running[off]; a[2] += new[defn] - running[defn]
                running.update(new)
                if isinstance(e, FieldGoal) and e.team_id == off and e.shot_value == 3:
                    a[4] += 1; a[3] += int(e.is_made)
                if isinstance(e, FreeThrow) and e.team_id == off:
                    a[6] += 1; a[5] += int(e.is_made)
        ok += 1
    except Exception as ex:
        fails[gid] = repr(ex)[:200]
    time.sleep(0.1)
rows = [[*k, *v] for k, v in agg.items()]
with gzip.open(f"probe/poss_{season}.json.gz", "wt") as f:
    json.dump({"season": season, "ok": ok, "fails": fails, "rows": rows}, f)
print(season, "games ok", ok, "failed", len(fails))
print(collections.Counter(v.split("(")[0] for v in fails.values()))
