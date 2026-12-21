"""Add garbage time ("gt", "gtc"; see wowy_rows.py) to a season's existing per-game WOWY files, and write the season's
possession rows, which wowy_daily.py needs for past seasons. Entries ("e") are replaced where the current reader gives
a different result (2025-26: end-of-period heaves had dropped a scoreless possession or two in a third of the games).

  python3 scripts/v3/garbage_backfill.py --games data/v3/wowy/2025-26/games.json --out data/v3/wowy/2025-26 \\
      --pbp /tmp/pbp --pp /tmp/pp_2025-26.json.gz
(Dec 21, 2026: used once for 2025-26. The daily build adds garbage time to new games itself.)
"""
import sys, os, json, gzip, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pbp_update as u, pp_rows, wowy_rows

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--games", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--pbp", default="/tmp/pbp"); ap.add_argument("--pp"); a = ap.parse_args()
    D = json.load(open(a.games)); u.patch_pbpstats(); rows, fails, differ, n = [], {}, [], 0
    def fn(client, gid):
        g = client.Game(gid)
        return pp_rows.game_rows(g, gid, lambda p: u.secs(p.start_time))[0], wowy_rows.game_entries(g)[0], wowy_rows.garbage_entries(g)
    for g in D["games"]:
        gid = g[0]; f = f"{a.out}/g/{gid}.json"
        if not os.path.exists(f): continue
        try: (r, e, (gt, gtc)), _ = u.build_game(gid, a.pbp, fn=fn)
        except Exception as ex: fails[gid] = repr(ex)[:150]; continue
        rows += r; F = json.load(open(f)); key = lambda E: {(x[0], x[1], x[2]): x[3:] for x in E}
        if key(F["e"]) != key(e): F["e"] = e; F.pop("skipped", None); differ.append(gid)
        F.pop("gt", None); F.pop("gtc", None)
        if gt: F["gt"], F["gtc"] = gt, gtc; n += 1
        json.dump(F, open(f, "w"), separators=(",", ":"))
    if a.pp:
        with gzip.open(a.pp, "wt") as h: json.dump({"season": D["season"], "rows": rows}, h, separators=(",", ":"))
    print(D["season"], "games", len(D["games"]), "with garbage time", n, "failed", fails, "entries replaced", len(differ))
