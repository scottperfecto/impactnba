// Frozen top-25 snapshot for the Model versions page: v1.2 (site defaults, unpadded) vs v3.0 Actual and Projected.
// node scripts/v3/snapshot.js 2025-26   ->  data/v3/snapshots/<season>.json   (run once at launch; never regenerated)
const fs = require("fs"), path = require("path"), IMPACT = require("../../impact.js");
const season = process.argv[2], MIN = 1000;
const d = JSON.parse(fs.readFileSync(`data/${season}_rs.json`)), v = JSON.parse(fs.readFileSync(`data/v3/${season}.json`));
const y = parseInt(season), rows = [];
for (const t of d.teams) {
  const V = {}; for (const r of v.teams[String(t.id)] || []) V[r.id] = r;
  for (const x of IMPACT.computeTeam(t, { pad: 0, lg3: d.lg3, floor: 2 })) {
    if (!x.player || x.min < MIN) continue;
    const r = V[x.id];
    rows.push({ player: x.player, team: IMPACT.histAbbr(t.abbr, y), min: x.min, v12: +x.net100.toFixed(2),
      actual: r ? +(r.act[0] - r.act[1]).toFixed(2) : null, projected: r ? +(r.proj[0] - r.proj[1]).toFixed(2) : null });
  }
}
const top = k => rows.filter(r => r[k] != null).sort((a, b) => b[k] - a[k]).slice(0, 25).map((r, i) => ({ rank: i + 1, ...r }));
const out = { season, frozen: new Date().toISOString().slice(0, 10), min_minutes: MIN, v12: top("v12"), actual: top("actual"), projected: top("projected") };
fs.writeFileSync(`data/v3/snapshots/${season}.json`, JSON.stringify(out, null, 1));
console.log(out.v12.slice(0, 5).map(r => r.player).join(", "), "|", out.actual.slice(0, 5).map(r => r.player).join(", "), "|", out.projected.slice(0, 5).map(r => r.player).join(", "));
