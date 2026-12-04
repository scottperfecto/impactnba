// IMPACT core (JS port of impact_core.py) — Individual Marginal Pairwise-Adjusted Contribution Total
// Team data: {abbr, all:[[ids,op,dp,pts,opp,f3m,f3a,of3m,of3a]], nolow:[...], players:{id:[name,gp,min]}}
(function (root) {
  function prep(rows) {
    const ids = [], index = {};
    const L = rows.map(r => {
      let m = 0, h = 0; // two 30-bit words, so rosters up to 60 players fit
      for (const id of r[0].split("-")) {
        if (!(id in index)) { index[id] = ids.length; ids.push(id); }
        const k = index[id];
        if (k < 30) m |= 1 << k; else h |= 1 << (k - 30);
      }
      return { m, h, op: r[1], dp: r[2], pts: r[3], opp: r[4], f3m: r[5], f3a: r[6], of3m: r[7], of3a: r[8] };
    });
    return { ids, L };
  }
  function computeTeam(team, o) {
    const { lev = "all", offLuck = 0, defLuck = 0, pad = 800, floor = 2, priorK = 0, lg3 } = o;
    const key = team.abbr + lev;
    team._prep = team._prep || {};
    const P = team._prep[key] || (team._prep[key] = prep(team[lev]));
    const n = P.ids.length;
    const pts = new Float64Array(P.L.length), opp = new Float64Array(P.L.length);
    let tp = 0, to = 0, top = 0, tdp = 0;
    P.L.forEach((l, i) => {
      pts[i] = l.pts + 3 * offLuck * (l.f3a * lg3 - l.f3m);
      opp[i] = l.opp + 3 * defLuck * (l.of3a * lg3 - l.of3m);
      tp += pts[i]; to += opp[i]; top += l.op; tdp += l.dp;
    });
    if (!top || !tdp) return [];
    const tO = 100 * tp / top, tD = 100 * to / tdp;
    // agg(with players w, without players x): sums over lineups containing all of w and none of x.
    // w and x are arrays of player indexes; masks are split across two words (see prep).
    const mk = ks => { let m = 0, h = 0; for (const k of ks) { if (k < 30) m |= 1 << k; else h |= 1 << (k - 30); } return [m, h]; };
    const agg = (wk, xk) => {
      const [w, wh] = mk(wk), [x, xh] = mk(xk);
      let op = 0, dp = 0, a = 0, b = 0;
      for (let i = 0; i < P.L.length; i++) {
        const m = P.L[i].m, h = P.L[i].h;
        if ((m & w) === w && (h & wh) === wh && (m & x) === 0 && (h & xh) === 0) { op += P.L[i].op; dp += P.L[i].dp; a += pts[i]; b += opp[i]; }
      }
      return { op, dp, a, b };
    };
    const rt = s => [s.op + pad ? 100 * (s.a + pad * tO / 100) / (s.op + pad) : tO, s.dp + pad ? 100 * (s.b + pad * tD / 100) / (s.dp + pad) : tD];
    const on = [], off = [], dep = [];
    for (let t = 0; t < n; t++) {
      on[t] = agg([t], []); off[t] = agg([], [t]);
      const [oO, oD] = rt(off[t]);
      dep[t] = [Math.max(Math.abs(tO - oO), floor), Math.max(Math.abs(tD - oD), floor)];
    }
    const rows = [];
    for (let p = 0; p < n; p++) {
      let wO = 0, wD = 0, sO = 0, sD = 0;
      const pairs = [];
      const [pO0, pD0] = rt(on[p]), [qO0, qD0] = rt(off[p]);
      const priO = pO0 - qO0, priD = pD0 - qD0; // player's own overall on/off
      for (let t = 0; t < n; t++) {
        if (t === p) continue;
        const tog = agg([p, t], []);
        if (tog.op + tog.dp === 0) continue;
        const ap = agg([t], [p]);
        const [gO, gD] = rt(tog), [aO, aD] = rt(ap);
        let dO = gO - aO, dD = gD - aD;
        const tid = P.ids[t];
        if (priorK) {
          const nO = 2 / (1 / Math.max(tog.op, 1) + 1 / Math.max(ap.op, 1)), nD = 2 / (1 / Math.max(tog.dp, 1) + 1 / Math.max(ap.dp, 1));
          dO = (nO * dO + priorK * priO) / (nO + priorK); dD = (nD * dD + priorK * priD) / (nD + priorK);
        }
        const xo = tog.op && ap.op ? tog.op * dep[t][0] : 0, xd = tog.dp && ap.dp ? tog.dp * dep[t][1] : 0;
        sO += xo * dO; wO += xo; sD += xd * dD; wD += xd;
        pairs.push({ id: tid, name: (team.players[tid] || [tid])[0], poss: tog.op + tog.dp, depO: dep[t][0], depD: dep[t][1], pO: dO, pD: dD, xo, xd });
      }
      const id = P.ids[p], info = team.players[id] || [id, 0, 0];
      const s = on[p], f = off[p], gp = info[1] || 1;
      const o100 = wO ? sO / wO : 0, d100 = wD ? sD / wD : 0;
      const totO = o100 * s.op / 100, totD = d100 * s.dp / 100;
      // on-court and off-court ratings use the same padding as IMPACT (pad 0 = raw)
      const onO = s.op ? pO0 : null, onD = s.dp ? pD0 : null;
      const offO = f.op ? qO0 : null, offD = f.dp ? qD0 : null;
      const ok = onO != null && onD != null, ok2 = ok && offO != null && offD != null;
      rows.push({
        id, player: info[0], pos: info[3] || "", team: team.abbr, gp: info[1], min: info[2], poss: s.op + s.dp, op: s.op, dp: s.dp,
        o100, d100, net100: o100 - d100,
        o_pg: totO / gp, d_pg: totD / gp, net_pg: (totO - totD) / gp,
        o_tot: totO, d_tot: totD, net_tot: totO - totD,
        on_o: onO, on_d: onD, on_net: ok ? onO - onD : null,
        onoff_net: ok2 ? (onO - offO) - (onD - offD) : null,
        pairs: pairs.map(q => ({ ...q, shO: wO ? q.xo / wO : 0, shD: wD ? q.xd / wD : 0, contrib: (wO ? q.xo / wO * q.pO : 0) - (wD ? q.xd / wD * q.pD : 0) }))
      });
    }
    return rows;
  }
  // pbpstats labels every season with today's abbreviation; restore the name a relocated/renamed team had that season.
  const histAbbr = (a, y) => a === "BKN" && y <= 2011 ? "NJN" : a === "OKC" && y <= 2007 ? "SEA" : a === "MEM" && y <= 2000 ? "VAN" : a === "WAS" && y <= 1996 ? "WSB"
    : a === "CHA" && y <= 2001 ? "CHH" : a === "NOP" && y <= 2012 ? (y === 2005 || y === 2006 ? "NOK" : "NOH") : a;
  root.IMPACT = { computeTeam, histAbbr };
  if (typeof module !== "undefined") module.exports = root.IMPACT;
})(typeof window !== "undefined" ? window : globalThis);
