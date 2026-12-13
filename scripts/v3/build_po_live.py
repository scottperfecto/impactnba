"""Playoff possessions for one season from NBA.com play-by-play (same row format and repairs as pbp_update.py).

  python3 scripts/v3/build_po_live.py <season e.g. 2023-24> --out data/v3/pp_po

Playoff game ids are 004 + yy + 00 + round + series + game; ids that don't exist are skipped. Play-in games
(005...) are not playoffs and are left out."""
import sys, os, json, gzip, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pbp_update as U

ap = argparse.ArgumentParser(); ap.add_argument("season"); ap.add_argument("--out", default="data/v3/pp_po"); a = ap.parse_args()
yy = a.season[2:4]; U.patch_pbpstats()
rows, fails, repairs, ok = [], {}, {}, []
for rnd in range(1, 5):
    for series in range(0, 8 >> (rnd - 1)):
        for g in range(1, 8):
            gid = f"004{yy}00{rnd}{series}{g}"
            try: U.download(gid, "/tmp/pbp")
            except Exception: break                       # no such game: the series ended
            try:
                r, fx = U.build_game(gid, "/tmp/pbp", web=False); rows += r; ok.append(gid)
                if fx: repairs[gid] = fx
            except Exception as ex: fails[gid] = repr(ex)[:200]
os.makedirs(a.out, exist_ok=True)
with gzip.open(f"{a.out}/pp_{a.season}.json.gz", "wt") as f:
    json.dump({"season": a.season, "type": "playoffs", "games": ok, "fails": fails, "repairs": repairs, "rows": rows}, f, separators=(",", ":"))
print(a.season, "playoff games", len(ok), "failed", len(fails), "repaired", len(repairs), "possessions", len(rows))
