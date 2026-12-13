"""(5) possession audit: rows dropped for bad lineups in the 2020s seasons. Report-only."""
import sys, gzip, json, collections, datetime as dt, numpy as np
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h")
from data import source
L = lambda x: x if isinstance(x, list) else x.split("-")
out = {}
for s in ("2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26"):
    try: fn, G, old = source(s)
    except Exception as e: print(s, "skip", e); continue
    rows = [r for r in json.load(gzip.open(fn, "rt"))["rows"] if r[0] in G]
    bad = [r for r in rows if not (len(L(r[5])) == 5 and len(L(r[6])) == 5)]
    good = [r for r in rows if len(L(r[5])) == 5 and len(L(r[6])) == 5]
    per = collections.Counter(min(r[1], 5) for r in bad); pall = collections.Counter(min(r[1], 5) for r in rows)
    st = dt.date.fromisoformat(min(G.values()))
    mon = lambda r: (dt.date.fromisoformat(G[r[0]]) - st).days // 30
    mb = collections.Counter(mon(r) for r in bad); ma = collections.Counter(mon(r) for r in rows)
    tb = collections.Counter(r[3] for r in bad); ta = collections.Counter(r[3] for r in rows)
    gb = collections.Counter(r[0] for r in bad)
    ppb = np.mean([r[8] for r in bad]) if bad else float("nan"); ppg = np.mean([r[8] for r in good])
    teamrate = sorted(tb[t] / ta[t] for t in ta)
    o = {"rows": len(rows), "dropped": len(bad), "pct": 100 * len(bad) / len(rows),
         "by_period_pct": {p: 100 * per[p] / pall[p] for p in sorted(pall)},
         "by_month_pct": {m: 100 * mb[m] / ma[m] for m in sorted(ma)},
         "team_pct_min_med_max": [100 * teamrate[0], 100 * float(np.median(teamrate)), 100 * teamrate[-1]],
         "games_with_drops": len(gb), "games": len(set(r[0] for r in rows)),
         "share_of_drops_in_top10pct_games": sum(sorted(gb.values(), reverse=True)[:max(1, len(gb)//10)]) / max(1, len(bad)),
         "pts_per_poss_dropped": ppb, "pts_per_poss_kept": ppg}
    out[s] = o
    print(s, json.dumps(o, default=float))
json.dump(out, open("/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h/skeptic_audit.json", "w"), indent=1, default=float)
