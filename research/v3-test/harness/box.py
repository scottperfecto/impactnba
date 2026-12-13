"""BPM-style box rating (same method as scripts/bpm_estimate.py) for any date range.
box_ratings(teams) where teams = {team: (player_rows, team_net100, pts_minus_opp)} -> {(team, id): rating}"""
LP = {'G': 2.0, 'F': 4.0, 'C': 5.0}
C = {'PTS': (0.860, 0.860), 'FG3M': (0.389, 0.389), 'AST': (0.580, 1.034), 'TOV': (-0.964, -0.964), 'ORB': (0.613, 0.181),
     'DRB': (0.116, 0.181), 'STL': (1.369, 1.008), 'BLK': (1.327, 0.703), 'PF': (-0.367, -0.367)}
lerp = lambda a, b, x: a + (b - a) * (x - 1) / 4
tsa = lambda r: r['FGA'] + 0.44 * r['FTA']

def shift3(rows, key):
    for _ in range(100):
        d = 3 - sum(r[key] * r['min'] for r in rows) / sum(r['min'] for r in rows)
        if abs(d) < 1e-5: break
        for r in rows: r[key] = min(5, max(1, r[key] + d))

def box_ratings(teams, listed):
    T2 = {}
    for tm, (raw_rows, net, margin) in teams.items():
        rows = []
        for x in raw_rows:
            g = lambda k: x.get(k, 0) or 0
            if g('Minutes') <= 0: continue
            rows.append(dict(id=str(x['EntityId']), min=g('Minutes'), gp=g('GamesPlayed'), poss=(g('OffPoss') + g('DefPoss')) / 2,
                             PTS=g('Points'), FG3M=g('FG3M'), AST=g('Assists'), TOV=g('Turnovers'), ORB=g('OffRebounds'), DRB=g('DefRebounds'),
                             STL=g('Steals'), BLK=g('Blocks'), PF=g('Fouls'), FGA=g('FG2A') + g('FG3A'), FTA=g('FTA')))
        if rows: T2[tm] = (rows, net, margin)
    lg_ppa = sum(r['PTS'] for t in T2.values() for r in t[0]) / sum(tsa(r) for t in T2.values() for r in t[0])
    out = {}
    for tm, (rows, net, margin) in T2.items():
        games = max(r['gp'] for r in rows) or 1
        rating = net + 0.35 / 2 * 0.45 * margin / games
        S = lambda k: sum(r[k] for r in rows)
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
            r['PTS'] = r['PTS'] + (lg_ppa - ppa) * tsa(r)
        shift3(rows, 'pos'); shift3(rows, 'role')
        for r in rows:
            k = 100 / r['poss'] if r['poss'] else 0
            raw = sum(lerp(a, b, r['pos']) * r[s] * k for s, (a, b) in C.items())
            fga = lerp(-0.560, -0.780, r['role']); raw += fga * r['FGA'] * k + 0.44 * fga * r['FTA'] * k
            if r['pos'] < 3: raw += -0.818 * (3 - r['pos']) / 2
            raw += (r['role'] - 3) * 2.774 / 2
            r['raw'] = raw
        adj = (rating - sum(r['raw'] * r['min'] / team_min for r in rows)) / 5
        for r in rows: out[(tm, r['id'])] = (r['raw'] + adj, r['min'])
    return out
