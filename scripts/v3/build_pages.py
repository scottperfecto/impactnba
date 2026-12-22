"""Builds models.html (Model versions) and test-plan.html (published copy of the v3.0 test plan).
  python3 scripts/v3/build_pages.py        (re-run after the step 3 results file or the plan copy changes)
The step 3 numbers are fixed results of a one-time run; they are copied in below, not recomputed."""
import json, re, subprocess, html, glob, os
about = open("about.html").read()
style = about[about.index("<style>"):about.index("</style>", about.index(":root")) + 8]   # theme switch snippet + main styles
head_links = about[about.index('<link rel="icon"'):about.index("<style>")]
top = re.search(r'<div class="top">.*?</div>\n', about, re.S).group(0).replace(' aria-current="page"', '')
def page(title, desc, url, body):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IMPACT · {html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:url" content="https://impactnba.com/{url}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:creator" content="@beermonkey">
{head_links}{style}
<style>.snap{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}}.snap table{{font-size:14px}}.snap td:first-child{{color:var(--mut);width:28px}}.snap td:nth-child(2){{text-align:left}}.vers td,.vers th{{white-space:normal;text-align:left;vertical-align:top}}.vers td:first-child{{white-space:nowrap}}.dl{{columns:4 120px;padding-left:18px}}.plan table{{font-size:13.5px}}.plan td,.plan th{{vertical-align:top;white-space:normal;text-align:left}}.plan td:first-child{{white-space:nowrap}}</style>
  <script data-goatcounter="https://impactnba.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</head>
<body>
<section class="band"><div class="wrap">
  {top}
{body}
  <p style="margin-top:40px;font-size:13px;color:var(--mut)">IMPACT model developed by Scott Perfecto at impactnba.com. Follow on X <a href="https://x.com/beermonkey">@beermonkey</a>.</p>
