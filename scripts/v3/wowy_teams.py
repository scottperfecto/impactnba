"""Split a season's WOWY Viewer lineup stats into one small file per team, for the browser.

  python3 scripts/v3/wowy_teams.py --raw data/v3/wowy/raw/2026-27.json.gz --games data/2026-27_rs_games.json \
      --season-file data/2026-27_rs.json --out data/v3/wowy/2026-27

Each team file: {"team", "season", "keys": [stat names], "games": [[gid, date, opponent, home?], ...],
"players": {id: name}, "lineups": ["id-id-id-id-id", ...],
"adj_cols": [...], "e": [[game index, period, lineup index, lo, pl, vs, adj], ...]} with lo / pl / vs as
{key index: value} (see wowy_rows.py) and adj as raw and IMPACT-adjusted points (see wowy_adjust.py; null if none).
Any on/off split, for one player or a group, is a sum over entries, so the browser can filter by game, opponent and
quarter without a new data run.
"""
import json, gzip, os, argparse, collections

ap = argparse.ArgumentParser()
ap.add_argument("--raw", required=True); ap.add_argument("--games", required=True)
ap.add_argument("--season-file", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--adj", help="wowy_adjust.py output for the same season (raw and IMPACT-adjusted points)")
a = ap.parse_args()
A = json.load(gzip.open(a.adj, "rt")) if a.adj else {"cols": [], "e": {}}
R = json.load(gzip.open(a.raw, "rt")); G = json.load(open(a.games)); S = json.load(open(a.season_file))
names = {}
for t in S["teams"]:
    for pid, p in t["players"].items(): names[str(pid)] = p[0]
ginfo = {g[0]: g for g in G["games"]}

per_team = collections.defaultdict(lambda: {"games": [], "gidx": {}, "lineups": [], "lidx": {}, "e": [], "pids": set()})
keys, kidx = [], {}
def ki(k):
    if k not in kidx: kidx[k] = len(keys); keys.append(k)
    return kidx[k]
def pack(c): return {ki(k): v for k, v in c.items()}

tid_abbr = {}
for gid, entries in R["games"].items():
    g = ginfo.get(gid); teams = sorted({e[1] for e in entries})
    if not g or len(teams) != 2: continue
    for e in entries:
        per, tid, lu, lo, pl, vs = e
        T = per_team[tid]
        if gid not in T["gidx"]:
            # games list: [gid, date, away, home, ...]; work out this team's abbreviation from the pair
            T["gidx"][gid] = len(T["games"]); T["games"].append([gid, g[1], g[2], g[3]])
        if lu not in T["lidx"]: T["lidx"][lu] = len(T["lineups"]); T["lineups"].append(lu)
        T["pids"].update(lu.split("-"))
        T["e"].append([T["gidx"][gid], per, T["lidx"][lu], pack(lo), {p: pack(c) for p, c in pl.items()}, pack(vs),
                       A["e"].get(f"{gid}|{per}|{tid}|{lu}")])

# team id -> abbreviation: the abbreviation present in every one of its games
for tid, T in per_team.items():
    common = None
    for _, _, aw, hm in T["games"]:
        common = {aw, hm} if common is None else common & {aw, hm}
    tid_abbr[tid] = sorted(common)[0] if common and len(common) == 1 else str(tid)

os.makedirs(a.out, exist_ok=True); sizes = {}
for tid, T in per_team.items():
    ab = tid_abbr[tid]
    games = [[gid, d, hm if aw == ab else aw, int(hm == ab)] for gid, d, aw, hm in T["games"]]
    out = {"team": ab, "team_id": tid, "season": R["season"], "keys": keys, "games": games,
           "players": {p: names.get(p, p) for p in sorted(T["pids"])}, "lineups": T["lineups"], "adj_cols": A["cols"], "e": T["e"]}
    f = f"{a.out}/{ab}.json"; json.dump(out, open(f, "w"), separators=(",", ":")); sizes[ab] = os.path.getsize(f)
print(len(sizes), "teams; KB per team min/median/max:", min(sizes.values()) // 1024, sorted(sizes.values())[len(sizes) // 2] // 1024, max(sizes.values()) // 1024)
