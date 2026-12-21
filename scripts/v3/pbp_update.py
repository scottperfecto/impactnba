"""Add the current season's newly finished games to the v3.0 possession file, from NBA.com play-by-play (pbpstats).

  python3 scripts/v3/pbp_update.py --dir /tmp/out [--season auto] [--limit 200]

Reads the season's games list (<dir>/<season>_rs_games.json, kept by refresh.py), builds possessions for every
game not yet in <dir>/v3/pp/pp_<season>.json.gz, and rewrites that file. Games that fail are recorded and retried
on the next run. Row format: see v3.py.
"""
import sys, os, json, gzip, glob, time, re, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def patch_pbpstats():
    from pbpstats.resources.enhanced_pbp import FieldGoal, FreeThrow
    from pbpstats.resources.enhanced_pbp.live.enhanced_pbp_item import LiveEnhancedPbpItem
    from pbpstats.resources.enhanced_pbp.live.rebound import LiveRebound
    LiveEnhancedPbpItem.player1_id = 0   # 2026-27 feeds omit personId on events with no player
    def _missed_shot(self):              # 2026-27 feeds drop shotActionNumber on some rebounds
        target = getattr(self, "shot_action_number", None); ev = self.previous_event
        while ev is not None and target:
            if ev.event_num == target: return ev
            ev = ev.previous_event
        ev = self.previous_event
        while ev is not None:
            if isinstance(ev, (FieldGoal, FreeThrow)) and not ev.is_made: return ev
            ev = ev.previous_event
        raise ValueError(f"rebound {self.event_num}: no earlier missed shot")
    LiveRebound.missed_shot = property(_missed_shot)
    # Dec 2026 feeds log missed end-of-period heaves as their own "heave" event (a team attempt, no player). The rebound
    # that follows is a placeholder, not a real rebound; without this the whole possession's stats failed
    real = LiveRebound.is_real_rebound.fget
    LiveRebound.is_real_rebound = property(lambda self: isinstance(self.missed_shot, (FieldGoal, FreeThrow)) and real(self))
    # the feed's "Game End" line has no team on offense, so pbpstats credited both teams with a defensive possession
    played = LiveEnhancedPbpItem._get_possessions_played_stats_items
    LiveEnhancedPbpItem._get_possessions_played_stats_items = lambda self: played(self) if self.get_offense_team_id() in self.current_players else []
    # some violations carry no subType; pbpstats' possession stats read it
    LiveEnhancedPbpItem.stripped_sub_type = property(lambda self: str(getattr(self, "sub_type", "") or "").replace("-", "").replace(" ", ""))

def secs(t):
    if isinstance(t, (int, float)): return float(t)
    m = re.match(r"PT(\d+)M([\d.]+)S", str(t)); return int(m.group(1)) * 60 + float(m.group(2)) if m else -1

def game_rows(client, gid):
    """possession rows for one game, with pbpstats' lineup attribution (see pp_rows.py)"""
    import pp_rows
    game = client.Game(gid)
    rows, skipped = pp_rows.game_rows(game, gid, lambda p: secs(p.start_time))
    return rows

# ---------- repairs for NBA.com feed problems (applied only to games that fail to parse) ----------
FEED = "https://nba-prod-us-east-1-mediaops-stats.s3.amazonaws.com/NBA/liveData/{kind}/{kind}_{gid}.json"

def download(gid, d):
    import requests
    from pbpstats import HEADERS
    for kind, sub in (("playbyplay", "pbp"), ("boxscore", "game_details")):
        f = f"{d}/{sub}/live_{gid}.json"
        if os.path.exists(f): continue
        os.makedirs(os.path.dirname(f), exist_ok=True)
        r = requests.get(FEED.format(kind=kind, gid=gid), headers=HEADERS, timeout=30); r.raise_for_status()
        open(f, "w").write(r.text); time.sleep(0.2)

def _period_clock(per): return "PT12M00.00S" if per <= 4 else "PT05M00.00S"

