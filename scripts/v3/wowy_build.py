"""Build WOWY Viewer lineup stats for a season's games, from NBA.com play-by-play (pbpstats).

  python3 scripts/v3/wowy_build.py --games data/2026-27_rs_games.json --out data/v3/wowy/raw [--pbp /tmp/pbp] [--limit N]

Writes <out>/<season>.json.gz: {"season", "games": {gid: [entries]}, "fails": {gid: error}, "repairs": {...}}.
Entries: see wowy_rows.py. Games already built are skipped, so it can be re-run to resume or to add new games.
Uses the same feed repairs as the possession builder (pbp_update.py).
"""
import sys, os, json, gzip, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pbp_update as u, wowy_rows

def wowy(client, gid):
    out, failed = wowy_rows.game_entries(client.Game(gid))
    return {"e": out, "skipped": failed}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--games", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--pbp", default="/tmp/pbp"); ap.add_argument("--limit", type=int, default=5000)
    ap.add_argument("--web", type=int, default=1); a = ap.parse_args()
    G = json.load(open(a.games)); season = G["season"]
    games = [g[0] for g in G["games"]]
    of = f"{a.out}/{season}.json.gz"; os.makedirs(a.out, exist_ok=True)
    cur = json.load(gzip.open(of, "rt")) if os.path.exists(of) else {"season": season, "games": {}, "fails": {}, "repairs": {}}
    todo = [g for g in games if g not in cur["games"]][: a.limit]
    print(season, "listed", len(games), "built", len(cur["games"]), "to build", len(todo), flush=True)
    u.patch_pbpstats()
    for i, gid in enumerate(todo):
        try:
            res, fixes = u.build_game(gid, a.pbp, web=bool(a.web), fn=wowy)
            cur["games"][gid] = res["e"]; cur["fails"].pop(gid, None)
            if fixes: cur["repairs"][gid] = fixes
            if res["skipped"]: cur.setdefault("skipped", {})[gid] = res["skipped"]
        except Exception as ex: cur["fails"][gid] = repr(ex)[:200]
        if (i + 1) % 50 == 0 or i + 1 == len(todo):
            with gzip.open(of, "wt") as f: json.dump(cur, f, separators=(",", ":"))
            print(i + 1, "done,", len(cur["fails"]), "failed", flush=True)