</div></section>
</body>
</html>
"""
# ---------- Model versions ----------
S3 = {  # step 3 (Dec 12, 2026): per season and pooled; steadiness = correlation, prediction/weekly = skill (% of later lineup variation)
 "seasons": ["2004-05", "2007-08", "2008-09", "2009-10"],
 "rows": [("Plain on/off", "raw"), ("IMPACT v1.2", "v12"), ("Dec 10 reference", "dec10"), ("Actual IMPACT (v3.0)", "actual"), ("Projected IMPACT (v3.0)", "projected")]}
R = json.load(open(os.environ.get("STEP3_JSON", "data/v3/step3_results.json")))
def fmt(x, d=2): return f"{x:.{d}f}"
tbl = []
for meas, lab in (("stab", "Steadiness (correlation between halves)"), ("pred", "Prediction (skill)"), ("weekly", "Weekly prediction (skill)")):
    rows = "".join(f"<tr><td>{n}</td>" + "".join(f"<td>{fmt(R['per_season'][k][meas][s])}</td>" for s in S3["seasons"]) + f"<td><strong>{fmt(R['values'][k][meas])}</strong></td></tr>" for n, k in S3["rows"])
    tbl.append(f'<h3>{lab}</h3><div style="overflow-x:auto"><table class="vtbl"><tr><th>Rating</th>' + "".join(f"<th>{s}</th>" for s in S3["seasons"]) + f"<th>All four</th></tr>{rows}</table></div>")
snap = json.load(open("data/v3/snapshots/2025-26.json"))
def sl(k, lab):
    rows = "".join(f'<tr><td>{r["rank"]}</td><td>{html.escape(r["player"])} <span style="color:var(--mut)">{r["team"]}</span></td><td style="text-align:right">{r[k]:+.1f}</td></tr>' for r in snap[k])
    return f'<div class="box" style="padding:10px 12px"><h3 style="margin-top:0">{lab}</h3><table>{rows}</table></div>'
seasons = sorted(os.path.basename(f)[:7] for f in glob.glob("data/v3/csv/*.csv"))
dl = "".join(f'<li><a href="data/v3/csv/{s}.csv" download>{s}</a></li>' for s in seasons)
body = f"""
  <h1>Model versions</h1>
  <p class="lede">Every version of IMPACT, what it was, how it tested and what it said. Nothing here gets rewritten: when a model changes, the old one stays on the record. How each one works is on the <a href="about.html">methodology page</a>.</p>
  <nav class="scroll" aria-label="Sections"><a href="#versions">Versions</a><a href="#final">Final run</a><a href="#snapshot">Top 25 snapshot</a><a href="#downloads">Downloads</a><a href="#plan">Test plan</a></nav>

  <h2 id="versions">Versions</h2>
  <div style="overflow-x:auto"><table class="vers">
    <tr><th>Version</th><th>Status</th><th>What it was</th></tr>
    <tr><td><strong>v3.0</strong></td><td>Live. Test plan Dec 10, 2026; final run and sign-off Dec 12, 2026. Data corrected Dec 21, 2026 (v3.0.1): <a href="about.html#v3-dec21">what changed</a></td><td>Two numbers built on a better on/off: Actual IMPACT (shooting luck and opposing lineups adjusted, pulled toward average for small samples) and Projected IMPACT (this season blended with the last three). Regular seasons from 2000-01. <a href="about.html">Methodology</a> · <a href="test-plan.html">test plan</a></td></tr>
    <tr><td><strong>v2.0</strong></td><td>Tested, not shipped. Frozen Dec 8, 2026; retired Dec 10, 2026</td><td>v1.2's pairs with fixes for luck, opponents and sample size. Passed its own test, but plain on/off with the same fixes did as well. <a href="about.html#v20">Methodology and holdout results</a> · <a href="blog/back-to-the-drawing-board/">why it didn't ship</a></td></tr>
    <tr><td><strong>v1.2</strong></td><td>Live until v3.0. Still runs in the leaderboard's v1.2 explorer, for seasons before 2000-01 and for playoffs</td><td>On/off broken into teammate pairs and recombined, weighted by shared possessions and how much the team depended on each teammate. <a href="about.html#v12">Methodology</a></td></tr>
  </table></div>

  <h2 id="final">The v3.0 final run, season by season</h2>
  <p>Four seasons that were locked away before any testing began: 2004-05, 2007-08, 2008-09 and 2009-10. These are the results after the December 13 and December 21 data fixes, re-run with every setting unchanged; the earlier runs are logged in the test plan. Steadiness is the correlation between ratings from alternating two-week halves of the season (1 = perfect). Prediction rates players on the first 84 days and scores how much of the variation in later lineup results the ratings capture, in percent; weekly does the same one week at a time. Lineup results are noisy, so these numbers are small for every rating; compare the rows, not the size. Steadiness for the Dec 10 reference and Projected IMPACT is higher partly because both halves share the same history.</p>
  {''.join(tbl)}
  <p>Both v3.0 numbers passed their ship rules (Actual IMPACT against plain on/off and v1.2 on every measure; Projected IMPACT against Actual IMPACT on prediction). The plan, every logged change and the rules are in the <a href="test-plan.html">published test plan</a>. v2.0's locked test and its results are on its <a href="about.html#v20">methodology tab</a>.</p>

  <h2 id="snapshot">Top 25 snapshot: 2025-26</h2>
  <p>The 2025-26 regular season under each model, frozen at v3.0's launch and never updated, so it predates the December 21 data fix. Players with {snap['min_minutes']:,}+ minutes, NET per 100 possessions, one row per player per team. v1.2 at its default settings (unpadded).</p>
  <div class="snap">{sl('v12', 'v1.2 NET-IMPACT')}{sl('actual', 'v3.0 Actual IMPACT')}{sl('projected', 'v3.0 Projected IMPACT')}</div>

  <h2 id="downloads">Season downloads (v3.0)</h2>
  <p>One CSV per regular season: one row per player per team, with Actual IMPACT, Projected IMPACT, adjusted and raw on/off (O, D and NET per 100 possessions), possessions, games, minutes, and how much of each number is his own results or this season. The current season updates every morning. Free to use with credit to IMPACT at impactnba.com.</p>
  <ul class="dl">{dl}</ul>

  <h2 id="plan">Test plan</h2>
  <p>The <a href="test-plan.html">v3.0 test plan</a>, published as it was signed off on December 10, 2026, with every change logged after that and the reason for it.</p>
"""
open("models.html", "w").write(page("Model versions", "Every version of the IMPACT NBA metric: what it was, how it tested, frozen top-25 snapshots and season data downloads.", "models.html", body))
# ---------- test plan copy ----------
frag = subprocess.run(["pandoc", "-f", "gfm", "-t", "html", "docs/test-plan.md"], capture_output=True, text=True, check=True).stdout
apx = subprocess.run(["pandoc", "-f", "gfm", "-t", "html", "docs/test-plan-appendix.md"], capture_output=True, text=True, check=True).stdout
frag = frag.replace("<table>", '<div style="overflow-x:auto"><table class="vtbl">').replace("</table>", "</table></div>")
note = '<div class="box hook"><p style="margin:0"><strong>Published copy.</strong> This is the IMPACT v3.0 test plan as signed off on December 10, 2026, with its full change log. Nothing in the plan has been edited except formatting, the byline, and the change log&#39;s Reason column, which was rewritten on December 13 so that each entry states its reason in full. The <a href="#appendix-what-a-skeptic-would-say-added-dec-13-2026">appendix</a> at the end, added December 13, answers the strongest objections to the test. Where it mentions project files, those are my working notes; the results are on the <a href="models.html">Model versions page</a> and the <a href="about.html">methodology page</a>.</p></div>'
open("test-plan.html", "w").write(page("v3.0 test plan", "The signed-off test plan behind IMPACT v3.0, with every logged change.", "test-plan.html", note + '<div class="plan">' + frag + '<hr>' + apx + "</div>"))
print("ok", len(seasons), "downloads")
