/* Time Splits: how a team did with any group of players in one stretch of games, next to another stretch. Purely descriptive.
   Used by /spurs; built to drop into the WOWY Viewer as a tab later, like combos.js. Needs snap.js for images.

   const t = PERIODS.mount(root, { thin, garbage, title(), sub(), changed(), onGarbage(on), track })
     thin: fade numbers from fewer possessions than this;  garbage: show an "Exclude garbage time" box here, which calls onGarbage;  title() / sub(): first words and subtitle of snapshots
   t.draw(D, T, ng)  D: one view from buildTeam (teamdata.js), with D.order; T: the state below, changed in place; ng: garbage time out
   PERIODS.defaults(D) -> state { rp, rkind, ctx: {on, off, any}, who, adj, stats, A, B }
     rp: up to 4 players down the side; ctx: the minutes every row is limited to (on / off the floor, any or all of them)
     who: "team" or a player index (his own numbers in each row); A, B: { k: "season" | "last" | "games" | "dates", n, from, to }
   PERIODS.line / gamesOf / STATS: the math, with no page code, so it can be checked in Node. */
const PERIODS = (() => {
  const zero = n => new Array(n).fill(0), add = (a, b) => { for (let i = 0; i < b.length; i++) a[i] += b[i]; return a; };
  const div = (a, b) => b ? a / b : null;
  const TK = "pts fga fta tov oreb orebch dreb drebch offp defp sec".split(" "), OK = "pts fga fta tov".split(" ");
  const XK = "astd pfd rim_a rim_m paint_a paint_m mid_a mid_m corner3_a corner3_m above3_a above3_m".split(" ");
  const JK = "offp defp pf pa".split(" "), PK = "pts fga fgm fg3a fg3m fta ftm ast tov stl blk oreb dreb pf".split(" ");
  const QK = "sA sM sX sXe sP s3A s3M s3X sD sT sO sH sE dA dM dX dXe dP".split(" ");   // NBA shot quality (teamdata.js)
  const obj = (keys, v) => Object.fromEntries(keys.map((k, i) => [k, v[i]]));
  const pass = (r, ids) => (!r.on.length || (r.any ? r.on.some(p => ids.includes(p)) : r.on.every(p => ids.includes(p)))) && !r.off.some(p => ids.includes(p));

  // Everything over the lineup entries in the games of the Set gs that pass test(ids); with p, only entries with p on the floor.
  // T: team counts, O: opponent counts, J: IMPACT-adjusted possessions and points, B: the team's box (its players' rows added up),
  // P: p's own row; TX, OX, PX: shot detail (zones, assisted makes, fouls drawn) for the team, the opponent and p;
  // TQ, OQ, PQ: NBA shot quality counts for the team (its players added up), the opponent and p
  function line(D, gs, test, p) {
    const t = zero(11), o = zero(4), j = zero(4), b = zero(14), r = zero(14), tx = zero(12), ox = zero(12), px = zero(12), tq = zero(18), oq = zero(18), pq = zero(18); let n = 0;
    for (const [g, ids, a, c, rows, adj, xs, qs] of D.ents) {
      if (!gs.has(g) || !test(ids)) continue;
      const k = p == null ? -1 : ids.indexOf(p); if (p != null && k < 0) continue;
      add(t, a); add(o, c); if (adj) add(j, adj); for (const row of rows) add(b, row); if (k >= 0) add(r, rows[k]);
      if (xs) { add(ox, xs[0]); for (let i = 1; i < xs.length; i++) add(tx, xs[i]); if (k >= 0) add(px, xs[k + 1]); }
      if (qs) { add(oq, qs[0]); for (let i = 1; i < qs.length; i++) add(tq, qs[i]); if (k >= 0) add(pq, qs[k + 1]); } n++;
    }
    const T = obj(TK, t);
    return { n, T, O: obj(OK, o), J: obj(JK, j), B: obj(PK, b), P: p == null ? null : obj(PK, r), TX: obj(XK, tx), OX: obj(XK, ox), PX: p == null ? null : obj(XK, px), TQ: obj(QK, tq), OQ: obj(QK, oq), PQ: p == null ? null : obj(QK, pq), min: T.sec / 60, poss: (T.offp + T.defp) / 2 };
  }

  // [key, column label, long label, group, kind, f(line, adjusted), lower is better]
  // kind: min / poss = whole numbers, no shift;  rtg = per 100 possessions;  pct = share, shown x100, shift in percentage points;
  //       r100 = per 100 possessions (player counts)
  const rt = (L, a, side) => a ? div(100 * L.J[side === "o" ? "pf" : "pa"], L.J[side === "o" ? "offp" : "defp"]) : div(100 * (side === "o" ? L.T.pts : L.O.pts), L.T[side === "o" ? "offp" : "defp"]);
  const plays = x => x.fga + .44 * x.fta + x.tov;
  // NBA shot quality columns (raw; NBA.com's shot model via the postgame Blueprint reports, 2026-27 on; about 6% of shots aren't graded)
  // pre: key prefix; K: TQ / OQ / PQ; grp: group; who: first word of the long labels. Opponent numbers: lower is better
  function sqStats(pre, K, grp, who) {
    const inv = K === "OQ" ? 1 : 0, q = L => L[K], e = x => x.sA ? (x.sM + .5 * x.s3M) / x.sA : null;
    return [
      [pre + "qa", "Graded FGA", `${who} shots the NBA's shot model graded`, grp, "poss", L => q(L).sA],
      [pre + "qx", "xeFG%", `${who} expected eFG% (NBA shot model; 3s count 1.5)`, grp, "pct", L => div(q(L).sXe, q(L).sA), inv],
      [pre + "qe", "eFG% (graded)", `${who} eFG% on the graded shots`, grp, "pct", L => e(q(L)), inv],
      [pre + "qm", "Shot making", `${who} shot making: eFG% minus expected eFG%`, grp, "pct", L => q(L).sA ? e(q(L)) - q(L).sXe / q(L).sA : null, inv],
      [pre + "qx3", "x3P%", `${who} expected 3P%`, grp, "pct", L => div(q(L).s3X, q(L).s3A), inv],
      [pre + "qm3", "3P making", `${who} 3P% minus expected 3P%`, grp, "pct", L => q(L).s3A ? (q(L).s3M - q(L).s3X) / q(L).s3A : null, inv],
      [pre + "qx2", "x2P%", `${who} expected 2P%`, grp, "pct", L => div(q(L).sX - q(L).s3X, q(L).sA - q(L).s3A), inv],
      [pre + "qm2", "2P making", `${who} 2P% minus expected 2P%`, grp, "pct", L => q(L).sA - q(L).s3A ? (q(L).sM - q(L).s3M - q(L).sX + q(L).s3X) / (q(L).sA - q(L).s3A) : null, inv],
      [pre + "qd", "Def dist (ft)", `${who} average closest-defender distance, in feet`, grp, "ft", L => q(L).sA ? q(L).sD / q(L).sA / 12 : null, inv ? 0 : 0],
      [pre + "qt", "Tight freq", `${who} share of graded shots with the defender under 4 ft`, grp, "pct", L => div(q(L).sT, q(L).sA)],
      [pre + "qo", "Open freq", `${who} share of graded shots with the defender 6 ft or more away`, grp, "pct", L => div(q(L).sO, q(L).sA)],
      [pre + "qh", "Hard freq", `${who} share of graded shots that were hard (expected eFG under 45%)`, grp, "pct", L => div(q(L).sH, q(L).sA)],
      [pre + "qv", "Average freq", `${who} share of graded shots that were average (expected eFG 45% to 65%)`, grp, "pct", L => q(L).sA ? (q(L).sA - q(L).sH - q(L).sE) / q(L).sA : null],
      [pre + "qy", "Easy freq", `${who} share of graded shots that were easy (expected eFG 65% or more)`, grp, "pct", L => div(q(L).sE, q(L).sA)],
    ];
  }
  const STATS = [
    ["min", "MIN", "Minutes", "Ratings", "min", L => L.min],
    ["poss", "POSS", "Possessions (average of offense and defense)", "Ratings", "poss", L => L.poss],
    ["ortg", "ORTG", "Offensive rating: points per 100 possessions", "Ratings", "rtg", (L, a) => rt(L, a, "o")],
    ["drtg", "DRTG", "Defensive rating: points allowed per 100 possessions", "Ratings", "rtg", (L, a) => rt(L, a, "d"), 1],
    ["net", "NETRTG", "Net rating", "Ratings", "rtg", (L, a) => { const o = rt(L, a, "o"), d = rt(L, a, "d"); return o == null || d == null ? null : o - d; }],
    ["efg", "eFG%", "Effective field goal %", "Team offense", "pct", L => div(L.B.fgm + .5 * L.B.fg3m, L.B.fga)],
    ["ts", "TS%", "True shooting %", "Team offense", "pct", L => div(L.T.pts / 2, L.T.fga + .44 * L.T.fta)],
    ["tov", "TOV%", "Turnovers per possession", "Team offense", "pct", L => div(L.T.tov, L.T.offp), 1],
    ["orb", "ORB%", "Offensive rebound %", "Team offense", "pct", L => div(L.T.oreb, L.T.orebch)],
    ["ftr", "FT rate", "Free throws per field goal attempt", "Team offense", "pct", L => div(L.T.fta, L.T.fga)],
    ["3par", "3PA freq", "Share of shots that are 3s", "Team offense", "pct", L => div(L.B.fg3a, L.B.fga)],
    ["3p", "3P%", "3-point %", "Team offense", "pct", L => div(L.B.fg3m, L.B.fg3a)],
    ["astp", "AST%", "Share of made shots assisted", "Team offense", "pct", L => div(L.B.ast, L.B.fgm)],
    ["dts", "OPP TS%", "Opponent true shooting %", "Team defense", "pct", L => div(L.O.pts / 2, L.O.fga + .44 * L.O.fta), 1],
    ["dtov", "OPP TOV%", "Opponent turnovers per possession (forced)", "Team defense", "pct", L => div(L.O.tov, L.T.defp)],
    ["dorb", "OPP ORB%", "Opponent offensive rebound %", "Team defense", "pct", L => L.T.drebch ? 1 - L.T.dreb / L.T.drebch : null, 1],
    ["dftr", "OPP FT rate", "Opponent free throws per field goal attempt", "Team defense", "pct", L => div(L.O.fta, L.O.fga), 1],
    ["stl", "STL/100", "Team steals per 100 opponent possessions", "Team defense", "r100", L => div(100 * L.B.stl, L.T.defp)],
    ["blk", "BLK/100", "Team blocks per 100 opponent possessions", "Team defense", "r100", L => div(100 * L.B.blk, L.T.defp)],
    ["t_rim_f", "Rim freq", "Team Rim frequency (share of shots)", "Team shot diet", "pct", L => div(L.TX.rim_a, L.TX.rim_a + L.TX.paint_a + L.TX.mid_a + L.TX.corner3_a + L.TX.above3_a)],
    ["t_paint_f", "Paint freq", "Team Paint frequency (share of shots)", "Team shot diet", "pct", L => div(L.TX.paint_a, L.TX.rim_a + L.TX.paint_a + L.TX.mid_a + L.TX.corner3_a + L.TX.above3_a)],
    ["t_mid_f", "Mid-range freq", "Team Mid-range frequency (share of shots)", "Team shot diet", "pct", L => div(L.TX.mid_a, L.TX.rim_a + L.TX.paint_a + L.TX.mid_a + L.TX.corner3_a + L.TX.above3_a)],
    ["t_corner3_f", "Corner 3 freq", "Team Corner 3 frequency (share of shots)", "Team shot diet", "pct", L => div(L.TX.corner3_a, L.TX.rim_a + L.TX.paint_a + L.TX.mid_a + L.TX.corner3_a + L.TX.above3_a)],
    ["t_above3_f", "Above-break 3 freq", "Team Above-break 3 frequency (share of shots)", "Team shot diet", "pct", L => div(L.TX.above3_a, L.TX.rim_a + L.TX.paint_a + L.TX.mid_a + L.TX.corner3_a + L.TX.above3_a)],
    ["t_rim_p", "Rim FG%", "Team FG% Rim", "Team shot diet", "pct", L => div(L.TX.rim_m, L.TX.rim_a)],
    ["t_paint_p", "Paint FG%", "Team FG% Paint", "Team shot diet", "pct", L => div(L.TX.paint_m, L.TX.paint_a)],
    ["t_mid_p", "Mid-range FG%", "Team FG% Mid-range", "Team shot diet", "pct", L => div(L.TX.mid_m, L.TX.mid_a)],
    ["t_corner3_p", "Corner 3 FG%", "Team FG% Corner 3", "Team shot diet", "pct", L => div(L.TX.corner3_m, L.TX.corner3_a)],
    ["t_above3_p", "Above-break 3 FG%", "Team FG% Above-break 3", "Team shot diet", "pct", L => div(L.TX.above3_m, L.TX.above3_a)],
    ["t_pfd", "Fouls drawn/100", "Team fouls drawn per 100 possessions", "Team shot diet", "r100", L => div(100 * L.TX.pfd, L.T.offp)],
    ["o_rim_f", "Rim freq", "Opponent Rim frequency (share of shots)", "Opponent shot diet", "pct", L => div(L.OX.rim_a, L.OX.rim_a + L.OX.paint_a + L.OX.mid_a + L.OX.corner3_a + L.OX.above3_a)],
    ["o_paint_f", "Paint freq", "Opponent Paint frequency (share of shots)", "Opponent shot diet", "pct", L => div(L.OX.paint_a, L.OX.rim_a + L.OX.paint_a + L.OX.mid_a + L.OX.corner3_a + L.OX.above3_a)],
    ["o_mid_f", "Mid-range freq", "Opponent Mid-range frequency (share of shots)", "Opponent shot diet", "pct", L => div(L.OX.mid_a, L.OX.rim_a + L.OX.paint_a + L.OX.mid_a + L.OX.corner3_a + L.OX.above3_a)],
    ["o_corner3_f", "Corner 3 freq", "Opponent Corner 3 frequency (share of shots)", "Opponent shot diet", "pct", L => div(L.OX.corner3_a, L.OX.rim_a + L.OX.paint_a + L.OX.mid_a + L.OX.corner3_a + L.OX.above3_a)],
    ["o_above3_f", "Above-break 3 freq", "Opponent Above-break 3 frequency (share of shots)", "Opponent shot diet", "pct", L => div(L.OX.above3_a, L.OX.rim_a + L.OX.paint_a + L.OX.mid_a + L.OX.corner3_a + L.OX.above3_a)],
    ["o_rim_p", "Rim FG%", "Opponent FG% Rim", "Opponent shot diet", "pct", L => div(L.OX.rim_m, L.OX.rim_a), 1],
    ["o_paint_p", "Paint FG%", "Opponent FG% Paint", "Opponent shot diet", "pct", L => div(L.OX.paint_m, L.OX.paint_a), 1],
    ["o_mid_p", "Mid-range FG%", "Opponent FG% Mid-range", "Opponent shot diet", "pct", L => div(L.OX.mid_m, L.OX.mid_a), 1],
    ["o_corner3_p", "Corner 3 FG%", "Opponent FG% Corner 3", "Opponent shot diet", "pct", L => div(L.OX.corner3_m, L.OX.corner3_a), 1],
    ["o_above3_p", "Above-break 3 FG%", "Opponent FG% Above-break 3", "Opponent shot diet", "pct", L => div(L.OX.above3_m, L.OX.above3_a), 1],
    ["pf", "PF/100", "Team fouls per 100 opponent possessions", "Team defense", "r100", L => div(100 * L.B.pf, L.T.defp), 1],
    ["p_pts", "PTS/100", "His points per 100 team possessions", "Player", "r100", L => div(100 * L.P.pts, L.T.offp)],
    ["p_usg", "USG%", "Share of the team's plays he used (FGA + 0.44 FTA + TOV)", "Player", "pct", L => div(plays(L.P), plays(L.T))],
    ["p_ts", "TS%", "His true shooting %", "Player", "pct", L => div(L.P.pts / 2, L.P.fga + .44 * L.P.fta)],
    ["p_efg", "eFG%", "His effective field goal %", "Player", "pct", L => div(L.P.fgm + .5 * L.P.fg3m, L.P.fga)],
    ["p_3par", "3PA freq", "Share of his shots that are 3s", "Player", "pct", L => div(L.P.fg3a, L.P.fga)],
    ["p_3p", "3P%", "His 3-point %", "Player", "pct", L => div(L.P.fg3m, L.P.fg3a)],
    ["p_ftr", "FT rate", "His free throws per field goal attempt", "Player", "pct", L => div(L.P.fta, L.P.fga)],
    ["p_ft", "FT%", "His free-throw %", "Player", "pct", L => div(L.P.ftm, L.P.fta)],
    ["p_ast", "AST/100", "His assists per 100 team possessions", "Player", "r100", L => div(100 * L.P.ast, L.T.offp)],
    ["p_tov", "TOV/100", "His turnovers per 100 team possessions", "Player", "r100", L => div(100 * L.P.tov, L.T.offp), 1],
    ["p_tovp", "TOV% of plays", "His turnovers as a share of his plays", "Player", "pct", L => div(L.P.tov, plays(L.P)), 1],
    ["p_orb", "ORB%", "His offensive rebound %", "Player", "pct", L => div(L.P.oreb, L.T.orebch)],
    ["p_drb", "DRB%", "His defensive rebound %", "Player", "pct", L => div(L.P.dreb, L.T.drebch)],
    ["p_stl", "STL/100", "His steals per 100 opponent possessions", "Player", "r100", L => div(100 * L.P.stl, L.T.defp)],
    ["p_blk", "BLK/100", "His blocks per 100 opponent possessions", "Player", "r100", L => div(100 * L.P.blk, L.T.defp)],
    ["p_pf", "PF/100", "His fouls per 100 opponent possessions", "Player", "r100", L => div(100 * L.P.pf, L.T.defp), 1],
    ["p_fga", "FGA/100", "His shot attempts per 100 team possessions", "Player", "r100", L => div(100 * L.P.fga, L.T.offp)],
    ["p_fg3a", "3PA/100", "His 3-point attempts per 100 team possessions", "Player", "r100", L => div(100 * L.P.fg3a, L.T.offp)],
    ["p_fta", "FTA/100", "His free-throw attempts per 100 team possessions", "Player", "r100", L => div(100 * L.P.fta, L.T.offp)],
    ["p_pfd", "Fouls drawn/100", "Fouls he drew per 100 team possessions", "Player", "r100", L => div(100 * L.PX.pfd, L.T.offp)],
    ["p_astd", "Assisted freq", "Share of his made shots that were assisted", "Player", "pct", L => div(L.PX.astd, L.P.fgm)],
    ["p_oreb", "OREB/100", "His offensive rebounds per 100 team possessions", "Player", "r100", L => div(100 * L.P.oreb, L.T.offp)],
    ["p_dreb", "DREB/100", "His defensive rebounds per 100 opponent possessions", "Player", "r100", L => div(100 * L.P.dreb, L.T.defp)],
    ["p_rim_f", "Rim freq", "His Rim frequency (share of shots)", "Player shot diet", "pct", L => div(L.PX.rim_a, L.PX.rim_a + L.PX.paint_a + L.PX.mid_a + L.PX.corner3_a + L.PX.above3_a)],
    ["p_paint_f", "Paint freq", "His Paint frequency (share of shots)", "Player shot diet", "pct", L => div(L.PX.paint_a, L.PX.rim_a + L.PX.paint_a + L.PX.mid_a + L.PX.corner3_a + L.PX.above3_a)],
    ["p_mid_f", "Mid-range freq", "His Mid-range frequency (share of shots)", "Player shot diet", "pct", L => div(L.PX.mid_a, L.PX.rim_a + L.PX.paint_a + L.PX.mid_a + L.PX.corner3_a + L.PX.above3_a)],
    ["p_corner3_f", "Corner 3 freq", "His Corner 3 frequency (share of shots)", "Player shot diet", "pct", L => div(L.PX.corner3_a, L.PX.rim_a + L.PX.paint_a + L.PX.mid_a + L.PX.corner3_a + L.PX.above3_a)],
    ["p_above3_f", "Above-break 3 freq", "His Above-break 3 frequency (share of shots)", "Player shot diet", "pct", L => div(L.PX.above3_a, L.PX.rim_a + L.PX.paint_a + L.PX.mid_a + L.PX.corner3_a + L.PX.above3_a)],
    ["p_rim_p", "Rim FG%", "His FG% Rim", "Player shot diet", "pct", L => div(L.PX.rim_m, L.PX.rim_a)],
    ["p_paint_p", "Paint FG%", "His FG% Paint", "Player shot diet", "pct", L => div(L.PX.paint_m, L.PX.paint_a)],
    ["p_mid_p", "Mid-range FG%", "His FG% Mid-range", "Player shot diet", "pct", L => div(L.PX.mid_m, L.PX.mid_a)],
    ["p_corner3_p", "Corner 3 FG%", "His FG% Corner 3", "Player shot diet", "pct", L => div(L.PX.corner3_m, L.PX.corner3_a)],
    ["p_above3_p", "Above-break 3 FG%", "His FG% Above-break 3", "Player shot diet", "pct", L => div(L.PX.above3_m, L.PX.above3_a)],
    ...sqStats("t_", "TQ", "Team shot quality", "Team"), ...sqStats("o_", "OQ", "Opponent shot quality", "Opponent"), ...sqStats("p_", "PQ", "Player shot quality", "His"),
    ["p_qdA", "Shots defended", "Shots he defended as the closest defender (NBA shot model)", "Player shot quality", "poss", L => L.PQ.dA],
    ["p_qdx", "Def xeFG%", "Expected eFG% on the shots he defended", "Player shot quality", "pct", L => div(L.PQ.dXe, L.PQ.dA), 1],
    ["p_qde", "Def eFG%", "eFG% on the shots he defended", "Player shot quality", "pct", L => div(L.PQ.dP / 2, L.PQ.dA), 1],
    ["p_qdm", "Def making", "Shot making allowed on the shots he defended (eFG% minus expected)", "Player shot quality", "pct", L => L.PQ.dA ? (L.PQ.dP / 2 - L.PQ.dXe) / L.PQ.dA : null, 1],
  ].map(([k, h, long, grp, kind, f, inv]) => ({ k, h: grp === "Opponent shot diet" || grp === "Opponent shot quality" ? "OPP " + h : h, long, grp, kind, f, inv: !!inv }));
  const BY = Object.fromEntries(STATS.map(s => [s.k, s]));
  const PRESETS = {
    "Ratings": ["min", "ortg", "drtg", "net"],
    "Four factors": ["min", "efg", "tov", "orb", "ftr", "dts", "dtov", "dorb", "dftr"],
    "Shooting": ["min", "efg", "ts", "3par", "3p", "ftr", "astp"],
    "Shot diet": ["min", "t_rim_f", "t_paint_f", "t_mid_f", "t_corner3_f", "t_above3_f", "t_rim_p", "t_paint_p", "t_mid_p", "t_corner3_p", "t_above3_p"],
    "Opponent shots": ["min", "o_rim_f", "o_paint_f", "o_mid_f", "o_corner3_f", "o_above3_f", "o_rim_p", "o_paint_p", "o_mid_p", "o_corner3_p", "o_above3_p"],
    "Player": ["min", "p_pts", "p_usg", "p_ts", "p_3par", "p_astd", "p_ast", "p_tov", "p_pfd"],
    "Shot quality": ["min", "t_qa", "t_qx", "t_qe", "t_qm", "t_qd", "t_qt", "t_qo", "o_qx", "o_qe", "o_qm"],
    "Shot difficulty": ["min", "t_qx3", "t_qm3", "t_qx2", "t_qm2", "t_qh", "t_qv", "t_qy", "o_qh", "o_qv", "o_qy"],
    "Player shot quality": ["min", "p_qa", "p_qx", "p_qe", "p_qm", "p_qx3", "p_qm3", "p_qd", "p_qt", "p_qo", "p_qdA", "p_qdx", "p_qdm"],
    "Player shots": ["min", "p_rim_f", "p_paint_f", "p_mid_f", "p_corner3_f", "p_above3_f", "p_rim_p", "p_paint_p", "p_mid_p", "p_corner3_p", "p_above3_p"],
  };

  // The games (indexes into D.games) in a period
  function gamesOf(D, P) {
    const N = D.games.length, all = D.games.map((_, i) => i), cl = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
    if (P.k === "last") { const n = cl(P.n || 10, 1, N); return all.slice(N - n); }
    if (P.k === "games") { let a = cl(P.from || 1, 1, N), b = cl(P.to || N, 1, N); if (a > b) [a, b] = [b, a]; return all.slice(a - 1, b); }
    if (P.k === "dates") { const a = P.from || D.games[0].d, b = P.to || D.games[N - 1].d; return all.filter(i => D.games[i].d >= a && D.games[i].d <= b); }
    return all;
  }
  const md = d => new Date(d + "T12:00").toLocaleDateString("en-US", { month: "short", day: "numeric" });
  function label(D, P, ix) {
    const N = D.games.length, n = ix.length, span = n ? `games ${ix[0] + 1}–${ix[n - 1] + 1} · ${md(D.games[ix[0]].d)} – ${md(D.games[ix[n - 1]].d)}` : "no games";
    const h = P.k === "last" ? (n === 1 ? "Last game" : `Last ${n} games`) : P.k === "games" ? (n ? `Games ${ix[0] + 1}–${ix[n - 1] + 1}` : "No games")
      : P.k === "dates" ? `${md(P.from || D.games[0].d)} – ${md(P.to || D.games[N - 1].d)}` : `Full season`;
    return { h, sub: n ? `${n} game${n > 1 ? "s" : ""} · ${span}` : "no games in this stretch" };
  }

  function defaults(D) {
    const id = q => D.players.findIndex(p => p.id === q), [fox, har, cas, wem] = ["1628368", "1642844", "1642264", "1641705"].map(id);
    const base = { rkind: "both", who: "team", adj: false, stats: PRESETS.Ratings.slice(), A: { k: "season" }, B: { k: "last", n: 10 } };
    if (D.team === "SAS" && [fox, har, cas, wem].every(p => p >= 0)) return { ...base, rp: [fox, har, cas], ctx: { on: [wem], off: [], any: true } };
    return { ...base, rp: D.order.slice(0, 3), ctx: { on: [], off: [], any: true } };
  }

  // ---------- page ----------
  const STYLE = `
.tpx .tp-panel{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-top:14px;display:grid;gap:14px}
.tpx .tp-row{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center}.tpx .tp-sp{justify-content:space-between}
.tpx .tp-lab{font-size:13px;font-weight:600;color:var(--mut)}.tpx .tp-mut{color:var(--mut);font-size:14px;margin:0}
.tpx .tp-chips{display:flex;flex-wrap:wrap;gap:6px}
.tpx .tp-chip{border:1px solid var(--line);border-radius:999px;padding:6px 12px;background:var(--bg);color:var(--ink);font:500 14px Inter,sans-serif;cursor:pointer;min-height:38px}
.tpx .tp-chip.on,.tpx .tp-chip[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}.tpx .tp-chip.off{border-color:var(--neg);color:var(--neg);text-decoration:line-through}
.tpx .tp-per{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr));gap:14px}
.tpx .tp-card{display:grid;gap:10px;align-content:start;border:1px solid var(--line);border-radius:10px;padding:12px}.tpx .tp-card strong{font-size:15px}
.tpx .tp-card input[type=range]{width:min(240px,55vw);min-height:44px;accent-color:var(--pos)}.tpx .tp-card input[type=date]{min-height:44px;border:1px solid var(--line);border-radius:8px;background:var(--card);padding:0 8px;color:var(--ink)}
.tpx select{width:auto;min-height:44px}.tpx h2{font:700 20px/1.15 "Space Grotesk",sans-serif;margin:0}.tpx section{margin-top:24px}.tpx section .tp-row{margin-bottom:8px}
.tpx .tp-grp{display:grid;gap:6px}.tpx details summary{cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center}
.tpx .tp-mini{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:6px;min-height:36px;padding:0 10px;font:500 13px Inter,sans-serif;cursor:pointer}.tpx .tp-mini:hover{background:var(--hi)}
.tpx .tp-snap{display:inline-flex;align-items:center;gap:8px}.tpx .tp-chk{display:inline-flex;align-items:center;gap:8px;min-height:44px;font-size:15px;cursor:pointer}.tpx .tp-chk input{width:20px;height:20px;min-height:0;accent-color:var(--pos)}
.tpx table th,.tpx table td{padding:8px 9px}.tpx table tr:hover td{background:none}.tpx table th small{display:block;font-weight:400;color:var(--mut);font-size:12px}
.tpx table td.l,.tpx table th.l{position:sticky;left:0;background:var(--card);z-index:1;font-weight:600;text-align:left}
.tpx table tr.g th{text-align:center;color:var(--ink);font-size:13px}.tpx table .b{border-left:2px solid var(--line)}.tpx table td.net{font-weight:600}
.tpx table td.thin{opacity:.45}.tpx table tr.sep td{border-top:2px solid var(--line)}
@media(max-width:700px){.tpx .seg button{padding:0 10px}}`;
  const CAM = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13.5" r="3.5"/></svg>';
  const esc = s => String(s).replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
  const f1 = x => (Math.round(x * 10) / 10).toFixed(1);
  const val = (s, x) => x == null || !isFinite(x) ? "–" : s.kind === "min" || s.kind === "poss" ? String(Math.round(x)) : s.kind === "pct" ? f1(100 * x) : s.k === "net" ? sgn(x) : f1(x);
  const sgn = x => x == null || !isFinite(x) ? "–" : (x > .049 ? "+" : "") + f1(x);
  const cls = (x, inv) => x == null || Math.abs(x) < .05 ? "" : (x > 0) !== !!inv ? "p" : "n";
  const clone = x => JSON.parse(JSON.stringify(x)), flip = (a, p) => a.includes(p) ? a.filter(x => x !== p) : [...a, p];

  function mount(root, opt) {
    if (!document.getElementById("tp-css")) { const s = document.createElement("style"); s.id = "tp-css"; s.textContent = STYLE; document.head.append(s); }
    root.classList.add("tpx");
    root.innerHTML = `<div class="tp-panel">
      <div><div class="tp-lab">Down the side: players to combine (up to 4)</div><div class="tp-chips" data-x="rp" style="margin:6px 0 10px"></div>
        <div class="tp-row"><div class="seg" data-x="kind"><button type="button" data-tpk="all">All minutes</button><button type="button" data-tpk="only">Only this combo</button><button type="button" data-tpk="both">Both</button></div><span class="tp-mut" data-x="kindn"></span></div></div>
      <div><div class="tp-row tp-sp" style="margin-bottom:6px"><div class="tp-lab">Only count minutes with: tap a player once for on the floor, twice for off, three times to clear</div><div class="seg" data-x="any"><button type="button" data-tpany="1">Any of them</button><button type="button" data-tpany="">All of them</button></div></div><div class="tp-chips" data-x="ctx"></div></div>
      <div class="tp-per" data-x="per"></div>
      <div class="tp-row"><label class="tp-lab">Stats of <select data-x="who"></select></label><div class="seg" role="group" aria-label="Ratings" data-x="adj"><button type="button" data-tpa="">Raw</button><button type="button" data-tpa="1">Adjusted</button></div>${opt.garbage ? `<label class="tp-chk"><input type="checkbox" data-x="ng">Exclude garbage time</label>` : ""}<span class="tp-mut" data-x="adjn"></span></div>
      <div class="tp-grp"><div class="tp-row"><span class="tp-lab">Columns</span><div class="tp-chips" data-x="pre"></div></div>
        <details data-x="pick"><summary>Pick your own columns <span class="tp-mut" style="margin-left:8px" data-x="pickn"></span></summary><div class="tp-grp" data-x="stats" style="margin-top:6px"></div></details></div>
    </div>
    <section><div class="tp-row tp-sp"><div><h2 data-x="h"></h2><p class="tp-mut" data-x="hs"></p></div><div class="tp-row"><button class="btn" type="button" data-tpx="copy">Copy table</button><button class="btn" type="button" data-tpx="csv">CSV</button><button class="btn tp-snap" type="button" data-tpx="snap">${CAM}<span>Snapshot</span></button><button class="btn" type="button" data-tpx="png">Save image</button></div></div>
      <div class="scroll"><table data-x="t"></table></div>
      <p class="tp-mut" data-x="foot" style="margin-top:10px;max-width:90ch"></p></section>
    <details style="margin-top:18px"><summary>How to read this table</summary><div class="tp-grp tp-mut" style="max-width:90ch">
      <p><b>This tab only describes what happened.</b> It adds up the minutes these players shared in each stretch of games and shows how the team did, side by side. Nothing is shrunk, and there are no "likely real" labels: those come from a test on single-teammate splits and haven't been checked for groups or stretches of games. A big shift here happened; it isn't a forecast.</p>
      <p><b>Down the side</b> are the players you're combining. "All" rows count every minute those players shared; "only" and "solo" rows leave out minutes with the others you picked. The last row ("Off", "Both Off" or "All Off") is every minute with none of them on the floor. <b>Total team</b> is every minute that passes the "only count minutes with" filter. <b>Shift</b> is the second stretch minus the first. Percentages shift in percentage points. For DRTG, TOV%, and the opponent columns, a negative shift is better (and shows in blue).</p>
      <p><b>Stats of</b> a player shows his own numbers in each row's minutes, and the team's numbers with him on the floor. Rows without him are blank. <b>Raw</b> ratings are points per 100 possessions exactly as they happened; <b>Adjusted</b> takes out shooting luck and accounts for the opposing lineups, as in Adj NetRtg. Only the ratings change with it.</p>
      <p><b>Shot diet</b> columns use the WOWY Viewer's zones (rim, paint outside the rim area, mid-range, corner 3, above-break 3); frequencies are shares of shots, and FG% is makes over attempts in that zone. Assisted frequency and fouls drawn use the WOWY Viewer's definitions too. Opponent shot diet is what the other team took and made in these minutes.</p></div></details>`;
    const X = k => root.querySelector(`[data-x="${k}"]`); let D, T, NG = false, ROWS = [], PER = [];
    const nm = p => esc(D.players[p].s), join = (a, w) => { a = a.map(nm); return a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + ` ${w} ` + a[a.length - 1]; };
    const ctxName = c => (c.on.length ? join(c.on, c.any ? "or" : "and") + " on" : "") + (c.off.length ? `${c.on.length ? ", " : ""}${join(c.off, "and")} off` : "") || "Everyone";
    const press = (box, attr, v) => box.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset[attr] === v));
    const cols = () => T.stats.map(k => BY[k]).filter(s => s && (T.who !== "team" || !s.grp.startsWith("Player")));
    function rows() {
      const r = T.rp, k = r.length, out = [["Total team", { on: [], off: [], any: true }]], sets = [];
      for (let m = 1; m < 1 << k; m++) sets.push(r.filter((_, i) => m >> i & 1));
      sets.sort((a, b) => (b.length === k) - (a.length === k) || a.length - b.length);
      const full = sets.shift(); if (!full) return out;
      out.push([k === 1 ? `All ${nm(full[0])}` : k === 2 ? `All ${full.map(nm).join("/")}` : `All ${k}`, { on: full, off: [], any: false }, 1]);
      if (T.rkind !== "only") for (const s of sets) out.push([`All ${s.map(nm).join("/")}`, { on: s, off: [], any: false }]);
      if (T.rkind !== "all") { let first = 1; for (const s of [...sets].sort((a, b) => b.length - a.length)) { out.push([s.length > 1 ? `${s.map(nm).join("/")} only` : `${nm(s[0])} solo`, { on: s, off: r.filter(p => !s.includes(p)), any: false }, first]); first = 0; } }
      out.push([k === 1 ? `${nm(r[0])} Off` : k === 2 ? "Both Off" : "All Off", { on: [], off: r, any: false }, 1]);
      return out;
    }
    function table() {
      const C = cols(), SH = C.filter(s => s.kind !== "min" && s.kind !== "poss"), who = T.who === "team" ? null : +T.who, A = T.adj;
      const sets = PER.map(p => new Set(p.ix)), hd = s => (A && s.kind === "rtg" ? "ADJ " : "") + (who != null && s.grp.startsWith("Player") ? D.players[who].s + " " : "") + s.h;
      let h = `<thead><tr class="g"><th class="l"></th>${PER.map(p => `<th colspan="${C.length}" class="b">${esc(p.lab.h)}<span hidden>: </span><small>${esc(p.lab.sub)}</small></th>`).join("")}${SH.length ? `<th colspan="${SH.length}" class="b">Shift<span hidden>, </span><small>second minus first</small></th>` : ""}</tr>`
        + `<tr><th class="l"></th>${PER.map(() => C.map((s, i) => `<th class="${i ? "" : "b"}" title="${esc(s.long)}">${esc(hd(s))}</th>`).join("")).join("")}${SH.map((s, i) => `<th class="${i ? "" : "b"}" title="${esc(s.long)}">${esc(hd(s))}</th>`).join("")}</tr></thead><tbody>`;
      for (const [lab, r, sep] of ROWS) {
        const L = sets.map(gs => line(D, gs, ids => pass(T.ctx, ids) && pass(r, ids), who)), few = l => !l.n || l.poss < opt.thin;
        const v = (s, l) => l.n && l.poss >= .5 ? s.f(l, A) : null;
        h += `<tr class="${sep ? "sep" : ""}"><td class="l">${lab}</td>`;
        for (const l of L) { const z = few(l) ? "thin" : ""; h += C.map((s, i) => { const x = v(s, l); return `<td class="${i ? "" : "b"} ${z} ${s.k === "net" ? "net " + cls(x) : ""}">${val(s, x)}</td>`; }).join(""); }
        const z = L.some(few) ? "thin" : "";
        h += SH.map((s, i) => { const a = v(s, L[0]), b = v(s, L[1]), d = a == null || b == null ? null : (b - a) * (s.kind === "pct" ? 100 : 1); return `<td class="${i ? "" : "b"} ${z} ${s.k === "net" ? "net" : ""} ${cls(d, s.inv)}">${sgn(d)}</td>`; }).join("");
        h += "</tr>";
      }
      return h + "</tbody>";
    }
    function perCard(i) {
      const P = i ? T.B : T.A, N = D.games.length, w = i ? "B" : "A", g = D.games;
      const opts = (sel, fn) => g.map((x, j) => `<option value="${j + 1}" ${fn(j + 1) ? "selected" : ""}>game ${j + 1} · ${x.h ? "" : "@"}${esc(x.o)} · ${md(x.d)}</option>`).join("");
      let body = "";
      if (P.k === "last") body = `<div class="tp-row"><input type="range" min="1" max="${N}" value="${Math.min(P.n || 10, N)}" data-tpp="${w}" data-f="n" aria-label="Number of recent games"><span class="tp-mut">${Math.min(P.n || 10, N)} games</span></div>`;
      if (P.k === "games") body = `<div class="tp-row"><label class="tp-mut">From <select data-tpp="${w}" data-f="from">${opts(0, v => v === (P.from || 1))}</select></label><label class="tp-mut">to <select data-tpp="${w}" data-f="to">${opts(0, v => v === Math.min(P.to || N, N))}</select></label></div>`;
      if (P.k === "dates") body = `<div class="tp-row"><label class="tp-mut">From <input type="date" min="${g[0].d}" max="${g[N - 1].d}" value="${P.from || g[0].d}" data-tpp="${w}" data-f="from"></label><label class="tp-mut">to <input type="date" min="${g[0].d}" max="${g[N - 1].d}" value="${P.to || g[N - 1].d}" data-tpp="${w}" data-f="to"></label></div>`;
      return `<div class="tp-card"><div class="tp-row tp-sp"><strong>${i ? "Second" : "First"} stretch: ${esc(PER[i].lab.h)}</strong><span class="tp-mut">${esc(PER[i].lab.sub)}</span></div>
        <div class="seg">${[["season", "Full season"], ["last", "Last N games"], ["games", "Game range"], ["dates", "Dates"]].map(([k, l]) => `<button type="button" data-tpk2="${w}" data-v="${k}" aria-pressed="${P.k === k}">${l}</button>`).join("")}</div>${body}</div>`;
    }
    function draw(d, t, ng) {
      D = d; T = t; NG = !!ng;
      if (T.who !== "team" && !D.players[+T.who]) T.who = "team";
      PER = [T.A, T.B].map(P => { const ix = gamesOf(D, P); return { ix, lab: label(D, P, ix) }; });
      ROWS = rows(); if (opt.garbage) X("ng").checked = NG;
      X("rp").innerHTML = D.order.map(p => `<button class="tp-chip" type="button" data-tpr="${p}" aria-pressed="${T.rp.includes(p)}">${nm(p)}</button>`).join("");
      press(X("kind"), "tpk", T.rkind); press(X("adj"), "tpa", T.adj ? "1" : ""); press(X("any"), "tpany", T.ctx.any ? "1" : "");
      X("kindn").textContent = { all: "Each row counts every minute they shared, whoever else was on.", only: "Each row leaves out minutes with the other players you picked.", both: "All rows first, then the rows without the other players you picked." }[T.rkind];
      X("ctx").innerHTML = D.order.map(p => { const z = T.ctx.on.includes(p) ? "on" : T.ctx.off.includes(p) ? "off" : ""; return `<button class="tp-chip ${z}" type="button" data-tpc="${p}" aria-label="${nm(p)}${z ? ", " + z + " the floor" : ""}">${nm(p)}</button>`; }).join("");
      X("per").innerHTML = perCard(0) + perCard(1);
      X("who").innerHTML = `<option value="team">The team</option>` + D.order.map(p => `<option value="${p}" ${String(T.who) === String(p) ? "selected" : ""}>${nm(p)}</option>`).join("");
      X("adjn").textContent = T.adj ? "Ratings: shooting luck taken out, opposing lineups accounted for." : "Ratings: points per 100 possessions, exactly as they happened.";
      const C = cols(), cur = C.map(s => s.k).join();
      X("pre").innerHTML = Object.keys(PRESETS).filter(k => T.who !== "team" || !k.startsWith("Player")).map(k => `<button class="tp-chip" type="button" data-tppre="${esc(k)}" aria-pressed="${PRESETS[k].join() === cur}">${esc(k)}</button>`).join("")
        + `<button class="tp-chip" type="button" data-tppre="*" aria-pressed="${STATS.filter(s => T.who !== "team" || !s.grp.startsWith("Player")).map(s => s.k).join() === cur}">Everything</button>`;
      const groups = [...new Set(STATS.map(s => s.grp))].filter(g => T.who !== "team" || !g.startsWith("Player"));
      X("stats").innerHTML = `<div class="tp-row" style="gap:8px"><button class="tp-mini" type="button" data-tpall="*">Select all</button><button class="tp-mini" type="button" data-tpnone="*">Clear all</button></div>` + groups.map(g => `<div><div class="tp-row" style="gap:8px"><span class="tp-lab">${g === "Player" ? `${nm(+T.who)}'s own numbers` : g === "Player shot diet" ? `${nm(+T.who)}'s shot diet` : g}</span><button class="tp-mini" type="button" data-tpall="${esc(g)}" aria-label="Select all ${esc(g)}">All</button><button class="tp-mini" type="button" data-tpnone="${esc(g)}" aria-label="Clear ${esc(g)}">None</button></div><div class="tp-chips" style="margin-top:4px">${STATS.filter(s => s.grp === g).map(s => `<button class="tp-chip" type="button" data-tps="${s.k}" aria-pressed="${T.stats.includes(s.k)}" title="${esc(s.long)}">${esc(s.h)}</button>`).join("")}</div></div>`).join("");
      X("pickn").textContent = `${C.length} column${C.length === 1 ? "" : "s"} picked`;
      X("h").innerHTML = `${T.rp.length ? join(T.rp, "and") : "Team"}` + (T.ctx.on.length || T.ctx.off.length ? ` · with ${esc(ctxName(T.ctx))}` : "");
      X("hs").textContent = [T.who === "team" ? "Team numbers" : `${D.players[+T.who].s}'s numbers`, T.adj ? "adjusted ratings" : "raw ratings", NG ? "garbage time excluded" : ""].filter(Boolean).join(" · ");
      X("t").innerHTML = C.length ? table() : `<tbody><tr><td class="l">Pick at least one column.</td></tr></tbody>`;
      const ov = PER[0].ix.filter(i => PER[1].ix.includes(i)).length;
      X("foot").textContent = `Faded numbers come from under ${opt.thin} possessions in that stretch.` + (ov ? ` The two stretches share ${ov} game${ov > 1 ? "s" : ""}, which count in both, so the shift understates how different the rest of the first stretch was.` : "") + " What happened in these minutes, not a prediction.";
    }
    const redo = () => { draw(D, T, NG); opt.changed && opt.changed(); };
    const grid = sep => [...X("t").rows].map(r => [...r.cells].map(c => { const t = c.textContent.trim(); return (sep === "," && /[",]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t) + sep.repeat(c.colSpan - 1); }).join(sep)).join("\n");
    function shot() {
      const note = [T.who === "team" ? "" : `${D.players[+T.who].s}'s numbers`, T.adj ? "Ratings adjusted for shooting luck and opposing lineups" : "", NG ? "Garbage time excluded" : ""].filter(Boolean).join(" · ");
      return { title: `${opt.title()} time splits: ${X("h").textContent}`, sub: opt.sub(), note, after: `What happened, not a prediction. Shift is the second stretch minus the first. Faded numbers come from under ${opt.thin} possessions.`, sections: [{ table: X("t") }] };
    }
    async function say(b, el, fn) { if (b.disabled) return; const was = el.textContent; b.disabled = true; el.textContent = "Working…"; try { el.textContent = await fn(); } catch (e) { console.error(e); el.textContent = "Didn't work"; } setTimeout(() => { el.textContent = was; b.disabled = false; }, 1600); }
    root.addEventListener("click", e => {
      const b = e.target.closest("button"); if (!b || !D) return; const d = b.dataset;
      if (d.tpx === "snap") { opt.track && opt.track("splits-image"); return say(b, b.querySelector("span"), () => SNAP.copy(shot())); }
      if (d.tpx === "png") return say(b, b, async () => { await SNAP.save(shot()); return "Saved"; });
      if (d.tpx === "csv") return say(b, b, async () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([grid(",")], { type: "text/csv" })); a.download = `${opt.title()} time splits.csv`.replace(/[^\w .-]/g, ""); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); return "Downloaded"; });
      if (d.tpx === "copy") return say(b, b, async () => { const t = X("t"), c = t.cloneNode(true); c.removeAttribute("data-x"); c.querySelectorAll("*").forEach(x => x.removeAttribute("class")); c.border = 1; const tx = grid("\t");
        try { await navigator.clipboard.write([new ClipboardItem({ "text/html": new Blob([c.outerHTML], { type: "text/html" }), "text/plain": new Blob([tx], { type: "text/plain" }) })]); } catch (x) { await navigator.clipboard.writeText(tx); } return "Copied"; });
      if (d.tpr) { const n = flip(T.rp, +d.tpr); if (n.length > 4) return; T.rp = n; }
      else if (d.tpk) T.rkind = d.tpk;
      else if (d.tpa != null) T.adj = !!d.tpa;
      else if (d.tpany != null) T.ctx.any = !!d.tpany;
      else if (d.tpc) { const c = T.ctx, p = +d.tpc; if (c.on.includes(p)) { c.on = c.on.filter(x => x !== p); c.off.push(p); } else if (c.off.includes(p)) c.off = c.off.filter(x => x !== p); else c.on.push(p); }
      else if (d.tpk2) { const P = T[d.tpk2]; if (P.k === d.v) return; T[d.tpk2] = d.v === "last" ? { k: "last", n: P.n || 10 } : d.v === "games" ? { k: "games", from: 1, to: D.games.length } : d.v === "dates" ? { k: "dates", from: D.games[0].d, to: D.games[D.games.length - 1].d } : { k: "season" }; }
      else if (d.tppre) { const all = STATS.filter(s => T.who !== "team" || !s.grp.startsWith("Player")).map(s => s.k); T.stats = d.tppre === "*" ? all : PRESETS[d.tppre].slice(); }
      else if (d.tpall || d.tpnone) { const g = d.tpall || d.tpnone, keys = STATS.filter(x => (T.who !== "team" || !x.grp.startsWith("Player")) && (g === "*" || x.grp === g)).map(x => x.k);
        const n = d.tpall ? [...new Set([...T.stats, ...keys])] : T.stats.filter(k => !keys.includes(k)); T.stats = STATS.map(x => x.k).filter(k => n.includes(k)); }
      else if (d.tps) { const order = STATS.map(s => s.k), n = flip(T.stats, d.tps); T.stats = order.filter(k => n.includes(k)); }
      else return;
      const open = X("pick").open, q = ["tpr", "tpc", "tpk", "tpa", "tpany", "tps", "tppre", "tpk2", "v", "tpall", "tpnone"].filter(k => d[k] != null).map(k => `[data-${k}="${CSS.escape(d[k])}"]`).join("");
      redo(); X("pick").open = open;
      if (q && !b.isConnected) { const n = root.querySelector(q); n && n.focus({ preventScroll: true }); }
    });
    const onField = e => {
      const el = e.target, d = el.dataset;
      if (el === X("who")) { T.who = el.value === "team" ? "team" : +el.value; if (T.who === "team") T.stats = T.stats.filter(k => !BY[k].grp.startsWith("Player")); else if (!T.stats.some(k => BY[k].grp.startsWith("Player"))) T.stats = PRESETS.Player.slice(); }
      else if (d.tpp) { const P = T[d.tpp]; if (d.f === "n") P.n = +el.value; else P[d.f] = P.k === "games" ? +el.value : el.value;
        if (P.k === "games" && P.from > P.to) { const x = P.from; P.from = P.to; P.to = x; } if (P.k === "dates" && P.from && P.to && P.from > P.to) { const x = P.from; P.from = P.to; P.to = x; } }
      else return;
      const open = X("pick").open, sel = d.tpp ? `[data-tpp="${d.tpp}"][data-f="${d.f}"]` : `[data-x="who"]`; redo(); X("pick").open = open;
      const n = root.querySelector(sel); n && n.focus({ preventScroll: true });
    };
    root.addEventListener("change", onField);
    if (opt.garbage) X("ng").addEventListener("change", e => opt.onGarbage(e.target.checked));
    root.addEventListener("input", e => { const el = e.target; if (el.dataset.f === "n") el.nextElementSibling.textContent = `${el.value} games`; });
    return { draw, shot, text: grid };
  }
  return { mount, defaults, line, gamesOf, label, STATS, PRESETS, pass };
})();
if (typeof window !== "undefined") window.PERIODS = PERIODS;
if (typeof module !== "undefined") module.exports = PERIODS;
