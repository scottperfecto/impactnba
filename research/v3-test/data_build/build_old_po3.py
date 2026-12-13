"""Possession rows for an old season from the shufinskiy/nba_data archive (stats.nba.com play-by-play, Apache 2.0).
Same row format as probe/build_possessions_v2.py, plus [11] end clock and [12] stint start (game seconds) per player.
Usage: build_old.py <archive.tar.xz> <season e.g. 2007-08> <outdir> [max_games]"""
import sys, os, json, gzip, tarfile, collections, time, shutil, pandas as pd
sys.path.insert(0, "/home/claude/impactnba/scripts/v3"); import pp_rows
arc, season, outdir = sys.argv[1], sys.argv[2], sys.argv[3]; maxg = int(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] != "-" else 10**9
dn_arc = sys.argv[5] if len(sys.argv) > 5 and sys.argv[5] != "-" else None   # data.nba.com archive (2016-17 on), used when pbpstats needs its event order
W = f"/tmp/claude-0/s/677346600498/scratchpad/rebuild3/work_po_{season}"; os.makedirs(f"{W}/pbp", exist_ok=True)
with tarfile.open(arc) as t:
    m = [x for x in t.getmembers() if x.isfile() and x.name.endswith(".csv")][0]
    d = pd.read_csv(t.extractfile(m), dtype={"GAME_ID": str}, low_memory=False)
d["GAME_ID"] = d["GAME_ID"].str.zfill(10)
from pbpstats.client import Client
from pbpstats.data_loader.stats_nba.enhanced_pbp.loader import StatsNbaEnhancedPbpLoader
from pbpstats.resources.enhanced_pbp import FieldGoal, FreeThrow
StatsNbaEnhancedPbpLoader._add_shot_x_y_coords = lambda self: None   # shot coordinates not needed
DN = {}
if dn_arc:
    with tarfile.open(dn_arc) as t:
        m2 = [x for x in t.getmembers() if x.isfile() and x.name.endswith(".csv")][0]
        dn = pd.read_csv(t.extractfile(m2), usecols=["evt", "PERIOD", "GAME_ID"], dtype={"GAME_ID": str})
    dn["GAME_ID"] = dn["GAME_ID"].str.zfill(10)
    for g_, sub in dn.groupby("GAME_ID", sort=False): DN[g_] = [int(e) for e in sub["evt"]]
def _dn_order(self):
    """pbpstats normally fetches data.nba.com's event order from the web (blocked here); read it from the archive instead"""
    order = DN.get(self.game_id)
    if not order: raise ValueError("no data.nba.com order in archive")
    headers = self.source_data["resultSets"][0]["headers"]; rows = self.source_data["resultSets"][0]["rowSet"]; k = headers.index("EVENTNUM")
    self.source_data["resultSets"][0]["rowSet"] = [r for e in order for r in rows if r[k] == e]
    self._save_data_to_file()
StatsNbaEnhancedPbpLoader._use_data_nba_event_order = _dn_order
client = Client({"dir": W, "Possessions": {"source": "file", "data_provider": "stats_nba"}})
def clock(t):
    a, b = str(t).split(":"); return int(a) * 60 + float(b)
def gsec(period, remaining):  # game seconds elapsed at a clock reading
    return (period - 1) * 720 + 720 - remaining if period <= 4 else 2880 + (period - 5) * 300 + 300 - remaining
rows, fails, ok, mism = [], {}, 0, 0
games = sorted(d.GAME_ID.unique())[:maxg]; T = time.time()
for gid in games:
    g = d[d.GAME_ID == gid]
    json.dump({"resultSets": [{"name": "PlayByPlay", "headers": list(g.columns), "rowSet": g.astype(object).where(pd.notna(g), None).values.tolist()}]},
              open(f"{W}/pbp/stats_{gid}.json", "w"))
    try:
        game = client.Game(gid)
        t0f = lambda p: gsec(p.events[0].period, p.start_time if isinstance(p.start_time, (int, float)) else clock(p.start_time))
        out, _sk = pp_rows.game_rows(game, gid, t0f)
        running = collections.Counter()
        for r in out: running[r[3]] += r[8]; running[r[4]] += r[9]
        running = {k: round(v) for k, v in running.items()}
        # check: our running final score must match the archive's last listed score
        sc = g.SCORE.dropna()
        a, b = (int(x) for x in sc.iloc[-1].split(" - "))
        if sorted([a, b]) != sorted(running.values()): mism += 1; raise ValueError(f"score mismatch {sorted([a,b])} vs {sorted(running.values())}")
        rows += out; ok += 1
    except Exception as ex:
        import traceback; fails[gid] = repr(ex)[:200] + " @ " + traceback.format_exc().strip().splitlines()[-3][:150]
    os.remove(f"{W}/pbp/stats_{gid}.json")
os.makedirs(outdir, exist_ok=True)
with gzip.open(f"{outdir}/pp_{season}.json.gz", "wt") as f:
    json.dump({"season": season, "source": "shufinskiy/nba_data (stats.nba.com pbp); pbpstats lineup attribution (Dec 13 fix)", "ok": ok, "fails": fails, "rows": rows}, f)
shutil.rmtree(W, ignore_errors=True)
print(season, "games", len(games), "ok", ok, "failed", len(fails), "score mismatches", mism, "possessions", len(rows), f"{time.time()-T:.0f}s", flush=True)
