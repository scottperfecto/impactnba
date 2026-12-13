import sys, os, json, gzip, collections, time, requests
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "/home/claude/impactnba/scripts/v3")
import pbp_update as U; U.patch_pbpstats()
from pbpstats import HEADERS
W = "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/work_2627"
old = json.load(gzip.open("/home/claude/impactnba/data/v3/pp/pp_2026-27.json.gz", "rt"))
gids = sorted({r[0] for r in old["rows"]}) if isinstance(old, dict) else sorted({r[0] for r in old})
FEED = U.FEED; S = requests.Session()
def dl(g):
    for kind, sub in (("playbyplay", "pbp"), ("boxscore", "game_details")):
        f = f"{W}/{sub}/live_{g}.json"
        if os.path.exists(f): continue
        os.makedirs(os.path.dirname(f), exist_ok=True)
        r = S.get(FEED.format(kind=kind, gid=g), headers=HEADERS, timeout=30); r.raise_for_status(); open(f, "w").write(r.text)
with ThreadPoolExecutor(8) as ex: list(ex.map(dl, gids))
rows, fails, repairs, mism = [], {}, {}, 0
for g in gids:
    try:
        out, fx = U.build_game(g, W, web=False)
        box = json.load(open(f"{W}/game_details/live_{g}.json"))["game"]
        fin = sorted([box["homeTeam"]["score"], box["awayTeam"]["score"]]); tot = collections.Counter()
        for r in out: tot[r[3]] += r[8]; tot[r[4]] += r[9]
        if sorted(round(v) for v in tot.values()) != fin: mism += 1; raise ValueError(f"score mismatch {fin} vs {dict(tot)}")
        rows += out
        if fx: repairs[g] = fx
    except Exception as ex: fails[g] = repr(ex)[:200]
print(json.dumps({k: v for k, v in old.items() if k != "rows"})[:600] if isinstance(old, dict) else "old list")
new = dict(old) if isinstance(old, dict) else {}
new.update({"rows": rows, "fails": fails, "repairs": repairs, "attribution": "pbpstats possession stats (Dec 13, 2026 fix)"})
json.dump(new, gzip.open(f"{W}/pp_2026-27.json.gz", "wt"))
print("games", len(gids), "ok", len(gids) - len(fails), "fails", fails, "mismatch", mism, "repaired", len(repairs), "rows", len(rows), "weight", round(sum(r[13] for r in rows)))
