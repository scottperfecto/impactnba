"""Per-lineup player stats for the WOWY Viewer, from a parsed pbpstats Game.

Uses the same pbpstats possession stats (and so the same lineup attribution) as pp_rows.py: every stat is credited to
the lineups on the floor when it happened. For each game, period, team and five-man lineup it keeps:

  lo  lineup-level counts (possessions, seconds, points allowed, rebound chances ...), counted once per lineup
  pl  each player's own counts while that lineup was on (shots by zone, assists by zone, rebounds, turnovers ...),
      keyed by player id; "0" holds team stats with no player (team rebounds, team turnovers)
  vs  the opponents' player counts summed while that lineup was on (for defensive four factors and shot defense)

Stat names are pbpstats' own keys. Keys that pbpstats splits further by context (Period*, Penalty*) are dropped;
SecondChance* keys are kept for second-chance points. Entry: [period, team, "id-id-id-id-id", lo, pl, vs].
(Dec 14, 2026: first version for the WOWY Viewer.)
"""
import collections, re

LINEUP = re.compile(r"(Poss|SecondsPlayed(Off|Def)|OpponentPoints|PlusMinus|ReboundOpportunities|ReboundedOpportunities"
                    r"|OffRebounded|OnFloorOffReb)$")
DROP = ("Period", "Penalty")


def _lu(lineup):
    return "-".join(str(x) for x in sorted(int(x) for x in str(lineup).split("-") if x))


def game_entries(game):
    """list of entries for one game; possessions whose pbpstats stats fail are skipped and counted"""
    E = {}; failed = 0
    def ent(per, team, lu):
        k = (per, team, lu)
        if k not in E: E[k] = [collections.Counter(), collections.defaultdict(collections.Counter), collections.Counter()]
        return E[k]
    for p in game.possessions.items:
        try: stats = p.possession_stats
        except Exception: failed += 1; continue
        per = p.events[0].period
        for s in stats:
            k = s["stat_key"]
            if k.startswith(DROP) or not s.get("lineup_id"): continue
            v = s["stat_value"]; t = s["team_id"]; lu = _lu(s["lineup_id"])
            mine = ent(per, t, lu)
            if LINEUP.search(k):
                mine[0][k] += v / max(1, lu.count("-") + 1)        # each player on the floor gets a copy
                continue
            mine[1][str(s.get("player_id") or 0)][k] += v
            if s.get("opponent_lineup_id") and s.get("opponent_team_id"):
                ent(per, s["opponent_team_id"], _lu(s["opponent_lineup_id"]))[2][k] += v
    out = []
    for (per, t, lu), (lo, pl, vs) in E.items():
        rnd = lambda c: {k: round(v, 3) for k, v in c.items() if v}
        out.append([per, t, lu, rnd(lo), {pid: rnd(c) for pid, c in pl.items() if c}, rnd(vs)])
    return out, failed
