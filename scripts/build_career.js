// Builds data/career_rs.json and data/career_po.json: every player's season-by-season IMPACT
// at default settings (unpadded, all possessions, no luck adjustment), one row per season-team.
// Usage: node scripts/build_career.js [dataDir]
const fs = require("fs"), path = require("path");
global.window = global;
require(path.join(__dirname, "..", "impact.js"));
const dir = process.argv[2] || path.join(__dirname, "..", "data");
const bio = JSON.parse(fs.readFileSync(path.join(dir, "players.json")));
const pos = JSON.parse(fs.readFileSync(path.join(dir, "positions.json")));
const idx = JSON.parse(fs.readFileSync(path.join(dir, "index.json")));
const r2 = x => Math.round(x * 100) / 100;
for (const tag of ["rs", "po"]) {
  const players = {};
  const files = idx.files.filter(f => f.endsWith("_" + tag)).sort();
  for (const f of files) {
    const d = JSON.parse(fs.readFileSync(path.join(dir, f + ".json")));
    const y = parseInt(d.season);
    for (const t of d.teams) {
      for (const x of IMPACT.computeTeam(t, { pad: 0, lg3: d.lg3, floor: 2 })) {
        if (!x.player) continue;
        const p = players[x.id] || (players[x.id] = { n: x.player, p: pos[x.id] || "", b: (bio[x.id] || [])[0] || null, pre: (bio[x.id] || [])[1] || 0, s: [] });
        p.n = x.player;
        p.s.push([d.season, IMPACT.histAbbr(t.abbr, y), x.gp, x.min, x.op, x.dp, r2(x.o100), r2(x.d100)]);
      }
    }
  }
  const out = { type: tag, seasons: files.map(f => f.split("_")[0]), asof: idx.asof[files[files.length - 1]] || "", players };
  fs.writeFileSync(path.join(dir, `career_${tag}.json`), JSON.stringify(out));
  console.log(`career_${tag}: ${Object.keys(players).length} players from ${files.length} seasons`);
}
// IMPACT v3.0 careers (regular seasons from 2000-01): Actual IMPACT per season-team from data/v3/<season>.json,
// with games, minutes and possessions from the season file. ✱ (pre) marks careers that began before 2000-01.
{
  const players = {}, seasons = [];
  const files = idx.files.filter(f => f.endsWith("_rs") && parseInt(f) >= 2000).sort();
  for (const f of files) {
    const season = f.split("_")[0], vf = path.join(dir, "v3", season + ".json");
    if (!fs.existsSync(vf)) continue;
    const v = JSON.parse(fs.readFileSync(vf)); if (!v.meta.published) continue;
    const d = JSON.parse(fs.readFileSync(path.join(dir, f + ".json"))), y = parseInt(d.season);
    seasons.push(season);
    for (const t of d.teams) {
      const V = {}; for (const r of v.teams[String(t.id)] || []) V[r.id] = r;
      for (const x of IMPACT.computeTeam(t, { pad: 0, lg3: d.lg3, floor: 2 })) {
        const r = V[x.id]; if (!x.player || !r) continue;
        const p = players[x.id] || (players[x.id] = { n: x.player, p: pos[x.id] || "", b: (bio[x.id] || [])[0] || null, pre: 0, s: [] });
        p.n = x.player;
        p.s.push([d.season, IMPACT.histAbbr(t.abbr, y), x.gp, x.min, x.op, x.dp, r.act[0], r.act[1]]);
      }
    }
  }
  const old = JSON.parse(fs.readFileSync(path.join(dir, "career_rs.json")));
  for (const [id, p] of Object.entries(players)) { const o = old.players[id]; p.pre = (o && (o.pre || o.s.some(s => parseInt(s[0]) < 2000))) ? 1 : 0; }
  fs.writeFileSync(path.join(dir, "career_v3.json"), JSON.stringify({ type: "rs", version: "3.0", seasons, asof: idx.asof[files[files.length - 1] ] || "", players }));
  console.log(`career_v3: ${Object.keys(players).length} players from ${seasons.length} seasons`);
}
