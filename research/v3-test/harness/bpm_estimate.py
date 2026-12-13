"""BPM-style box-score rating for impactnba.com (an estimate, not Basketball-Reference's BPM).

Follows Daniel Myers' published BPM 2.0 method (basketball-reference.com/about/bpm2.html):
estimated position and offensive role, position/role-interpolated per-100 regression, then a team
adjustment so a team's minutes-weighted ratings sum to its rating. Where the page describes a step
only in words, we use the plainest reading:
  - Points are shifted so each team's points per adjusted shot attempt (FGA + 0.44*FTA) matches the
    league average.
  - Team rating = raw net rating per 100 + 0.35/2 * estimated average lead, with average lead
    estimated as 0.45 * point margin per game. No strength-of-schedule adjustment.
Inputs: pbpstats get-totals Type=Player per team (pt/<teamid>.json), positions.json, season lineup file.
Usage: python3 bpm_estimate.py <player_dir> <positions.json> <season.json> <out.json>
"""
import json, glob, sys, os
pdir, posf, seasonf, outf = sys.argv[1:5]
listed = json.load(open(posf)); season = json.load(open(seasonf))
LP = {'G': 2.0, 'F': 4.0, 'C': 5.0}
C = {'PTS': (0.860, 0.860), 'FG3M': (0.389, 0.389), 'AST': (0.580, 1.034), 'TOV': (-0.964, -0.964), 'ORB': (0.613, 0.181),
     'DRB': (0.116, 0.181), 'STL': (1.369, 1.008), 'BLK': (1.327, 0.703), 'PF': (-0.367, -0.367)}
lerp = lambda a, b, x: a + (b - a) * (x - 1) / 4
def team_rating(t):
    op = sum(r[1] for r in t['all']); dp = sum(r[2] for r in t['all']); pts = sum(r[3] for r in t['all']); opp = sum(r[4] for r in t['all'])
    games = max(p[1] for p in t['players'].values())
    lead = 0.45 * (pts - opp) / games
    return 100 * pts / op - 100 * opp / dp + 0.35 / 2 * lead
rating = {t['abbr']: team_rating(t) for t in season['teams']}
def shift3(rows, key):
    for _ in range(100):
        d = 3 - sum(r[key] * r['min'] for r in rows) / sum(r['min'] for r in rows)
        if abs(d) < 1e-5: break
        for r in rows: r[key] = min(5, max(1, r[key] + d))
teams = []
for f in glob.glob(os.path.join(pdir, '*.json')):
    rows = []
    for x in json.load(open(f)):
        g = lambda k: x.get(k, 0) or 0
        if g('Minutes') <= 0: continue
        rows.append(dict(id=str(x['EntityId']), n=x['Name'], t=x['TeamAbbreviation'], min=g('Minutes'), poss=(g('OffPoss') + g('DefPoss')) / 2,
                         PTS=g('Points'), FG3M=g('FG3M'), AST=g('Assists'), TOV=g('Turnovers'), ORB=g('OffRebounds'), DRB=g('DefRebounds'),
                         STL=g('Steals'), BLK=g('Blocks'), PF=g('Fouls'), FGA=g('FG2A') + g('FG3A'), FTA=g('FTA')))
    if rows: teams.append(rows)
tsa = lambda r: r['FGA'] + 0.44 * r['FTA']
lg_ppa = sum(r['PTS'] for t in teams for r in t) / sum(tsa(r) for t in teams for r in t)
out = []
for rows in teams:
    tm = rows[0]['t']; S = lambda k: sum(r[k] for r in rows)
    T = {k: S(k) for k in ['PTS', 'AST', 'ORB', 'DRB', 'STL', 'BLK', 'PF', 'min']}; T['TRB'] = T['ORB'] + T['DRB']
    team_tsa = sum(tsa(r) for r in rows); ppa = T['PTS'] / team_tsa; thr = ppa - 0.33
    T['THR'] = T['PTS'] - thr * team_tsa; team_min = T['min'] / 5
    for r in rows:
        share = r['min'] / team_min
        pct = lambda s, ts: (s / ts) / share if ts and share else 0
        p = 2.130 + 8.668 * pct(r['ORB'] + r['DRB'], T['TRB']) - 2.486 * pct(r['STL'], T['STL']) + 0.992 * pct(r['PF'], T['PF']) \
            - 3.536 * pct(r['AST'], T['AST']) + 1.667 * pct(r['BLK'], T['BLK'])
        r['pos'] = min(5, max(1, (p * r['min'] + LP.get(listed.get(r['id'], 'F'), 4.0) * 50) / (r['min'] + 50)))
        ro = 6.00 - 6.642 * pct(r['AST'], T['AST']) - 8.544 * pct(r['PTS'] - thr * tsa(r), T['THR'])
        r['role'] = min(5, max(1, (ro * r['min'] + 4.0 * 50) / (r['min'] + 50)))
        r['PTS'] = r['PTS'] + (lg_ppa - ppa) * tsa(r)  # team shooting context
    shift3(rows, 'pos'); shift3(rows, 'role')
    for r in rows:
        k = 100 / r['poss'] if r['poss'] else 0
        raw = sum(lerp(a, b, r['pos']) * r[s] * k for s, (a, b) in C.items())
        fga = lerp(-0.560, -0.780, r['role']); raw += fga * r['FGA'] * k + 0.44 * fga * r['FTA'] * k
        if r['pos'] < 3: raw += -0.818 * (3 - r['pos']) / 2
        raw += (r['role'] - 3) * 2.774 / 2
        r['raw'] = raw
    adj = (rating[tm] - sum(r['raw'] * r['min'] / team_min for r in rows)) / 5
    for r in rows: out.append([r['id'], r['n'], tm, round(r['min']), round(r['raw'] + adj, 1)])
json.dump(out, open(outf, 'w'), ensure_ascii=False)
top = sorted([o for o in out if o[3] >= 1500], key=lambda o: -o[4])
print(len(out), 'players; league pts/TSA', round(lg_ppa, 3)); print(top[:8]); print(top[-4:])
