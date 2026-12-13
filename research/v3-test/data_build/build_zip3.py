"""Possession rows for 2000-01 to 2018-19 from pbpstats' public data directory, with pbpstats' lineup attribution
(Dec 13, 2026 bug fix; see scripts/v3/pp_rows.py). Usage: build_zip3.py <season> <outdir>"""
import sys, os, re, json, gzip, glob, collections, time, traceback
sys.path.insert(0, "/home/claude/impactnba/scripts/v3")
import pp_rows
season, outdir = sys.argv[1], sys.argv[2]
DIR = "/tmp/claude-0/s/677346600498/scratchpad/pbpzip/response_data"; yy = season[2:4]
from pbpstats.client import Client
from pbpstats.data_loader.stats_nba.enhanced_pbp.loader import StatsNbaEnhancedPbpLoader
StatsNbaEnhancedPbpLoader._add_shot_x_y_coords = lambda self: None
def _no_web(self): raise ValueError("event order needs data.nba.com (not available)")
StatsNbaEnhancedPbpLoader._use_data_nba_event_order = _no_web
client = Client({"dir": DIR, "Possessions": {"source": "file", "data_provider": "stats_nba"}})
def clock(t):
    a, b = str(t).split(":"); return int(a) * 60 + float(b)
def gsec(period, remaining):
    return (period - 1) * 720 + 720 - remaining if period <= 4 else 2880 + (period - 5) * 300 + 300 - remaining
def t0(p):
    st = p.start_time; return gsec(p.events[0].period, st if isinstance(st, (int, float)) else clock(st))
games = sorted(re.search(r"stats_(\d{10})", f).group(1) for f in glob.glob(f"{DIR}/pbp/stats_002{yy}*.json"))
rows, fails, ok, mism, fb, T = [], {}, 0, 0, [], time.time()
for gid in games:
    try:
        raw = json.load(open(f"{DIR}/pbp/stats_{gid}.json"))["resultSets"][0]
        sc = [r[raw["headers"].index("SCORE")] for r in raw["rowSet"] if r[raw["headers"].index("SCORE")]]
        game = client.Game(gid)
        out, skipped = pp_rows.game_rows(game, gid, t0, fb)
        # stint data (fix E): seconds each player has been on the floor, from possession-start lineups
        on_since = {}; ends = {}
        for p in game.possessions.items:
            s0 = t0(p); now = set()
            for v in p.events[0].lineup_ids.values(): now |= {int(x) for x in str(v).split("-")}
            on_since = {pl: on_since.get(pl, s0) for pl in now}
            en = p.end_time; ends[(p.events[0].period, s0)] = (gsec(p.events[0].period, en if isinstance(en, (int, float)) else clock(en)), dict(on_since))
        for r in out:
            e, os_ = ends.get((r[1], r[2]), (r[2], {}))
            r[11] = e; r[12] = {str(pl): os_.get(pl, r[2]) for pl in r[5] + r[6]}
        tot = collections.Counter()
        for r in out: tot[r[3]] += r[8]; tot[r[4]] += r[9]
        a, b = (int(x) for x in sc[-1].split(" - "))
        if sorted([a, b]) != sorted(round(v) for v in tot.values()): mism += 1; raise ValueError(f"score mismatch {sorted([a,b])} vs {sorted(tot.values())}")
        rows += out; ok += 1
    except Exception as ex:
        fails[gid] = repr(ex)[:200] + " @ " + traceback.format_exc().strip().splitlines()[-3][:150]
os.makedirs(outdir, exist_ok=True)
with gzip.open(f"{outdir}/pp_{season}.json.gz", "wt") as f:
    json.dump({"season": season, "source": "pbpstats public data directory; pbpstats lineup attribution (Dec 13 fix)", "ok": ok, "fails": fails, "fallback_possessions": len(fb), "rows": rows}, f)
print(season, "games", len(games), "ok", ok, "failed", len(fails), "score mismatches", mism, "rows", len(rows), "weight", round(sum(r[13] for r in rows)), "fallback poss", len(fb), f"{time.time()-T:.0f}s", flush=True)
