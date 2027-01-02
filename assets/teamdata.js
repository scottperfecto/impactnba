// One team's games as lineup entries, and the math on them: used by the WOWY Viewer's Combos tab and by /spurs.
// No page code here, so it can be tested in Node.
// Entry: [game index, [five player indexes], team counts (TK), opponent [pts fga fta tov], [five player rows (PK)],
//         IMPACT-adjusted [possessions on offense, on defense, points for, points against],
//         shot detail (XK) as [opponent, five players]: used by Time Splits (periods.js); nothing else reads it,
//         NBA shot quality (QK, from data/v3/wowy/<season>/sq/) as [opponent, five players], or null for a game with no sq file:
//         used by Time Splits and the Combos shot quality view; raw, not in any test]
const TK = "pts fga fta tov oreb orebch dreb drebch offp defp sec".split(" ");
const PK = "pts fga fgm fg3a fg3m fta ftm ast tov stl blk oreb dreb pf".split(" ");
const XK = "astd pfd rim_a rim_m paint_a paint_m mid_a mid_m corner3_a corner3_m above3_a above3_m".split(" ");
// shot quality counts (scripts/v3/sq_rows.py): graded attempts, makes, xFG, xeFG, points; 3s; defender distance (in);
// tight / open; hard / easy; and as the closest defender. The team's numbers are its five players' added up
const QK = "sA sM sX sXe sP s3A s3M s3X sD sT sO sH sE dA dM dX dXe dP".split(" ");
const zero = n => new Array(n).fill(0);
const add = (a, b) => { for (let i = 0; i < b.length; i++) a[i] += b[i]; return a; };
const div = (a, b) => b ? a / b : null;

