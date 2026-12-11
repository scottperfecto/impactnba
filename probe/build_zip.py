"""Possession rows for 2000-01 to 2018-19 from pbpstats' public data directory (corrected event order + overrides, Darryl Blackport).
Same row format as build_old.py. Usage: build_zip.py <season e.g. 2007-08> <outdir> [max_games]"""
import sys, os, re, json, gzip, glob, collections, time, traceback
season, outdir = sys.argv[1], sys.argv[2]; maxg = int(sys.argv[3]) if len(sys.argv) > 3 else 10**9
DIR = "/tmp/claude-0/s/677346600498/scratchpad/pbpzip/response_data"; yy = season[2:4]
from pbpstats.client import Client
from pbpstats.data_loader.stats_nba.enhanced_pbp.loader import StatsNbaEnhancedPbpLoader
from pbpstats.resources.enhanced_pbp import FieldGoal, FreeThrow
StatsNbaEnhancedPbpLoader._add_shot_x_y_coords = lambda self: None   # shot coordinates not needed
def _no_web(self): raise ValueError("event order needs data.nba.com (not available)")
StatsNbaEnhancedPbpLoader._use_data_nba_event_order = _no_web
client = Client({"dir": DIR, "Possessions": {"source": "file", "data_provider": "stats_nba"}})
def clock(t):
    a, b = str(t).split(":"); return int(a) * 60 + float(b)
def gsec(period, remaining):
    return (period - 1) * 720 + 720 - remaining if period <= 4 else 2880 + (period - 5) * 300 + 300 - remaining
games = sorted(re.search(r"stats_(\d{10})", f).group(1) for f in glob.glob(f"{DIR}/pbp/stats_002{yy}*.json"))[:maxg]
rows, fails, ok, mism, T = [], {}, 0, 0, time.time()
for gid in games:
    try:
        raw = json.load(open(f"{DIR}/pbp/stats_{gid}.json"))["resultSets"][0]
        sc = [r[raw["headers"].index("SCORE")] for r in raw["rowSet"] if r[raw["headers"].index("SCORE")]]
        game = client.Game(gid); running = collections.defaultdict(int); out = []; on_since = {}
        for p in game.possessions.items:
            ev = p.events; off = p.offense_team_id
            lu = {k: [int(x) for x in str(v).split('-')] for k, v in ev[0].lineup_ids.items()}
            defn = [x for x in lu if x != off][0]
            t0 = gsec(ev[0].period, p.start_time if isinstance(p.start_time, (int, float)) else clock(p.start_time))
            on_since = {pl: on_since.get(pl, t0) for pl in set(lu[off]) | set(lu[defn])}
            margin = running[off] - running[defn]; po = pdf = 0; shots = []
            for e in ev:
                new = {x: max(running[x], e.score.get(x, 0)) for x in (off, defn)}
                po += new[off] - running[off]; pdf += new[defn] - running[defn]; running.update(new)
                if isinstance(e, FieldGoal) and e.shot_value == 3: shots.append([e.player1_id, e.team_id, 3, int(e.is_made)])
                elif isinstance(e, FreeThrow): shots.append([e.player1_id, e.team_id, 1, int(e.is_made)])
            end = p.end_time if isinstance(p.end_time, (int, float)) else clock(p.end_time)
            out.append([gid, ev[0].period, t0, int(off), int(defn), lu[off], lu[defn], margin, po, pdf, shots,
                        gsec(ev[0].period, end), {str(int(k)): v for k, v in on_since.items()}])
        a, b = (int(x) for x in sc[-1].split(" - "))
        if sorted([a, b]) != sorted(running.values()): mism += 1; raise ValueError(f"score mismatch {sorted([a,b])} vs {sorted(running.values())}")
        rows += out; ok += 1
    except Exception as ex:
        fails[gid] = repr(ex)[:200] + " @ " + traceback.format_exc().strip().splitlines()[-3][:150]
os.makedirs(outdir, exist_ok=True)
with gzip.open(f"{outdir}/pp_{season}.json.gz", "wt") as f:
    json.dump({"season": season, "source": "pbpstats public data directory (stats.nba.com pbp, corrected order + overrides)", "ok": ok, "fails": fails, "rows": rows}, f)
print(season, "games", len(games), "ok", ok, "failed", len(fails), "score mismatches", mism, "possessions", len(rows), f"{time.time()-T:.0f}s", flush=True)