def period_starters(actions, per, team, roster=None):
    """players on the floor when the period began, from substitution events: a player started unless his first
    substitution in the period is a check-in after the opening tip. Changes logged at the opening clock count as
    between-period changes. If fewer than five are found, the rest come from the previous period's closing
    lineup among players with no substitution this period."""
    t0 = _period_clock(per); seen, subs = [], {}
    for a in actions:
        if a["period"] != per or a.get("teamId") != team or not a.get("personId"): continue
        if roster and a["personId"] not in roster: continue          # coaches (e.g. a bench technical) are not on the floor
        pid = a["personId"]
        if pid not in seen: seen.append(pid)
        if a["actionType"] == "substitution" and pid not in subs: subs[pid] = (a["subType"], a["clock"] == t0)
    out = [p for p in seen if p not in subs or subs[p] == ("in", True) or (subs[p][0] == "out" and not subs[p][1])]
    if len(out) < 5 and per > 1:
        for p in closing_lineup(actions, per - 1, team, roster):
            if len(out) < 5 and p not in out and p not in subs: out.append(p)
    return out

def closing_lineup(actions, per, team, roster=None):
    on = list(period_starters(actions, per, team, roster))
    for a in actions:
        if a["period"] == per and a.get("teamId") == team and a["actionType"] == "substitution":
            if a["subType"] == "out" and a["personId"] in on: on.remove(a["personId"])
            elif a["subType"] == "in" and a["personId"] not in on: on.append(a["personId"])
    return on

# feed errors with one clear answer: game -> {actionNumber: (right personId, why)}
FEED_FIXES = {
    "0022600142": {519: (1631204, "substitution credited to Sasser: Washington was already off the floor")},
}

def feed_fixes(gid, d):
    if gid not in FEED_FIXES: return None
    f = f"{d}/pbp/live_{gid}.json"; raw = json.load(open(f)); why = []
    for a in raw["game"]["actions"]:
        fix = FEED_FIXES[gid].get(a["actionNumber"])
        if fix and a["personId"] != fix[0]: a["personId"] = fix[0]; why.append(fix[1])
    json.dump(raw, open(f, "w")); return "; ".join(why) or None

def clock_order(gid, d, tol=2, least=5):
    """late-logged plays: when a game has several events whose clock runs backwards, put each period back in clock order
    (ties keep the feed's order) and recount the running score. Returns a label, or None when the game is fine"""
    f = f"{d}/pbp/live_{gid}.json"; raw = json.load(open(f)); A = raw["game"]["actions"]
    low, bad = {}, 0
    for a in A:
        c = secs(a["clock"]); p = a["period"]
        if p in low and c > low[p] + tol: bad += 1
        low[p] = min(low.get(p, 1e9), c)
    if bad < least: return None
    edge = lambda a: 0 if a["actionType"] != "period" else -1 if a.get("subType") == "start" else 1
    idx = {id(a): i for i, a in enumerate(A)}
    A.sort(key=lambda a: (a["period"], 1 if edge(a) == 1 else 0, -secs(a["clock"]), idx[id(a)]))
    b = json.load(open(f"{d}/game_details/live_{gid}.json"))["game"]; home = b["homeTeam"]["teamId"]; sc = [0, 0]
    for a in A:
        if a.get("shotResult") == "Made": sc[0 if a.get("teamId") == home else 1] += {"3pt": 3, "2pt": 2, "freethrow": 1}.get(a["actionType"], 0)
        a["scoreHome"], a["scoreAway"] = str(sc[0]), str(sc[1])
    json.dump(raw, open(f, "w")); return f"{bad} late-logged plays put back in clock order"

