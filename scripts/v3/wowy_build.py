"""Build WOWY Viewer lineup stats for a season's games, from NBA.com play-by-play (pbpstats).

  python3 scripts/v3/wowy_build.py --games data/2026-27_rs_games.json --out data/v3/wowy/2026-27 [--pbp /tmp/pbp] [--limit N]

Writes one file per game, <out>/g/<gid>.json: {"e": [entries], "gt": [garbage-time entries], "gtc": seconds left when it began} (see wowy_rows.py), never rewritten once built,
so the daily refresh only adds new games. Failures and feed repairs go to <out>/build_log.json and are retried next run.
Uses the same feed repairs as the possession builder (pbp_update.py).
--raw <file.json.gz> instead converts a season file from the earlier one-file format ({"games": {gid: entries}}).
"""
import sys, os, json, gzip, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def wowy(client, gid):
    import wowy_rows
    game = client.Game(gid)
    out, failed = wowy_rows.game_entries(game)
    return {"e": out, "skipped": failed, **dict(zip(("gt", "gtc"), wowy_rows.garbage_entries(game)))}

def write_game(out, gid, entries, skipped=0, gt=None, gtc=None):
    d = {"e": entries}
    if gt: d["gt"], d["gtc"] = gt, gtc
    if skipped: d["skipped"] = skipped
    json.dump(d, open(f"{out}/g/{gid}.json", "w"), separators=(",", ":"))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--games", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--pbp", default="/tmp/pbp"); ap.add_argument("--limit", type=int, default=5000)
    ap.add_argument("--web", type=int, default=1); ap.add_argument("--raw")
    a = ap.parse_args()
    G = json.load(open(a.games)); season = G["season"]; games = [g[0] for g in G["games"]]
    os.makedirs(f"{a.out}/g", exist_ok=True)
    lf = f"{a.out}/build_log.json"
    log = json.load(open(lf)) if os.path.exists(lf) else {"season": season, "fails": {}, "repairs": {}}
    if a.raw:
        R = json.load(gzip.open(a.raw, "rt"))
        for gid, E in R["games"].items():
            if gid in games: write_game(a.out, gid, E, R.get("skipped", {}).get(gid, 0))
        log["fails"] = {k: v for k, v in R.get("fails", {}).items() if k in games}; log["repairs"] = R.get("repairs", {})
    else:
        have = {f[:-5] for f in os.listdir(f"{a.out}/g")}
        todo = [g for g in games if g not in have][: a.limit]
        print(season, "listed", len(games), "built", len(have), "to build", len(todo), flush=True)
        if todo:
            import pbp_update as u
            u.patch_pbpstats()
            for gid in todo:
                try:
                    res, fixes = u.build_game(gid, a.pbp, web=bool(a.web), fn=wowy)
                    write_game(a.out, gid, res["e"], res["skipped"], res["gt"], res["gtc"]); log["fails"].pop(gid, None)
                    if fixes: log["repairs"][gid] = fixes
                except Exception as ex: log["fails"][gid] = repr(ex)[:200]
    log["fails"] = {k: v for k, v in log["fails"].items() if k in set(games)}
    json.dump(log, open(lf, "w"), indent=0)
    print("built", len(os.listdir(f"{a.out}/g")), "games;", len(log["fails"]), "failed", flush=True)
