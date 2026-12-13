"""Normalize every development / set-aside season's possession rows into one compact format (pickle per season).

Fields (numpy arrays, one entry per possession):
  gid (int), day (days since the season's first game), period, clock (seconds left in the period),
  off, dfn (team ids), off5, def5 (n x 5 player ids, int64), margin (offense lead at start), pts (offense points),
  garbage (bool, 4th-quarter margin rule), stint (n x 10 seconds each of the ten players had been on the floor
  at the start of the possession, offense five then defense five; NaN where entry times aren't recorded)
Shots: sh_row, sh_pid, sh_tid, sh_kind (3 or 1), sh_made  (every 3PA and FTA)
"""
import sys, os, json, gzip, glob, pickle, datetime as dt
import numpy as np

S = "/tmp/claude-0/s/677346600498/scratchpad"
OUT = f"{S}/rebuild3/h/data"
ZIP = f"{S}/pbpzip/response_data/game_details"

def garbage(period, secs, margin):
    if period != 4: return False
    m = abs(margin)
    return (secs > 540 and m >= 25) or (360 < secs <= 540 and m >= 20) or (secs <= 360 and m >= 10)

def pstart(p): return (p - 1) * 720 if p <= 4 else 2880 + (p - 5) * 300
def plen(p): return 720 if p <= 4 else 300

def old_dates(season):
    yy = season[2:4]; G = {}
    for f in glob.glob(f"{ZIP}/stats_summary_002{yy}*.json"):
        rs = json.load(open(f))["resultSets"][0]; h = rs["headers"]; r = rs["rowSet"][0]
        G[r[h.index("GAME_ID")]] = r[h.index("GAME_DATE_EST")][:10]
    return G

def source(season):
    y = int(season[:4])
    if y <= 2018: return f"{S}/rebuild3/pp/pp_{season}.json.gz", old_dates(season), True
    if y in (2020, 2021, 2022):
        G = {g["GameId"]: g["Date"] for g in json.load(gzip.open(f"{S}/holdout/ha_{season}.json.gz", "rt"))["games"]}
        return f"{S}/rebuild3/pp_live/pp_{season}.json.gz", G, False
    if y in (2023, 2024, 2025):
        G = {g["GameId"]: g["Date"] for g in json.load(open(f"{S}/study/games_{season}.json"))["results"]}
        return f"{S}/rebuild3/pp_live/pp_{season}.json.gz", G, False
    raise ValueError(season)

def build(season):
    fn, G, old = source(season)
    rows = json.load(gzip.open(fn, "rt"))["rows"]
    st = dt.date.fromisoformat(min(G.values()))
    L = lambda x: x if isinstance(x, list) else x.split("-")
    keep = [r for r in rows if r[0] in G and len(L(r[5])) == 5 and len(L(r[6])) == 5]
    dropped = sum(1 for r in rows if r[0] in G) - len(keep)
    n = len(keep)
    out = {k: np.zeros(n, t) for k, t in [("gid", np.int64), ("day", np.int16), ("period", np.int8), ("clock", np.float32),
                                          ("off", np.int64), ("dfn", np.int64), ("margin", np.int16), ("pts", np.float32), ("w", np.float32), ("garbage", bool)]}
    out["off5"] = np.zeros((n, 5), np.int64); out["def5"] = np.zeros((n, 5), np.int64)
    out["stint"] = np.full((n, 10), np.nan, np.float32)
    sh = [[], [], [], [], []]
    for k, r in enumerate(keep):
        p = r[1]
        clock = (plen(p) - (r[2] - pstart(p))) if old else r[2]
        o5 = sorted(int(x) for x in (r[5] if isinstance(r[5], list) else r[5].split("-")))
        d5 = sorted(int(x) for x in (r[6] if isinstance(r[6], list) else r[6].split("-")))
        out["gid"][k] = int(r[0]); out["day"][k] = (dt.date.fromisoformat(G[r[0]]) - st).days; out["period"][k] = p
        out["clock"][k] = clock; out["off"][k] = r[3]; out["dfn"][k] = r[4]; out["margin"][k] = r[7]; out["pts"][k] = r[8]; out["w"][k] = r[13]
        out["garbage"][k] = garbage(p, clock, r[7]); out["off5"][k] = o5; out["def5"][k] = d5
        if old and len(r) > 12:
            ent = r[12]; t0 = r[2]
            out["stint"][k] = [t0 - ent.get(str(x), t0) for x in o5 + d5]
        for pid, tid, kind, made in r[10]:
            sh[0].append(k); sh[1].append(int(pid or 0)); sh[2].append(int(tid or 0)); sh[3].append(kind); sh[4].append(made)
    for name, v in zip(("sh_row", "sh_pid", "sh_tid", "sh_kind", "sh_made"), sh): out[name] = np.array(v, np.int64)
    out["season"] = season; out["games"] = len(set(out["gid"].tolist())); out["dropped_bad_lineup"] = dropped
    pickle.dump(out, open(f"{OUT}/{season}.pkl", "wb"))
    return season, n, out["games"], "bad-lineup rows dropped", dropped

if __name__ == "__main__":
    for s in sys.argv[1:]:
        print(*build(s), flush=True)
