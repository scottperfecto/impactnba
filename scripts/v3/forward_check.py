"""Forward check (logged in the v3.0 test plan, Dec 13, 2026): score the shipped v3.0 numbers month by month.

  python3 scripts/v3/forward_check.py --season 2026-27 [--data data]
  python3 scripts/v3/forward_check.py --calibrate 2025-26 --pp <folder with pp_2025-26.json.gz> [--data data]

For each completed calendar month M (December on): rate players on every game of the season before M starts
(Actual IMPACT, Projected IMPACT, raw on/off), then predict M's lineup results: lineup net per 100 minus the team's,
team-centered, weighted by possessions; predicted = sum of the five ratings, team-centered; unrated players count 0.
Skill = 100 x (1 - squared error / squared target) with one scaling slope per method fit on the calibration season
(2025-26, scored the same way), stored in data/v3/forward/calibration.json, so the season never fits its own slope.
Writes data/v3/forward/<season>.json.
"""
import sys, os, json, gzip, argparse, collections, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3

METHODS = ("raw", "actual", "projected")
FIRST_MONTH = 12
RNG = np.random.default_rng(20261213)


def prev(s, k): y = int(s[:4]) - k; return f"{y}-{str(y + 1)[2:]}"


def load_rows(season, pp_dir):
    return json.load(gzip.open(f"{pp_dir}/pp_{season}.json.gz", "rt"))["rows"]


DATES = None   # optional {game id: date} file for a past season (calibration)


def game_dates(season, data, rows):
    if DATES: return json.load(open(DATES))
    f = f"{data}/{season}_rs_games.json"
    if os.path.exists(f):
        G = {g[0]: g[1] for g in json.load(open(f))["games"]}
        if all(r[0] in G for r in rows[:1000]): return G
    raise SystemExit(f"no game dates for {season}")


def months(dates, today):
    ms = sorted({d[:7] for d in dates.values()})
    out = []
    for m in ms:
        y, mo = int(m[:4]), int(m[5:])
        if mo < FIRST_MONTH and y == int(ms[0][:4]): continue           # season's first calendar year: December on
        end = dt.date(y + (mo == 12), mo % 12 + 1, 1)
        if end <= today: out.append((m, dt.date(y, mo, 1).isoformat(), end.isoformat()))
    return out


def ratings(rows, season, data):
    priors = []
    for k in (1, 2, 3):
        f = f"{data}/v3/summary/{prev(season, k)}.json"
        priors.append(json.load(open(f)) if os.path.exists(f) else None)
    teams, _ = v3.season(rows, priors)
    R = {m: {} for m in METHODS}
    for t, P in teams.items():
        for p in P:
            k = (int(t), int(p["id"]))
            R["raw"][k] = p["raw"][0] - p["raw"][1]; R["actual"][k] = p["act"][0] - p["act"][1]; R["projected"][k] = p["proj"][0] - p["proj"][1]
    return R


def lineup_rows(rows):
    """{team: {lineup: [off poss, def poss, pts for, pts against]}}"""
    acc = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0]))
    for r in rows:
        if len(r[5]) != 5 or len(r[6]) != 5: continue
        w = r[13] if len(r) > 13 else 1.0
        a = acc[int(r[3])][tuple(sorted(int(x) for x in r[5]))]; a[0] += w; a[2] += r[8]
        b = acc[int(r[4])][tuple(sorted(int(x) for x in r[6]))]; b[1] += w; b[3] += r[8]
    return acc