def repair(gid, d, step, err):
    """apply the next repair; returns a short label, or None when nothing is left to try"""
    f = f"{d}/pbp/live_{gid}.json"; raw = json.load(open(f)); A = raw["game"]["actions"]
    if step == 0:
        A.sort(key=lambda a: a.get("orderNumber", 0)); label = "events sorted by NBA.com order number"
    elif step == 1:
        out, per = [], None                       # period start before any non-substitution event of its period
        for per in sorted({a["period"] for a in A}):
            P = [a for a in A if a["period"] == per]; st = [a for a in P if a["actionType"] == "period" and a.get("subType") == "start"]
            if not st: out += P; continue
            rest = [a for a in P if a is not st[0]]
            k = next((i for i, a in enumerate(rest) if a["actionType"] not in ("substitution", "period")), len(rest))
            out += rest[:k] + [st[0]] + rest[k:]
        raw["game"]["actions"] = out; label = "period start moved ahead of pre-tip events"
    else:
        m = re.search(r"Period: (\d+), TeamId: (\d+)", err)
        if not m: return None
        per, team = int(m.group(1)), int(m.group(2))
        bf = f"{d}/game_details/live_{gid}.json"; roster = None
        if os.path.exists(bf):
            b = json.load(open(bf))["game"]; roster = {p["personId"] for t in ("homeTeam", "awayTeam") for p in b[t]["players"]}
        st = period_starters(A, per, team, roster)
        if len(st) != 5: return None
        of = f"{d}/overrides/missing_period_starters.json"; os.makedirs(os.path.dirname(of), exist_ok=True)
        O = json.load(open(of)) if os.path.exists(of) else {}
        O.setdefault(gid, {}).setdefault(str(per), {})[str(team)] = st
        json.dump(O, open(of, "w")); return f"period {per} starters for team {team} set from substitution events"
    json.dump(raw, open(f, "w")); return label

def build_game(gid, d, web=True, fn=None):
    """returns (rows, repairs applied); raises the last error if the game can't be repaired. fn(client, gid) builds
    something else from the same parsed game (e.g. WOWY Viewer lineup stats) instead of possession rows"""
    from pbpstats.client import Client
    if web: download(gid, d)
    fixes, step, err = [x for x in (feed_fixes(gid, d), clock_order(gid, d)) if x], 0, None
    for attempt in range(10):
        try:
            client = Client({"dir": d, "Possessions": {"source": "file", "data_provider": "live"}})
            return (fn or game_rows)(client, gid), fixes
        except Exception as ex:
            err = repr(ex)
            starters_err = "InvalidNumberOfStarters" in err
            if starters_err and step < 2: step = 2
            lab = repair(gid, d, step, err)
            if lab is None: raise
            fixes.append(lab)
            if step < 2: step += 1
    raise RuntimeError(err)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--season", default="auto")
    ap.add_argument("--limit", type=int, default=400); a = ap.parse_args()
    gf = sorted(glob.glob(f"{a.dir}/*_rs_games.json"))[-1] if a.season == "auto" else f"{a.dir}/{a.season}_rs_games.json"
    season = os.path.basename(gf)[:7]
    games = [g[0] for g in json.load(open(gf))["games"]]
    pf = f"{a.dir}/v3/pp/pp_{season}.json.gz"; os.makedirs(os.path.dirname(pf), exist_ok=True)
    cur = json.load(gzip.open(pf, "rt")) if os.path.exists(pf) else {"season": season, "rows": [], "fails": {}}
    cur["fails"] = {k: v for k, v in cur.get("fails", {}).items() if k in set(games)}   # only games actually played
    have = {r[0] for r in cur["rows"]}
    todo = [g for g in games if g not in have][: a.limit]
    print(season, "games listed", len(games), "built", len(have), "to build", len(todo), flush=True)
    if todo:
        patch_pbpstats()
        fails = {}; cur.setdefault("repairs", {})
        for gid in todo:
            try:
                rows, fixes = build_game(gid, "/tmp/pbp")
                cur["rows"] += rows; cur["fails"].pop(gid, None)
                if fixes: cur["repairs"][gid] = fixes
            except Exception as ex: fails[gid] = repr(ex)[:200]
        cur["fails"].update(fails)
        with gzip.open(pf, "wt") as f: json.dump(cur, f, separators=(",", ":"))
        print("built", len(todo) - len(fails), "failed", len(fails), {k: v for k, v in list(fails.items())[:5]}, flush=True)
