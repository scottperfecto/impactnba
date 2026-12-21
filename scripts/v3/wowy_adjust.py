"""Raw and IMPACT-adjusted points for every (game, period, team, five-man lineup), for the WOWY Viewer's
Advanced columns. Uses the v3.0 engine's adjusted possessions, so a WOWY split adds up the same way IMPACT does.

  python3 scripts/v3/wowy_adjust.py --pp data/v3/pp/pp_2026-27.json.gz --summaries data/v3/summary --season 2026-27 \
      --out /tmp/wowy_adj_2026-27.json.gz

Output: {"season", "cols": [...], "e": {"gid|period|team|lineup": [8 numbers]}} with cols
  off_poss, def_poss       possession shares (pbpstats attribution)
  pts_for, pts_against     raw points
  act_for, act_against     Actual IMPACT's adjusted points (shooting luck + opposing five)
  proj_for, proj_against   Projected IMPACT's adjusted points (shooting luck only)
(Dec 14, 2026: first version.)
"""
import sys, os, json, gzip, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import v3
from build import load_summary, prev

COLS = ["off_poss", "def_poss", "pts_for", "pts_against", "act_for", "act_against", "proj_for", "proj_against"]

def entries(rows, priors, garbage=None):
    """possession rows + the three previous seasons' summaries -> {"gid|period|team|lineup": [8 numbers]}.
    garbage: {gid: seconds left in the fourth when garbage time began}; if given, returns (all, garbage time only)"""
    L = lambda x: x if isinstance(x, list) else str(x).split("-")
    keep = [r for r in rows if len(L(r[5])) == 5 and len(L(r[6])) == 5]     # the same filter as v3.arrays
    d = v3.arrays(rows); assert len(keep) == len(d["pts"])
    hist3 = v3.history_3p(priors)
    aO, aD = v3.adjusted_points(d, hist3, use_b=False)
    bO, bD = v3.adjusted_points(d, hist3, use_b=True)
    E, X = (collections.defaultdict(lambda: [0.0] * 8) for _ in range(2)); w = d["w"]; pts = d["pts"]
    lu = lambda five: "-".join(str(int(x)) for x in five)
    for k, r in enumerate(keep):
        g, per = r[0], r[1]
        late = garbage and per == 4 and r[2] <= garbage.get(g, -1)
        for T in (E, X) if late else (E,):
            o = T[f"{g}|{per}|{int(r[3])}|{lu(d['off5'][k])}"]; o[0] += w[k]; o[2] += pts[k]; o[4] += bO[k]; o[6] += aO[k]
            q = T[f"{g}|{per}|{int(r[4])}|{lu(d['def5'][k])}"]; q[1] += w[k]; q[3] += pts[k]; q[5] += bD[k]; q[7] += aD[k]
    E, X = ({k: [round(float(x), 3) for x in v] for k, v in T.items()} for T in (E, X))
    return E if garbage is None else (E, X)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--pp", required=True); ap.add_argument("--summaries", required=True)
    ap.add_argument("--season", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
    R = json.load(gzip.open(a.pp, "rt")); rows = R["rows"] if isinstance(R, dict) else R
    out_dir = os.path.dirname(os.path.abspath(a.summaries))
    priors = [load_summary(out_dir, prev(a.season, k)) for k in (1, 2, 3)]
    E = entries(rows, priors)
    with gzip.open(a.out, "wt") as f: json.dump({"season": a.season, "cols": COLS, "e": E}, f, separators=(",", ":"))
    print(a.season, "entries", len(E))
