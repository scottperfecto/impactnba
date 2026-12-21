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
(Dec 21, 2026: garbage_entries, the same entries for garbage-time possessions only, so a page can subtract them.)
"""
import collections, re

LINEUP = re.compile(r"(Poss|SecondsPlayed(Off|Def)|OpponentPoints|PlusMinus|ReboundOpportunities|ReboundedOpportunities"
                    r"|OffRebounded|OnFloorOffReb)$")
DROP = ("Period", "Penalty")


def _lu(lineup):
    return "-".join(str(x) for x in sorted(int(x) for x in str(lineup).split("-") if x))


def _secs(t):
    if isinstance(t, (int, float)): return float(t)
    m = re.match(r"PT(\d+)M([\d.]+)S", str(t))
    if m: return int(m.group(1)) * 60 + float(m.group(2))
    a, b = str(t).split(":"); return int(a) * 60 + float(b)


def garbage_possessions(game):
    """ids of the possessions in garbage time, by Cleaning the Glass's published rule: fourth quarter; a margin of 25+
    with 12-9 minutes left, 20+ with 9-6, 10+ after that; two or fewer starters on the floor, both teams combined. Garbage
    time runs to the end of the game: if the game leaves that state, the clock resets. None in games with overtime"""
    P = list(game.possessions.items); out = set()
    if not P or max(p.events[0].period for p in P) != 4: return out
    starters = {int(x) for lu in P[0].events[0].lineup_ids.values() for x in str(lu).split("-") if x}
    margins, run = [], collections.defaultdict(int)
    for p in P:
        v = list(run.values()); margins.append(abs(v[0] - v[1]) if len(v) == 2 else max(v, default=0))
        for e in p.events:
            for t, x in e.score.items(): run[t] = max(run[t], x)
    for p, mg in zip(reversed(P), reversed(margins)):
        left = _secs(p.start_time); need = 25 if left > 540 else 20 if left > 360 else 10
        on = {int(x) for lu in p.events[0].lineup_ids.values() for x in str(lu).split("-") if x}
        if p.events[0].period != 4 or mg < need or len(on & starters) > 2: break
        out.add(id(p))
    return out


def garbage_entries(game):
    """(entries for garbage time, seconds left in the fourth quarter when it began); ([], None) when there was none"""
    ids = garbage_possessions(game)
    if not ids: return [], None
    return game_entries(game, ids)[0], max(_secs(p.start_time) for p in game.possessions.items if id(p) in ids)


def game_entries(game, only=None):
    """list of entries for one game (or for the possessions whose id() is in only); possessions whose pbpstats stats
    fail are skipped and counted"""
    E = {}; failed = 0
    def ent(per, team, lu):
        k = (per, team, lu)
        if k not in E: E[k] = [collections.Counter(), collections.defaultdict(collections.Counter), collections.Counter()]
        return E[k]
    for p in game.possessions.items:
        if only is not None and id(p) not in only: continue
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