// Team results over every lineup that passes test(ids), in the games of the Set gs
function teamLine(D, gs, test) {
  const t = zero(11), o = zero(4), j = zero(4), tq = zero(18), oq = zero(18);
  for (const [g, ids, a, b, , c, , q] of D.ents) if (gs.has(g) && test(ids)) { add(t, a); add(o, b); if (c) add(j, c); if (q) { add(oq, q[0]); for (let i = 1; i < q.length; i++) add(tq, q[i]); } }
  const x = Object.fromEntries(TK.map((k, i) => [k, t[i]]));
  const r = { min: x.sec / 60, poss: (x.offp + x.defp) / 2, pf: x.pts, pa: o[0], o: div(100 * x.pts, x.offp), d: div(100 * o[0], x.defp),
    ts: div(x.pts / 2, x.fga + .44 * x.fta), tov: div(x.tov, x.offp), orb: div(x.oreb, x.orebch),
    dts: div(o[0] / 2, o[1] + .44 * o[2]), dtov: div(o[3], x.defp), dorb: x.drebch ? 1 - x.dreb / x.drebch : null, raw: x };
  r.ao = div(100 * j[2], j[0]); r.ad = div(100 * j[3], j[1]); r.anet = r.ao == null || r.ad == null ? null : r.ao - r.ad;
  r.net = r.o == null || r.d == null ? null : r.o - r.d;
  const Q = Object.fromEntries(QK.map((k, i) => [k, tq[i]])), O = Object.fromEntries(QK.map((k, i) => [k, oq[i]]));
  r.qa = Q.sA; r.xefg = div(Q.sXe, Q.sA); r.qefg = div(Q.sM + .5 * Q.s3M, Q.sA); r.make = r.xefg == null ? null : r.qefg - r.xefg;
  r.oqa = O.sA; r.oxefg = div(O.sXe, O.sA); r.oqefg = div(O.sM + .5 * O.s3M, O.sA); r.omake = r.oxefg == null ? null : r.oqefg - r.oxefg;
  return r;
}
// Each player's totals over the games in gs
function playerLines(D, gs) {
  const P = {};
  for (const [g, ids, t, o, rows] of D.ents) if (gs.has(g)) ids.forEach((p, j) => {
    const x = P[p] || (P[p] = { v: zero(14), sec: 0, offp: 0, defp: 0, pm: 0, gs: new Set() });
    add(x.v, rows[j]); x.sec += t[10]; x.offp += t[8]; x.defp += t[9]; x.pm += t[0] - o[0]; x.gs.add(g);
  });
  // team totals only for games each player appeared in (usage)
  const byG = {};
  for (const [g, , t] of D.ents) if (gs.has(g)) add(byG[g] || (byG[g] = zero(11)), t);
  for (const x of Object.values(P)) {
    PK.forEach((k, i) => x[k] = x.v[i]);
    const T = zero(11); for (const g of x.gs) add(T, byG[g]);
    x.gp = x.gs.size; x.min = x.sec / 60; x.plays = x.fga + .44 * x.fta + x.tov;
    x.usg = div(100 * x.plays * T[10], x.sec * (T[1] + .44 * T[2] + T[3]));   // Basketball-Reference's usage formula
    x.ts = div(x.pts / 2, x.fga + .44 * x.fta);
  }
  return P;
}
// BPM-style estimate: Daniel Myers' published BPM 2.0 method, as in the site's scripts/bpm_estimate.py
const BW = { pts: [.86, .86], fg3m: [.389, .389], ast: [.58, 1.034], tov: [-.964, -.964], oreb: [.613, .181], dreb: [.116, .181], stl: [1.369, 1.008], blk: [1.327, .703], pf: [-.367, -.367] };
function bpm(D, gs, P, team) {
  const last = Math.max(...gs), lg = D.games[last].lg, lp = lg[0] / (lg[2] + .44 * lg[3]);
  const R = Object.entries(P).filter(([, x]) => x.sec > 0).map(([p, x]) => ({ p, x, poss: (x.offp + x.defp) / 2, tsa: x.fga + .44 * x.fta }));
  const S = f => R.reduce((s, r) => s + f(r), 0), tm = S(r => r.x.min) / 5, tt = S(r => r.tsa), pts = S(r => r.x.pts), ppa = pts / tt, thr = ppa - .33;
  const T = {}; for (const k of PK) T[k] = S(r => r.x[k]); const THR = pts - thr * tt, trb = T.oreb + T.dreb;
  const cl = v => Math.min(5, Math.max(1, v)), LP = { G: 2, F: 4, C: 5 }, lerp = (a, b, x) => a + (b - a) * (x - 1) / 4;
  for (const r of R) {
    const x = r.x, sh = x.min / tm, pc = (s, t) => t && sh ? s / t / sh : 0;
    const q = 2.13 + 8.668 * pc(x.oreb + x.dreb, trb) - 2.486 * pc(x.stl, T.stl) + .992 * pc(x.pf, T.pf) - 3.536 * pc(x.ast, T.ast) + 1.667 * pc(x.blk, T.blk);
    const o = 6 - 6.642 * pc(x.ast, T.ast) - 8.544 * pc(x.pts - thr * r.tsa, THR);
    r.pos = cl((q * x.min + (LP[D.players[r.p].pos] || 4) * 50) / (x.min + 50)); r.role = cl((o * x.min + 200) / (x.min + 50));
  }
  for (const k of ["pos", "role"]) for (let i = 0; i < 100; i++) { const d = 3 - S(r => r[k] * r.x.min) / (tm * 5); if (Math.abs(d) < 1e-5) break; R.forEach(r => r[k] = cl(r[k] + d)); }
  for (const r of R) {
    const k = r.poss ? 100 / r.poss : 0; let v = 0;
    for (const s in BW) v += lerp(BW[s][0], BW[s][1], r.pos) * (s === "pts" ? r.x.pts + (lp - ppa) * r.tsa : r.x[s]) * k;
    v += lerp(-.56, -.78, r.role) * r.tsa * k; if (r.pos < 3) v -= .818 * (3 - r.pos) / 2;
    r.raw = v + (r.role - 3) * 1.387;
  }
  const lead = .45 * (team.pf - team.pa) / gs.size, adj = (team.net + .175 * lead - S(r => r.raw * r.x.min) / tm) / 5, out = {};
  for (const r of R) out[r.p] = r.raw + adj;
  return out;
}
const leagueLine = (D, gs) => { const [p, n, a, f, t, o, c] = D.games[Math.max(...gs)].lg, r = 100 * p / n, ts = p / 2 / (a + .44 * f); return { min: null, o: r, d: r, net: 0, ts, tov: t / n, orb: o / c, dts: ts, dtov: t / n, dorb: o / c }; };
// rule: {on:[ids], any:bool, off:[ids]}
const passes = (r, ids) => (!r.on.length || (r.any ? r.on.some(p => ids.includes(p)) : r.on.every(p => ids.includes(p)))) && !r.off.some(p => ids.includes(p));

