"""2020s possessions (regular season or playoffs) from NBA.com live play-by-play with pbpstats attribution (Dec 13 fix).
Usage: build_live3.py <season> rs|po"""
import sys, os, json, gzip, collections, time, traceback, shutil
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild"); sys.path.insert(0, "/home/claude/impactnba/scripts/v3")
import pbp_update as U; U.patch_pbpstats()
season, kind = sys.argv[1], sys.argv[2]
B = "/tmp/claude-0/s/677346600498/scratchpad/rebuild3"; L = f"{B}/live"; W = f"{B}/work_{kind}_{season}"
if kind == "rs":
    from data import source
    fn, G, old = source(season); gids = sorted(G)
else:
    rr = json.load(gzip.open(f"/home/claude/impactnba/data/v3/pp_po/pp_{season}.json.gz", "rt")); rr = rr["rows"] if isinstance(rr, dict) else rr
    gids = sorted({r[0] for r in rr})
for sub in ("pbp", "game_details"):
    os.makedirs(f"{W}/{sub}", exist_ok=True)
    for g in gids:
        dst = f"{W}/{sub}/live_{g}.json"
        if not os.path.exists(dst): shutil.copy(f"{L}/{sub}/live_{g}.json", dst)
rows, fails, repairs, mism, T = [], {}, {}, 0, time.time()
for g in gids:
    try:
        out, fx = U.build_game(g, W, web=False)
        box = json.load(open(f"{W}/game_details/live_{g}.json"))["game"]
        fin = sorted([box["homeTeam"]["score"], box["awayTeam"]["score"]])
        tot = collections.Counter()
        for r in out: tot[r[3]] += r[8]; tot[r[4]] += r[9]
        if sorted(round(v) for v in tot.values()) != fin: mism += 1; raise ValueError(f"score mismatch {fin} vs {dict(tot)}")
        rows += out
        if fx: repairs[g] = fx
    except Exception as ex:
        fails[g] = repr(ex)[:200]
od = f"{B}/pp_live" if kind == "rs" else f"{B}/pp_po_live"; os.makedirs(od, exist_ok=True)
with gzip.open(f"{od}/pp_{season}.json.gz", "wt") as f:
    json.dump({"season": season, "source": "NBA.com live play-by-play via pbpstats; pbpstats lineup attribution (Dec 13 fix)", "ok": len(gids) - len(fails), "fails": fails, "repairs": repairs, "rows": rows}, f)
print(season, kind, "games", len(gids), "ok", len(gids) - len(fails), "failed", len(fails), "mismatch", mism, "repaired", len(repairs), "rows", len(rows), "weight", round(sum(r[13] for r in rows)), f"{time.time()-T:.0f}s", flush=True)
