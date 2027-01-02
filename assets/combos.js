/* Combos: how a team did with any group of players on the floor, next to any other group. Purely descriptive.
   Used by the WOWY Viewer (wowy.html, Combos tab) and /spurs. Needs teamdata.js, periods.js (its stats, presets and math,
   so Combos and Time Splits offer the same columns) and snap.js.

   const c = COMBOS.mount(root, { thin, garbage, title(), sub(), changed(), onGarbage(on) })
     thin: fade numbers from fewer possessions than this;  garbage: show the "Exclude garbage time" box here
     title() / sub(): first words and subtitle of the snapshots;  changed(): the viewer changed something in the state
   c.draw(D, S, ng)  D: one view from buildTeam (all or ng), with D.order; S: the state below, changed in place
   c.shot(which)     a SNAP descriptor: "both", "season" or "last";  c.text(sep): both tables as text
   COMBOS.defaults(D) -> { name: state } to start from;  state: { rp, rkind, cols: [{on, off, any}], lastn, thru, adj, who, stats }
     who: "team" or a player index (his own numbers);  stats: column keys from PERIODS.STATS (Jan 1, 2027: same columns as Time Splits) */
window.COMBOS = (() => {
  const CSS = `
.cbx .cb-panel{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-top:14px;display:grid;gap:14px}
.cbx .cb-row{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center}.cbx .cb-sp{justify-content:space-between}
.cbx .cb-lab{font-size:13px;font-weight:600;color:var(--mut)}.cbx .cb-mut{color:var(--mut);font-size:14px;margin:0}
.cbx .cb-chips{display:flex;flex-wrap:wrap;gap:6px}
.cbx .cb-chip{border:1px solid var(--line);border-radius:999px;padding:6px 12px;background:var(--bg);color:var(--ink);font:500 14px Inter,sans-serif;cursor:pointer;min-height:38px}
.cbx .cb-chip.on{background:var(--ink);color:var(--bg);border-color:var(--ink)}.cbx .cb-chip.off{border-color:var(--neg);color:var(--neg);text-decoration:line-through}
.cbx .cb-cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,430px),1fr));gap:14px}
.cbx .cb-col{display:grid;gap:10px;align-content:start;border:1px solid var(--line);border-radius:10px;padding:12px}.cbx .cb-col strong{font-size:15px}
.cbx h2{font:700 20px/1.15 "Space Grotesk",sans-serif;margin:0}.cbx section{margin-top:24px}.cbx section .cb-row{margin-bottom:8px}
.cbx select{width:auto;min-height:44px}.cbx input[type=range]{width:min(240px,55vw);min-height:44px;accent-color:var(--pos)}
.cbx .cb-chk{display:inline-flex;align-items:center;gap:8px;min-height:44px;font-size:15px;cursor:pointer}.cbx .cb-chk input{width:20px;height:20px;min-height:0;accent-color:var(--pos)}
.cbx .cb-snap{display:inline-flex;align-items:center;gap:8px}.cbx .cb-add{min-height:44px}
.cbx table th,.cbx table th:nth-child(2){position:static}.cbx table th,.cbx table td{padding:8px 9px}.cbx table tr:hover td{background:none}
.cbx table td.l,.cbx table th.l,.cbx table tr:hover td.l{position:sticky;left:0;background:var(--card);z-index:1;font-weight:600}
.cbx table tr.g th{text-align:center;color:var(--ink);font-size:13px}.cbx table .b{border-left:2px solid var(--line)}.cbx table td.net{font-weight:600}
.cbx table td.thin{opacity:.45}.cbx table tr.sep td{border-top:2px solid var(--line)}
.cbx .cb-grp{display:grid;gap:6px}.cbx details summary{cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center}
.cbx .cb-mini{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:6px;min-height:36px;padding:0 10px;font:500 13px Inter,sans-serif;cursor:pointer}.cbx .cb-mini:hover{background:var(--hi)}
.cbx .cb-chip[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
@media(max-width:700px){.cbx .seg button{padding:0 10px}}`;
  const CAM = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13.5" r="3.5"/></svg>';
  const esc = s => String(s).replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
  const f1 = x => x == null || !isFinite(x) ? "–" : (Math.round(x * 10) / 10).toFixed(1), sg = x => x == null || !isFinite(x) ? "–" : (x > .049 ? "+" : "") + f1(x);
  const cls = (x, inv) => x == null || Math.abs(x) < .05 ? "" : (x > 0) !== !!inv ? "p" : "n";
  const span = (a, b) => new Set(Array.from({ length: b - a + 1 }, (_, i) => a + i)), flip = (a, p) => a.includes(p) ? a.filter(x => x !== p) : [...a, p];
  const clone = x => JSON.parse(JSON.stringify(x));

  function defaults(D) {
    const id = q => D.players.findIndex(p => p.id === q), out = {}, base = { rkind: "both", lastn: 5, thru: 0, adj: false }, nm = p => D.players[p].s;
    const [fox, har, cas, wem, kor, reed] = ["1628368", "1642844", "1642264", "1641705", "1628436", "1643542"].map(id);
    const vs = (rp, a, b, off) => ({ ...base, rp, cols: [{ on: [a], off: [], any: true }, { on: b, off, any: true }] });
    if (D.team === "SAS" && [fox, har, cas, wem, kor].every(p => p >= 0)) {
      const g = [fox, har, cas];
      if (reed >= 0) out["Wembanyama vs Kornet or Reed"] = vs(g, wem, [kor, reed], [wem]);
      out["Wembanyama vs Kornet"] = vs(g, wem, [kor], []); out["Wembanyama on vs off"] = vs(g, wem, [], [wem]);
    } else { const [a, b, c, d] = D.order; out[`${nm(a)} on vs off`] = vs([b, c, d], a, [], [a]); out[`${nm(b)} on vs off`] = vs([a, c, d], b, [], [b]); }
    return out;
  }

  function mount(root, opt) {
    if (!document.getElementById("cb-css")) { const s = document.createElement("style"); s.id = "cb-css"; s.textContent = CSS; document.head.append(s); }
    root.classList.add("cbx");
    const btns = (k, l) => `<button class="btn" type="button" data-cbcopy="${k}">Copy table</button><button class="btn cb-snap" type="button" data-cbsnap="${k}">${CAM}<span>${l}</span></button>`;
    root.innerHTML = `<div class="cb-panel">
      <div class="cb-row"><span class="cb-lab">Start from</span><div class="cb-chips" data-x="pre"></div></div>
      <div><div class="cb-lab">Down the side: players to combine (up to 4)</div><div class="cb-chips" data-x="rp" style="margin:6px 0 10px"></div>
        <div class="cb-row"><div class="seg" data-x="kind"><button type="button" data-cbk="all">All minutes</button><button type="button" data-cbk="only">Only this combo</button><button type="button" data-cbk="both">Both</button></div><span class="cb-mut" data-x="kindn"></span></div></div>
      <div><div class="cb-lab" style="margin-bottom:6px">Across the top: tap a player once for on the floor, twice for off the floor, three times to clear</div><div class="cb-cols" data-x="cols"></div></div>
      <div class="cb-row"><label class="cb-lab">Stats of <select data-x="who"></select></label><div class="seg" role="group" aria-label="Ratings" data-x="adj"><button type="button" data-cba="">Raw</button><button type="button" data-cba="1">Adjusted</button></div>${opt.garbage ? `<label class="cb-chk"><input type="checkbox" data-x="ng">Exclude garbage time</label>` : ""}<span class="cb-mut" data-x="adjn"></span></div>
      <div class="cb-grp"><div class="cb-row"><span class="cb-lab">Columns</span><div class="cb-chips" data-x="spre"></div></div>
        <details data-x="pick"><summary>Pick your own columns <span class="cb-mut" style="margin-left:8px" data-x="pickn"></span></summary><div class="cb-grp" data-x="stats" style="margin-top:6px"></div></details></div>
      <p class="cb-mut" data-x="over"></p></div>
      <section><div class="cb-row cb-sp"><h2 data-x="h1"></h2><div class="cb-row"><label class="cb-mut">Through <select data-x="thru"></select></label>${btns("season", "Snapshot")}</div></div><div class="scroll"><table data-x="t1"></table></div></section>
      <section><div class="cb-row cb-sp"><h2 data-x="h2"></h2><div class="cb-row"><input type="range" data-x="last" min="1" value="5" aria-label="Number of recent games">${btns("last", "Snapshot")}</div></div><div class="scroll"><table data-x="t2"></table></div></section>
      <div class="cb-row cb-sp" style="margin-top:14px"><p class="cb-mut">Shift is the first group minus the second. For DRTG, a negative shift means a better defense with the first group. Faded numbers come from under ${opt.thin} possessions.</p><button class="btn cb-snap" type="button" data-cbsnap="both">${CAM}<span>Snapshot both tables</span></button></div>`;
    const X = k => root.querySelector(`[data-x="${k}"]`); let D, S, N, NG, PRE, sel = "";
    const nm = p => esc(D.players[p].s), join = (a, w) => { a = a.map(nm); return a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + ` ${w} ` + a[a.length - 1]; };
    const name = c => (c.on.length ? join(c.on, c.any ? "or" : "and") : c.off.length ? "" : "Everyone") + (c.off.length ? `${c.on.length ? ", " : ""}no ${join(c.off, "or")}` : "");
    const press = (box, attr, v) => box.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset[attr] === v));
    function rows() {
      const r = S.rp, k = r.length, sets = []; for (let m = 1; m < 1 << k; m++) sets.push(r.filter((_, i) => m >> i & 1));
      sets.sort((a, b) => (b.length === k) - (a.length === k) || a.length - b.length);
      const out = [], full = sets.shift(); if (!full) return out;
      out.push([k === 1 ? `All ${nm(full[0])}` : k === 2 ? full.map(nm).join("/") : `All ${k}`, { on: full, off: [] }]);
      if (S.rkind !== "only") for (const s of sets) out.push([`All ${s.map(nm).join("/")}`, { on: s, off: [] }]);
      if (S.rkind !== "all") for (const s of [...sets].sort((a, b) => b.length - a.length)) out.push([s.length > 1 ? `${s.map(nm).join("/")} only` : `${nm(s[0])} solo`, { on: s, off: r.filter(p => !s.includes(p)) }, 1]);
      out.push([k === 1 ? `${nm(r[0])} Off` : k === 2 ? "Both Off" : "All Off", { on: [], off: r }, 2]);   // none of them on the floor, as in Time Splits
      return out;
    }
    const P = () => (typeof PERIODS !== "undefined" ? PERIODS : window.PERIODS), BY = () => Object.fromEntries(P().STATS.map(x => [x.k, x]));
    const cols = () => { const B = BY(); return (S.stats || P().PRESETS.Ratings).map(k => B[k]).filter(x => x && (S.who == null || S.who === "team" ? !x.grp.startsWith("Player") : true)); };
    const val = (x, v) => v == null || !isFinite(v) ? "–" : x.kind === "min" || x.kind === "poss" ? String(Math.round(v)) : x.kind === "pct" ? f1(100 * v) : x.k === "net" ? sg(v) : f1(v);
    function table(gs) {
      const C = S.cols, two = C.length > 1, K = cols(), SH = K.filter(x => x.kind !== "min" && x.kind !== "poss"), who = S.who == null || S.who === "team" ? null : +S.who;
      const hd = x => (S.adj && x.kind === "rtg" ? "ADJ " : "") + (who != null && x.grp.startsWith("Player") ? D.players[who].s + " " : "") + x.h;
      let was = 0, h = `<thead><tr class="g"><th class="l"></th>${C.map(c => `<th colspan="${K.length}" class="b">${name(c)}</th>`).join("")}${two && SH.length ? `<th colspan="${SH.length}" class="b">Shift</th>` : ""}${two ? `<th class="b">2nd group</th>` : ""}</tr>`
        + `<tr><th class="l"></th>${C.map(() => K.map((x, i) => `<th class="${i ? "" : "b"}" title="${esc(x.long)}">${esc(hd(x))}</th>`).join("")).join("")}${two ? SH.map((x, i) => `<th class="${i ? "" : "b"}" title="${esc(x.long)}">${esc(hd(x))}</th>`).join("") + `<th class="b">% of min</th>` : ""}</tr></thead><tbody>`;
      for (const [label, r, only] of rows()) {
        const L = C.map(c => P().line(D, gs, l => passes(r, l) && passes(c, l), who)), few = l => !l.n || l.poss < opt.thin, v = (x, l) => l.n && l.poss >= .5 ? x.f(l, S.adj) : null;
        h += `<tr class="${only && only !== was ? "sep" : ""}"><td class="l">${label}</td>`; was = only;
        for (const l of L) { const z = few(l) ? "thin" : ""; h += K.map((x, i) => { const y = v(x, l); return `<td class="${i ? "" : "b"} ${z} ${x.k === "net" ? "net " + cls(y) : ""}">${val(x, y)}</td>`; }).join(""); }
        if (two) { const [a, b] = L, z = few(a) || few(b) ? "thin" : "", m = a.min + b.min;
          h += SH.map((x, i) => { const p = v(x, a), q = v(x, b), d = p == null || q == null ? null : (p - q) * (x.kind === "pct" ? 100 : 1); return `<td class="${i ? "" : "b"} ${z} ${x.k === "net" ? "net" : ""} ${cls(d, x.inv)}">${sg(d)}</td>`; }).join("")
            + `<td class="b">${m > .5 ? Math.round(100 * b.min / m) + "%" : "–"}</td>`; }
        h += "</tr>";
      }
      return h + "</tbody>";
    }
    function drawCols() {     // the "Stats of" menu, presets and column picker, as in Time Splits
      const ST = P().STATS, PR = P().PRESETS, tm = S.who == null || S.who === "team", ok = x => tm ? !x.grp.startsWith("Player") : true;
      if (!tm && !D.players[+S.who]) S.who = "team";
      if (!S.stats) S.stats = PR.Ratings.slice();
      X("who").innerHTML = `<option value="team">The team</option>` + D.order.map(p => `<option value="${p}" ${String(S.who) === String(p) ? "selected" : ""}>${nm(p)}</option>`).join("");
      const cur = cols().map(x => x.k).join();
      X("spre").innerHTML = Object.keys(PR).filter(k => !tm || !k.startsWith("Player")).map(k => `<button class="cb-chip" type="button" data-cbpr="${esc(k)}" aria-pressed="${PR[k].join() === cur}">${esc(k)}</button>`).join("")
        + `<button class="cb-chip" type="button" data-cbpr="*" aria-pressed="${ST.filter(ok).map(x => x.k).join() === cur}">Everything</button>`;
      const groups = [...new Set(ST.map(x => x.grp))].filter(g => !tm || !g.startsWith("Player"));
      X("stats").innerHTML = `<div class="cb-row" style="gap:8px"><button class="cb-mini" type="button" data-cball="*">Select all</button><button class="cb-mini" type="button" data-cbnone="*">Clear all</button></div>` + groups.map(g => `<div><div class="cb-row" style="gap:8px"><span class="cb-lab">${g === "Player" ? `${nm(+S.who)}'s own numbers` : g === "Player shot diet" ? `${nm(+S.who)}'s shot diet` : g === "Player shot quality" ? `${nm(+S.who)}'s shot quality` : g}</span><button class="cb-mini" type="button" data-cball="${esc(g)}" aria-label="Select all ${esc(g)}">All</button><button class="cb-mini" type="button" data-cbnone="${esc(g)}" aria-label="Clear ${esc(g)}">None</button></div><div class="cb-chips" style="margin-top:4px">${ST.filter(x => x.grp === g).map(x => `<button class="cb-chip" type="button" data-cbs="${x.k}" aria-pressed="${S.stats.includes(x.k)}" title="${esc(x.long)}">${esc(x.h)}</button>`).join("")}</div></div>`).join("");
      const n = cols().length; X("pickn").textContent = `${n} column${n === 1 ? "" : "s"} picked`;
    }
    function draw(d, s, ng) {
      D = d; S = s; NG = !!ng; N = D.games.length; PRE = defaults(D);
      X("pre").innerHTML = Object.keys(PRE).map(k => `<button class="btn" type="button" data-cbpre="${esc(k)}">${esc(k)}</button>`).join("");
      X("rp").innerHTML = D.order.map(p => `<button class="cb-chip ${S.rp.includes(p) ? "on" : ""}" type="button" data-cbr="${p}" aria-pressed="${S.rp.includes(p)}">${nm(p)}</button>`).join("");
      press(X("kind"), "cbk", S.rkind); press(X("adj"), "cba", S.adj ? "1" : ""); drawCols(); if (opt.garbage) X("ng").checked = NG;
      X("kindn").textContent = { all: "Each row counts every minute they shared, whoever else was on.", only: "Each row leaves out minutes with the other players you picked.", both: "All rows first, then the rows without the other players you picked." }[S.rkind];
      X("adjn").textContent = S.adj ? "Ratings: shooting luck taken out and opposing lineups accounted for, as in Adj NetRtg." : "Ratings: points per 100 possessions, exactly as they happened.";
      X("cols").innerHTML = S.cols.map((c, i) => `<div class="cb-col"><div class="cb-row cb-sp"><strong>${name(c)}</strong><div class="cb-row"><div class="seg"><button type="button" data-cbc="${i}" data-any="1" aria-pressed="${!!c.any}">Any of them</button><button type="button" data-cbc="${i}" data-any="" aria-pressed="${!c.any}">All of them</button></div>${S.cols.length > 1 ? `<button class="btn" type="button" data-cbrm="${i}">Remove</button>` : ""}</div></div><div class="cb-chips">${D.order.map(p => { const z = c.on.includes(p) ? "on" : c.off.includes(p) ? "off" : ""; return `<button class="cb-chip ${z}" type="button" data-cbc="${i}" data-p="${p}" aria-label="${nm(p)}${z ? ", " + z + " the floor" : ""}">${nm(p)}</button>`; }).join("")}</div></div>`).join("") + (S.cols.length < 4 ? `<button class="btn cb-add" type="button" data-cbadd="1">Add a group</button>` : "");
      const key = D.team + "|" + D.games[0].id + "|" + N; if (sel !== key) { sel = key; X("thru").innerHTML = `<option value="">latest game</option>` + D.games.map((g, i) => `<option value="${i + 1}">game ${i + 1} (${g.h ? "" : "@"}${esc(g.o)})</option>`).slice(0, -1).reverse().join(""); }
      const thru = Math.min(S.thru || N, N), n = Math.min(S.lastn, thru); X("thru").value = thru === N ? "" : thru; X("last").max = thru; X("last").value = n;
      const all = span(0, thru - 1);
      X("h1").textContent = thru === N ? `Full season, ${N} games` : `Through game ${thru}`; X("t1").innerHTML = table(all);
      X("h2").textContent = n > 1 ? `Last ${n} games (${thru - n + 1}–${thru})` : `Last game (${thru})`; X("t2").innerHTML = table(span(thru - n, thru - 1));
      let o = ""; if (S.cols.length > 1) { const m = teamLine(D, all, l => passes(S.cols[0], l) && passes(S.cols[1], l)).min; if (m > .5) o = `The first two groups share ${Math.round(m)} minutes, which count in both. Mark a player off the floor in one group to separate them.`; }
      X("over").textContent = o; X("over").hidden = !o;
    }
    const redo = () => { draw(D, S, NG); opt.changed && opt.changed(); };
    function shot(k) {
      const t = i => X(i).textContent, note = [S.adj ? "Adjusted for shooting luck and opposing lineups" : "", NG ? "Garbage time excluded" : ""].filter(Boolean).join(" · ");
      const sq = cols().some(x => /shot quality/.test(x.grp));
      const o = { sub: opt.sub() + (S.who != null && S.who !== "team" ? ` · ${D.players[+S.who].s}'s numbers` : "") + (S.adj ? "" : " · raw ratings"), note, after: `What happened in these minutes, not a prediction. Faded numbers come from under ${opt.thin} possessions. Shift is the first group minus the second; for DRTG, TOV% and the opponent columns, negative is better.${sq ? " Shot quality: the NBA's shot model (NBA.com), raw, graded shots only, 2026-27 on." : ""}` };
      if (k === "both") return { ...o, title: `${opt.title()} combos`, sections: [{ h: t("h1"), table: X("t1") }, { h: t("h2"), table: X("t2") }] };
      const [h, tb] = k === "season" ? ["h1", "t1"] : ["h2", "t2"]; return { ...o, title: `${opt.title()} combos: ${t(h).replace(/^\w/, c => c.toLowerCase())}`, sections: [{ table: X(tb) }] };
    }
    const grid = (tb, sep) => [...tb.rows].map(r => [...r.cells].map(c => (sep === "," && /[",]/.test(c.textContent) ? `"${c.textContent}"` : c.textContent) + sep.repeat(c.colSpan - 1)).join(sep)).join("\n");
    const text = sep => [`${opt.title()} combos`, opt.sub(), shot("both").note, "", X("h1").textContent, grid(X("t1"), sep), "", X("h2").textContent, grid(X("t2"), sep)].join("\n");
    async function say(b, el, fn) { if (b.disabled) return; const was = el.textContent; b.disabled = true; el.textContent = "Working…"; try { el.textContent = await fn(); } catch (e) { console.error(e); el.textContent = "Didn't work"; } setTimeout(() => { el.textContent = was; b.disabled = false; }, 1600); }
    root.addEventListener("click", e => {
      const b = e.target.closest("button"); if (!b || !D) return; const d = b.dataset;
      if (d.cbsnap) { opt.track && opt.track("image-" + d.cbsnap); return say(b, b.querySelector("span"), () => SNAP.copy(shot(d.cbsnap))); }
      if (d.cbcopy) return say(b, b, async () => { const t = X(d.cbcopy === "season" ? "t1" : "t2"), c = t.cloneNode(true); c.removeAttribute("data-x"); c.querySelectorAll("*").forEach(x => x.removeAttribute("class")); c.border = 1; const tx = grid(t, "\t");
        try { await navigator.clipboard.write([new ClipboardItem({ "text/html": new Blob([c.outerHTML], { type: "text/html" }), "text/plain": new Blob([tx], { type: "text/plain" }) })]); } catch (x) { await navigator.clipboard.writeText(tx); } return "Copied"; });
      if (d.cbpre) { const { rp, rkind, cols } = clone(PRE[d.cbpre]); Object.assign(S, { rp, rkind, cols }); }
      else if (d.cbr) { const n = flip(S.rp, +d.cbr); if (!n.length || n.length > 4) return; S.rp = n; }
      else if (d.cbk) S.rkind = d.cbk;
      else if (d.cba != null) S.adj = !!d.cba;
      else if (d.cbpr) { const all = P().STATS.filter(x => S.who == null || S.who === "team" ? !x.grp.startsWith("Player") : true).map(x => x.k); S.stats = d.cbpr === "*" ? all : P().PRESETS[d.cbpr].slice(); }
      else if (d.cball || d.cbnone) { const g = d.cball || d.cbnone, tm = S.who == null || S.who === "team", keys = P().STATS.filter(x => (!tm || !x.grp.startsWith("Player")) && (g === "*" || x.grp === g)).map(x => x.k);
        const n = d.cball ? [...new Set([...S.stats, ...keys])] : S.stats.filter(k => !keys.includes(k)); S.stats = P().STATS.map(x => x.k).filter(k => n.includes(k)); }
      else if (d.cbs) { const n = flip(S.stats, d.cbs); S.stats = P().STATS.map(x => x.k).filter(k => n.includes(k)); }
      else if (d.any != null) S.cols[+d.cbc].any = !!d.any;
      else if (d.cbc) { const c = S.cols[+d.cbc], p = +d.p; if (c.on.includes(p)) { c.on = c.on.filter(x => x !== p); c.off.push(p); } else if (c.off.includes(p)) c.off = c.off.filter(x => x !== p); else c.on.push(p); }
      else if (d.cbrm) S.cols.splice(+d.cbrm, 1);
      else if (d.cbadd) S.cols.push({ on: [], off: [], any: false });
      else return;
      const q = ["cbr", "cbc", "p", "any", "cbk", "cba", "cbpr", "cbs", "cball", "cbnone"].filter(k => d[k] != null).map(k => `[data-${k}="${window.CSS.escape(d[k])}"]`).join(""); const open = X("pick").open; redo(); X("pick").open = open;
      if (q && !b.isConnected) { const n = root.querySelector(q); n && n.focus({ preventScroll: true }); }
    });
    X("thru").addEventListener("change", e => { S.thru = +e.target.value || 0; redo(); });
    X("who").addEventListener("change", e => { const B = BY(), PR = P().PRESETS; S.who = e.target.value === "team" ? "team" : +e.target.value;
      if (S.who === "team") S.stats = S.stats.filter(k => !B[k].grp.startsWith("Player")); else if (!S.stats.some(k => B[k].grp.startsWith("Player"))) S.stats = PR.Player.slice();
      const open = X("pick").open; redo(); X("pick").open = open; X("who").focus({ preventScroll: true }); });
    X("last").addEventListener("input", e => { S.lastn = +e.target.value; redo(); });
    if (opt.garbage) X("ng").addEventListener("change", e => opt.onGarbage(e.target.checked));
    return { draw, shot, text };
  }
  return { mount, defaults };
})();
