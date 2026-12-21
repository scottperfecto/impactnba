"""Possession rows from a parsed pbpstats Game, with pbpstats' own lineup attribution.

Each stat is credited to the lineups on the floor when it happened (pbpstats' rules, including its free-throw rule),
so a possession with a substitution in the middle becomes one row per lineup pair. Each row carries the share of the
possession that pbpstats credits to that pair (OffPoss), the points each side scored while those lineups were on, and
the three-point and free-throw attempts credited to them. Totals match pbpstats (and its public API) exactly.

Row: [gid, period, start clock (s), offense team, defense team, offense five, defense five, offense margin at the
possession's start, offense points, defense points, shots, None, None, possession weight]
shots: [[player, team, 3 or 1, made], ...]. Index 11-12 are kept free for builders that add stint data.
(Dec 13, 2026: replaces crediting a whole possession to the lineups at its first event.)
(Dec 21, 2026: takes the offense from the possession's own stats; see game_rows.)
"""
import collections


def _key(lineup):
    return tuple(sorted(int(x) for x in str(lineup).split("-") if x))


def _pair_of_event(e, team):
    """(team's lineup, opponent lineup) that pbpstats credits this event to, from its event_stats"""
    for s in getattr(e, "event_stats", None) or []:
        if s.get("team_id") == team and s.get("lineup_id") and s.get("opponent_lineup_id"):
            return _key(s["lineup_id"]), _key(s["opponent_lineup_id"])
    lu = e.lineup_ids; opp = [t for t in lu if t != team]
    if team in lu and opp: return _key(lu[team]), _key(lu[opp[0]])
    return None


def _fallback_stats(p, before):
    """when pbpstats can't compute a possession's stats (a broken feed event), credit it whole to the lineups at its
    first event, as the old builder did"""
    lu = p.events[0].lineup_ids; off = p.offense_team_id; out = []
    opp = [t for t in lu if t != off]
    if off not in lu or len(opp) != 1: return out
    pts = collections.Counter(); run = {t: before.get(t, 0) for t in (off, opp[0])}
    for e in p.events:
        for t in run:
            new = max(run[t], e.score.get(t, 0)); pts[t] += new - run[t]; run[t] = new
    out.append({"team_id": off, "lineup_id": lu[off], "opponent_lineup_id": lu[opp[0]], "stat_key": "OffPoss", "stat_value": 1})
    out.append({"team_id": opp[0], "lineup_id": lu[opp[0]], "opponent_lineup_id": lu[off], "stat_key": "OpponentPoints", "stat_value": pts[off]})
    if pts[opp[0]]: out.append({"team_id": off, "lineup_id": lu[off], "opponent_lineup_id": lu[opp[0]], "stat_key": "OpponentPoints", "stat_value": pts[opp[0]]})
    return out


def game_rows(game, gid, start_clock, fallbacks=None):
    """start_clock(possession) -> seconds; returns (rows, possessions skipped). fallbacks: optional list that collects
    possessions whose pbpstats stats failed and were credited whole to their opening lineups"""
    from pbpstats.resources.enhanced_pbp import FieldGoal, FreeThrow
    running = collections.defaultdict(int); out = []; skipped = 0
    for p in game.possessions.items:
        ev = p.events
        try: stats = p.possession_stats
        except Exception:
            stats = _fallback_stats(p, running)
            if fallbacks is not None: fallbacks.append((gid, ev[0].period, start_clock(p)))
        # the offense is the team pbpstats credits with the possession. p.offense_team_id reads it from the first event, which
        # is the other team's when between-quarter substitutions are logged before the period starts (Dec 21, 2026 fix)
        had = {s["team_id"] for s in stats if s["stat_key"] == "OffPoss"}
        off = p.offense_team_id if not had or p.offense_team_id in had else had.pop()
        teams = {s["team_id"] for s in stats} | set(ev[0].lineup_ids)
        defn = [t for t in teams if t != off]
        if len(defn) != 1: skipped += 1; continue
        defn = defn[0]
        margin = running[off] - running[defn]
        for e in ev:
            for t in (off, defn): running[t] = max(running[t], e.score.get(t, 0))
        # per lineup pair (offense five, defense five): [weight, offense points, defense points]
        acc = collections.defaultdict(lambda: [0.0, 0.0, 0.0]); n = collections.Counter()
        for s in stats:
            k, v = s["stat_key"], s["stat_value"]
            if k not in ("OffPoss", "OpponentPoints"): continue
            me, opp = _key(s["lineup_id"]), _key(s["opponent_lineup_id"])
            if s["team_id"] == off:
                pair = (me, opp)
                if k == "OffPoss": acc[pair][0] += v; n[(pair, 0)] += 1
                else: acc[pair][2] += v; n[(pair, 2)] += 1          # points the defense scored on this possession
            elif s["team_id"] == defn and k == "OpponentPoints":
                pair = (opp, me); acc[pair][1] += v; n[(pair, 1)] += 1
        for (pair, j), c in n.items(): acc[pair][j] /= c           # one entry per player on the floor
        shots = collections.defaultdict(list)
        for e in ev:
            if isinstance(e, FieldGoal) and e.shot_value == 3: kind = 3
            elif isinstance(e, FreeThrow): kind = 1
            else: continue
            t = e.team_id; pr = _pair_of_event(e, t)
            if pr is None: continue
            pair = pr if t == off else (pr[1], pr[0])
            shots[pair].append([e.player1_id, t, kind, int(e.is_made)])
        for pair in set(acc) | set(shots):
            w, po, pd = acc.get(pair, (0.0, 0.0, 0.0))
            if pair not in acc: acc[pair] = [0.0, 0.0, 0.0]
            out.append([gid, ev[0].period, start_clock(p), off, defn, list(pair[0]), list(pair[1]), margin,
                        round(po, 4), round(pd, 4), shots.get(pair, []), None, None, round(w, 4)])
    return out, skipped
