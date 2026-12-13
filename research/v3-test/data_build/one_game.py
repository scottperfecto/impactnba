import sys, json, os, pandas as pd, traceback
csv, gid = sys.argv[1], sys.argv[2]
W = "/tmp/claude-0/s/677346600498/scratchpad/olddata/pbpfiles"; os.makedirs(f"{W}/pbp", exist_ok=True)
d = pd.read_csv(csv, dtype={"GAME_ID": str})
d["GAME_ID"] = d["GAME_ID"].str.zfill(10)
g = d[d.GAME_ID == gid].copy()
cols = list(g.columns)
rows = g.astype(object).where(pd.notna(g), None).values.tolist()
json.dump({"resultSets": [{"name": "PlayByPlay", "headers": cols, "rowSet": rows}]}, open(f"{W}/pbp/stats_{gid}.json", "w"))
from pbpstats.client import Client
from pbpstats.data_loader.stats_nba.enhanced_pbp.loader import StatsNbaEnhancedPbpLoader
StatsNbaEnhancedPbpLoader._add_shot_x_y_coords = lambda self: None
c = Client({"dir": W, "Possessions": {"source": "file", "data_provider": "stats_nba"}})
try:
    G = c.Game(gid); P = G.possessions.items
    print("possessions", len(P))
    print("first lineups", P[0].events[0].current_players)
    pts = {}
    for p in P:
        for e in p.events:
            pass
    print("last event score", P[-1].events[-1].score if hasattr(P[-1].events[-1], "score") else "?")
except Exception:
    traceback.print_exc()
