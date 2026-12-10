"""Possession-level data for one regular season from NBA.com play-by-play (pbpstats library, live provider).
One row per possession:
 [game_id, period, secs_left_in_period_at_start, off_team, def_team, off_lineup, def_lineup, off_margin_at_start,
  pts_off, pts_def, shots]   shots = [[player_id, team_id, kind, made], ...] for every 3PA (kind 3) and FTA (kind 1)
pts_* = points scored during the possession, counted from the running score (scores never go down)."""
import sys, json, gzip, time, collections, re
from pbpstats.client import Client
from pbpstats.resources.enhanced_pbp import FieldGoal, FreeThrow
from pbpstats.resources.enhanced_pbp.live.enhanced_pbp_item import LiveEnhancedPbpItem
# 2026-27 NBA.com feeds omit personId on events with no player (earlier seasons sent 0); restore that default
LiveEnhancedPbpItem.player1_id = 0
# 2026-27 feeds also drop shotActionNumber on some rebounds, so pbpstats cannot link the rebound to its missed
# shot (and then crashes on a misnamed exception). Fall back to the nearest earlier missed field goal or free throw.
from pbpstats.resources.enhanced_pbp.live.rebound import LiveRebound
from pbpstats.resources.enhanced_pbp import FieldGoal, FreeThrow
def _missed_shot(self):
    target = getattr(self, "shot_action_number", None)
    ev = self.previous_event
    while ev is not None and target:
        if ev.event_num == target:
            return ev
        ev = ev.previous_event
    ev = self.previous_event
    while ev is not None:
        if isinstance(ev, (FieldGoal, FreeThrow)) and not ev.is_made:
            return ev
        ev = ev.previous_event
    raise ValueError(f"rebound {self.event_num}: no earlier missed shot")
LiveRebound.missed_shot = property(_missed_shot)

season = sys.argv[1]; yy = season[2:4]
last_game = int(sys.argv[2]) if len(sys.argv) > 2 else 1230
client = Client({"dir": "/tmp/pbp", "Possessions": {"source": "web", "data_provider": "live"}})
def secs(t):
    if isinstance(t, (int, float)): return float(t)
    m = re.match(r"PT(\d+)M([\d.]+)S", str(t)); return int(m.group(1)) * 60 + float(m.group(2)) if m else -1
rows, fails, ok = [], {}, 0
for n in range(1, last_game + 1):
    gid = f"002{yy}{n:05d}"
    try:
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
        rows += out; ok += 1
    except Exception as ex:
        fails[gid] = repr(ex)[:200]
    time.sleep(0.1)
with gzip.open(f"probe/pp_{season}.json.gz", "wt") as f:
    json.dump({"season": season, "ok": ok, "fails": fails, "rows": rows}, f)
print(season, "games ok", ok, "failed", len(fails), "possessions", len(rows))
