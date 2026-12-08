"""Feasibility probe: can a GitHub runner build possession data (all ten players) from NBA.com
play-by-play using Darryl Blackport's open-source pbpstats library? Writes probe/out.json."""
import json, time, traceback, collections
from pbpstats.client import Client

GAMES = ["0022300001", "0022400001", "0022500001"]
out = {"games": {}}
for gid in GAMES:
    t0 = time.time(); g = {}
    try:
        client = Client({"dir": "/tmp/pbp", "Possessions": {"source": "web", "data_provider": "live"}})
        game = client.Game(gid)
        poss = game.possessions.items
        g["n_possessions"] = len(poss)
        keys = collections.Counter(); sample = []
        lvl = collections.defaultdict(float)
        for p in poss:
            ev0 = p.events[0]
            lu = ev0.lineup_ids
            off = p.offense_team_id
            for st in p.possession_stats:
                keys[st["stat_key"]] += 1
                if st["player_id"] == 0 or st["stat_key"] in ("OffPoss", "DefPoss"):
                    lvl[(st["team_id"], st["lineup_id"], st["opponent_lineup_id"], st["stat_key"])] += st["stat_value"]
            if len(sample) < 3:
                sample.append({"period": p.period if hasattr(p, "period") else ev0.period, "start": p.start_time, "offense": off,
                               "lineups": lu, "stats": p.possession_stats[:6]})
        g["stat_keys"] = dict(keys.most_common(60))
        g["sample"] = sample
        teams = {}
        for (tm, l, ol, k), v in lvl.items():
            teams.setdefault(str(tm), collections.Counter())[k] += v
        g["team_totals"] = {t: {k: c[k] for k in ("OffPoss", "DefPoss", "Points", "OpponentPoints", "FG3M", "FG3A", "PlusMinus") if k in c} for t, c in teams.items()}
        g["n_lineup_matchups"] = len({(a, b, c) for (a, b, c, _) in lvl})
    except Exception:
        g["error"] = traceback.format_exc()[-3000:]
    g["seconds"] = round(time.time() - t0, 1)
    out["games"][gid] = g
json.dump(out, open("probe/out.json", "w"), indent=1, default=str)
print(json.dumps(out, default=str)[:3000])
