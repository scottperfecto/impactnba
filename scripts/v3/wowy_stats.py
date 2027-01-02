"""Shared WOWY Viewer stat columns: the per-player numbers summed over lineup entries (same definitions as the
shrinkage test, research/wowy/shrink_test.py, plus on-floor seconds for per-36 and totals, and the team's FGA, FTA and
turnovers while the player is on, for USG%; those three are filled in by the caller from the whole lineup's counts)."""
import numpy as np

Z = ("AtRim", "ShortMidRange", "LongMidRange", "Corner3", "Arc3")
ZN = ("rim", "paint", "mid", "corner3", "above3")
COLS = ["offp", "defp", "orebch", "drebch", "pts", "fga", "fgm", "fg3a", "fg3m", "fta", "ftm", "ast", "tov", "stl", "blk",
        "oreb", "dreb", "pf", "pfd", "astd"] + [f"{z}_a" for z in ZN] + [f"{z}_m" for z in ZN] + \
       ["t_offp", "t_defp", "t_ptsf", "t_ptsa", "t_actf", "t_acta", "t_projf", "t_proja", "sec", "t_fga", "t_fta", "t_tov"]
# NBA shot quality (sq_rows.py), appended so the columns above keep their places. q_s*: the player's own graded shots;
# q_d*: shots he was the closest defender on; q_t*: the team's graded shots and q_o*: the opponents', while he was on.
# Raw only: not in the shrinkage test (Scott, Jan 1, 2027: it's the NBA's model, shown as is).
SQ_OWN = ["sA", "sM", "sX", "sXe", "sP", "s3A", "s3M", "s3X", "sD", "sT", "sO", "sH", "sE", "dA", "dM", "dX", "dXe", "dP"]
SQ_SIDE = ["sA", "sXe", "sM", "s3M"]
SQ = [f"q_{k}" for k in SQ_OWN] + [f"q_t{k[1:]}" for k in SQ_SIDE] + [f"q_o{k[1:]}" for k in SQ_SIDE]
COLS = COLS + SQ
C = {k: i for i, k in enumerate(COLS)}
ADJ = slice(C["t_offp"], C["t_proja"] + 1)


def base(lo, c):
    """lo: lineup-level counts while the lineup was on; c: one player's own counts (wowy_rows.py)"""
    v = np.zeros(len(COLS))
    v[C["offp"]] = lo.get("OffPoss", 0); v[C["defp"]] = lo.get("DefPoss", 0)
    v[C["sec"]] = lo.get("SecondsPlayedOff", 0) + lo.get("SecondsPlayedDef", 0)
    v[C["orebch"]] = sum(x for k, x in lo.items() if k.endswith("OffReboundOpportunities") and not k.startswith("SecondChance"))
    v[C["drebch"]] = sum(x for k, x in lo.items() if k.endswith("DefReboundOpportunities") and not k.startswith("SecondChance"))
    g = c.get
    for i, z in enumerate(Z):
        m = g("Assisted" + z, 0) + g("Unassisted" + z, 0); a = m + g("Missed" + z, 0) + g(z + "Blocked", 0)
        v[C[f"{ZN[i]}_a"]] = a; v[C[f"{ZN[i]}_m"]] = m
        v[C["fga"]] += a; v[C["fgm"]] += m; v[C["astd"]] += g("Assisted" + z, 0)
        if i >= 3: v[C["fg3a"]] += a; v[C["fg3m"]] += m
    v[C["ftm"]] = g("FtsMade", 0) + g("TechFtsMade", 0); v[C["fta"]] = v[C["ftm"]] + g("FtsMissed", 0) + g("TechFtsMissed", 0)
    v[C["pts"]] = 2 * v[C["fgm"]] + v[C["fg3m"]] + v[C["ftm"]]
    v[C["ast"]] = sum(g(z + "Assists", 0) for z in Z)
    v[C["tov"]] = g("BadPassTurnovers", 0) + g("LostBallTurnovers", 0) + g("DeadBallTurnovers", 0)
    v[C["stl"]] = g("BadPassSteals", 0) + g("LostBallSteals", 0)
    v[C["blk"]] = sum(g("Blocked" + z, 0) for z in Z)
    v[C["oreb"]] = sum(x for k, x in c.items() if k.endswith("OffRebounds") and not k.startswith("SecondChance"))
    v[C["dreb"]] = sum(x for k, x in c.items() if k.endswith("DefRebounds") and not k.startswith("SecondChance"))
    v[C["pf"]] = sum(x for k, x in c.items() if k.endswith(" Fouls") and k not in ("Double Fouls",) and "Technical" not in k)
    v[C["pfd"]] = sum(x for k, x in c.items() if k.endswith(" Fouls Drawn") and k not in ("Double Fouls Drawn",))
    return v


def sq_add(v, own, team, opp):
    """add shot quality counts to a vector from base(): own = this player's sq counts (or the team's, for a team
    vector), team / opp = the whole lineup's and the opponents' sq counts in the same entry"""
    for k in SQ_OWN: v[C["q_" + k]] += own.get(k, 0)
    for k in SQ_SIDE: v[C["q_t" + k[1:]]] += team.get(k, 0); v[C["q_o" + k[1:]]] += opp.get(k, 0)
    return v