def score_groups(R, month_rows, tag):
    """{method: {group: [Sxx, Sxy, Syy]}} with one group per team for this month"""
    out = {m: {} for m in METHODS}
    for t, L in lineup_rows(month_rows).items():
        ks = [k for k, v in L.items() if v[0] > 0 and v[1] > 0]
        if len(ks) < 2: continue
        v = np.array([L[k] for k in ks]); w = (v[:, 0] + v[:, 1]) / 2
        y = 100 * (v[:, 2] / v[:, 0] - v[:, 3] / v[:, 1]); y -= (w * y).sum() / w.sum()
        for m in METHODS:
            x = np.array([sum(R[m].get((t, p), 0.0) for p in k) for k in ks]); x -= (w * x).sum() / w.sum()
            out[m][f"{tag}|{t}"] = np.array([(w * x * x).sum(), (w * x * y).sum(), (w * y * y).sum()])
    return out


def skill(G, b, counts=None):
    v = sum(g * (1 if counts is None else counts[i]) for i, g in enumerate(G.values()))
    return 100 * (1 - (v[2] - 2 * b * v[1] + b * b * v[0]) / v[2])


def run_season(season, rows, data, today):
    dates = game_dates(season, data, rows)
    per = {}
    for m, start, end in months(dates, today):
        before = [r for r in rows if dates[r[0]] < start]
        inside = [r for r in rows if start <= dates[r[0]] < end]
        if not before or not inside: continue
        per[m] = score_groups(ratings(before, season, data), inside, m)
    return per


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--season"); ap.add_argument("--calibrate"); ap.add_argument("--pp")
    ap.add_argument("--data", default="data"); ap.add_argument("--dates"); a = ap.parse_args()
    global DATES; DATES = a.dates
    od = f"{a.data}/v3/forward"; os.makedirs(od, exist_ok=True)
    if a.calibrate:
        per = run_season(a.calibrate, load_rows(a.calibrate, a.pp or f"{a.data}/v3/pp"), a.data, dt.date(2100, 1, 1))
        cal = {"season": a.calibrate, "months": sorted(per), "slope": {}}
        for m in METHODS:
            v = sum(g for mo in per.values() for g in mo[m].values()); cal["slope"][m] = float(v[1] / v[0])
        json.dump(cal, open(f"{od}/calibration.json", "w"), indent=1); print(json.dumps(cal)); return
    cal = json.load(open(f"{od}/calibration.json")); b = cal["slope"]
    rows = load_rows(a.season, a.pp or f"{a.data}/v3/pp")
    per = run_season(a.season, rows, a.data, dt.datetime.now(dt.timezone.utc).date())
    out = {"season": a.season, "calibration": cal["season"], "slopes": b, "updated": dt.datetime.now(dt.timezone.utc).date().isoformat(),
           "months": [], "to_date": None}
    allG = {m: {} for m in METHODS}
    for mo in sorted(per):
        G = per[mo]
        for m in METHODS: allG[m].update(G[m])
        out["months"].append({"month": mo, "teams": len(G["raw"]), **{m: round(skill(G[m], b[m]), 3) for m in METHODS}})
    if allG["raw"]:
        keys = sorted(allG["raw"]); Gs = {m: {k: allG[m][k] for k in keys} for m in METHODS}
        boot = collections.defaultdict(list)
        for _ in range(1000):
            c = np.bincount(RNG.integers(0, len(keys), len(keys)), minlength=len(keys))
            s = {m: skill(Gs[m], b[m], c) for m in METHODS}
            boot["actual_vs_raw"].append(s["actual"] - s["raw"]); boot["projected_vs_raw"].append(s["projected"] - s["raw"])
            boot["projected_vs_actual"].append(s["projected"] - s["actual"])
        val = {m: skill(Gs[m], b[m]) for m in METHODS}
        out["to_date"] = {**{m: round(val[m], 3) for m in METHODS},
                          "diffs": {k: {"diff": round(float(val[k.split("_vs_")[0]] - val[k.split("_vs_")[1]]), 3),
                                        "ci90": [round(float(np.percentile(v, 5)), 3), round(float(np.percentile(v, 95)), 3)]} for k, v in boot.items()}}
    json.dump(out, open(f"{od}/{a.season}.json", "w"), indent=1); print(json.dumps(out)[:800])


if __name__ == "__main__":
    main()
