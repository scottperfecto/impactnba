"""Add the current season's newly finished games to the v3.0 possession file, from NBA.com play-by-play (pbpstats).

  python3 scripts/v3/pbp_update.py --dir /tmp/out [--season auto] [--limit 200]

Reads the season's games list (<dir>/<season>_rs_games.json, kept by refresh.py), builds possessions for every
game not yet in <dir>/v3/pp/pp_<season>.json.gz, and rewrites that file. Games that fail are recorded and retried
on the next run. Row format: see v3.py.
"""
import sys, os, json, gzip, glob, time, re, argparse, collections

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

def secs(t):
    if isinstance(t, (int, float)): return float(t)
    m = re.match(r"PT(\d+)M([\d.]+)S", str(t)); return int(m.group(1)) * 60 + float(m.group(2)) if m else -1

def game_rows(client, gid):
    from pbpstats.resources.enhanced_pbp import FieldGoal, FreeThrow
    game = client.Game(gid); running = collections.defaultdict(int); out = []
    for p in game.possessions.items:
        ev = p.events; off = p.offense_team_id; lu = ev[0].lineup_ids
        defn = [t for t in lu if t != off][0]
        margin = running[off] - running[defn]; po = pd = 0; shots = []
        for e in ev:
            new = {t: max(running[t], e.score.get(t, 0)) for t in (off, defn)}
            po += new[off] - running[off]; pd += new[defn] - running[defn]; running.update(new)
            if isinstance(e, FieldGoal) and e.shot_value == 3: shots.append([e.player1_id, e.team_id, 3, int(e.is_made)])
            elif isinstance(e, FreeThrow): shots.append([e.player1_id, e.team_id, 1, int(e.is_made)])
        out.append([gid, ev[0].period, secs(p.start_time), off, defn, lu[off], lu[defn], margin, po, pd, shots])
    return out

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
        from pbpstats.client import Client
        client = Client({"dir": "/tmp/pbp", "Possessions": {"source": "web", "data_provider": "live"}})
        fails = {}
        for gid in todo:
            try: cur["rows"] += game_rows(client, gid); cur["fails"].pop(gid, None)
            except Exception as ex: fails[gid] = repr(ex)[:200]
            time.sleep(0.2)
        cur["fails"].update(fails)
        with gzip.open(pf, "wt") as f: json.dump(cur, f, separators=(",", ":"))
        print("built", len(todo) - len(fails), "failed", len(fails), {k: v for k, v in list(fails.items())[:5]}, flush=True)
