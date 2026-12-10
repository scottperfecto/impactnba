"""One-game check: can we build possessions for old seasons (2007-08, 2011-12) from NBA.com's older play-by-play feed?"""
import json, traceback, time
out = {}
try:
    from pbpstats.client import Client
except Exception as e:
    out["import"] = repr(e)
for gid in ["0020700001", "0021100001"]:
    r = {}
    for prov in ["stats_nba", "data_nba"]:
        t = time.time()
        try:
            c = Client({"dir": "/tmp/pbp", "Possessions": {"source": "web", "data_provider": prov}})
            g = c.Game(gid); P = g.possessions.items
            lu = [p.events[0].current_players for p in P[:3]]
            r[prov] = {"ok": True, "possessions": len(P), "first_lineups": str(lu)[:300], "secs": round(time.time() - t, 1)}
        except Exception as e:
            r[prov] = {"ok": False, "error": repr(e)[:400], "trace": traceback.format_exc()[-600:], "secs": round(time.time() - t, 1)}
        time.sleep(3)
    out[gid] = r
json.dump(out, open("probe/old_feed_check.json", "w"), indent=1)
print(json.dumps(out, indent=1))