// One player's or team's counts from a per-game file entry (same definitions as scripts/v3/wowy_stats.py)
const ZONES = ["AtRim", "ShortMidRange", "LongMidRange", "Corner3", "Arc3"];
function counts(c) {
  const g = k => c[k] || 0, v = Object.fromEntries(PK.map(k => [k, 0]));
  ZONES.forEach((z, i) => {
    const m = g("Assisted" + z) + g("Unassisted" + z), a = m + g("Missed" + z) + g(z + "Blocked");
    v.fga += a; v.fgm += m; if (i > 2) { v.fg3a += a; v.fg3m += m; } v.ast += g(z + "Assists"); v.blk += g("Blocked" + z);
  });
  v.ftm = g("FtsMade") + g("TechFtsMade"); v.fta = v.ftm + g("FtsMissed") + g("TechFtsMissed"); v.pts = 2 * v.fgm + v.fg3m + v.ftm;
  v.tov = g("BadPassTurnovers") + g("LostBallTurnovers") + g("DeadBallTurnovers"); v.stl = g("BadPassSteals") + g("LostBallSteals");
  for (const k in c) if (!k.startsWith("SecondChance")) {
    if (k.endsWith("OffRebounds")) v.oreb += c[k]; else if (k.endsWith("DefRebounds")) v.dreb += c[k];
    else if (k.endsWith(" Fouls") && k !== "Double Fouls" && !k.includes("Technical")) v.pf += c[k];
  }
  return v;
}
// Shot detail the PK rows leave out (same definitions as the WOWY Viewer): assisted makes, fouls drawn, attempts and makes by zone
function xcounts(c) {
  const g = k => c[k] || 0, v = zero(12);
  ZONES.forEach((z, i) => { const m = g("Assisted" + z) + g("Unassisted" + z); v[0] += g("Assisted" + z); v[2 + 2 * i] = m + g("Missed" + z) + g(z + "Blocked"); v[3 + 2 * i] = m; });
  for (const k in c) if (k.endsWith(" Fouls Drawn") && k !== "Double Fouls Drawn") v[1] += c[k];
  return v;
}
const SUF = new Set(["Jr.", "Sr.", "II", "III", "IV"]);
const shortName = n => { const w = n.split(" ").filter(x => !SUF.has(x)); return w.slice(1).join(" ") || n; };
// files: one parsed g/<gid>.json per game, in order; adj: parsed adj/<TEAM>.json. Returns {all, ng}: every minute, and
// without garbage time
// A file may carry .sq, the game's parsed sq/<gid>.json (shot quality), which fills each entry's last slot.
function buildTeam(meta, days, pos, abbr, files, adj = { e: {}, gt: {} }) {
  const T = meta.teams[abbr], P = new Map(), games = [], views = { all: [], ng: [] };
  const pid = id => { if (!P.has(id)) P.set(id, P.size); return P.get(id); };
  T.games.forEach(([gid, d, opp, away], gi) => {
    const F = files[gi], agg = new Map(); let us = 0, th = 0;
    const qmap = E => { const m = new Map(); for (const [per, t, lu, qpl, qvs] of E || []) if (t === T.id) m.set(per + "|" + lu, [qpl, qvs]); return m; };
    const QA = F.sq ? qmap(F.sq.e) : null, QG = F.sq ? qmap(F.sq.gt) : null;
    const eat = (E, sign, A, QM) => { for (const [per, t, lu, lo, pl, vs] of E) {
      if (t !== T.id) continue; const ids = lu.split("-"); if (ids.length !== 5) continue;
      const all = {}; for (const c of Object.values(pl)) for (const k in c) all[k] = (all[k] || 0) + c[k];
      const a = counts(all), o = counts(vs), opts = lo.OpponentPoints || 0; let orc = 0, drc = 0;
      for (const k in lo) if (!k.startsWith("SecondChance")) { if (k.endsWith("OffReboundOpportunities")) orc += lo[k]; else if (k.endsWith("DefReboundOpportunities")) drc += lo[k]; }
      const x = agg.get(lu) || [ids.map(pid), zero(11), zero(4), ids.map(() => zero(14)), zero(4), [zero(12), ...ids.map(() => zero(12))], QM ? [zero(18), ...ids.map(() => zero(18))] : null]; agg.set(lu, x);
      const j = A && A[`${gid}|${per}|${lu}`]; if (j) add(x[4], [j[0], j[1], j[4], j[5]].map(v => v * sign));
      const s = v => v.map(y => y * sign);
      add(x[1], s([a.pts, a.fga, a.fta, a.tov, a.oreb, orc, a.dreb, drc, lo.OffPoss || 0, lo.DefPoss || 0, (lo.SecondsPlayedOff || 0) + (lo.SecondsPlayedDef || 0)]));
      add(x[2], s([opts, o.fga, o.fta, o.tov]));
      ids.forEach((p, j) => { const v = counts(pl[p] || {}); add(x[3][j], s(PK.map(k => v[k]))); add(x[5][j + 1], s(xcounts(pl[p] || {}))); });
      add(x[5][0], s(xcounts(vs)));
      const q = QM && QM.get(per + "|" + lu);
      if (q && x[6]) { const qv = c => QK.map(k => (c[k] || 0) * sign); add(x[6][0], qv(q[1])); ids.forEach((p, j) => add(x[6][j + 1], qv(q[0][p] || {}))); }
      if (sign > 0) { us += a.pts; th += opts; }
    } };
    const put = view => { for (const [ids, t, o, r, j, xs, qs] of agg.values()) if (t[10] > .5 || t[8] + t[9] > .01) views[view].push([gi, ids, t.slice(), o.slice(), r.map(q => q.slice()), j.slice(), xs.map(q => q.slice()), qs ? qs.map(q => q.slice()) : null]); };
    eat(F.e, 1, adj.e, QA); put("all"); eat(F.gt || [], -1, adj.gt, QG); put("ng");
    games.push({ id: gid, d, o: opp, h: !away, us: Math.round(us), th: Math.round(th), gt: (F.gt || []).length > 0 });
  });
  const players = [...P.keys()].map(id => ({ id, n: meta.players[id] || id, s: shortName(meta.players[id] || id), pos: pos[id] || "F" }));
  const seen = {}; players.forEach(p => (seen[p.s] = seen[p.s] || []).push(p));
  for (const l of Object.values(seen)) if (l.length > 1) l.forEach(p => p.s = p.n[0] + ". " + p.s);
  const mk = (v, i) => ({ team: abbr, players, ents: views[v], games: games.map(g => ({ ...g, lg: days.days[g.d][i] })) });
  return { all: mk("all", 0), ng: mk("ng", 1) };
}
if (typeof module !== "undefined") module.exports = { teamLine, playerLines, bpm, leagueLine, passes, buildTeam };
