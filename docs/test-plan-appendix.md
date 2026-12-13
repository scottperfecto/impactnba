## Appendix: what a skeptic would say (added Dec 13, 2026)

Before launch I reviewed this whole test as a hostile reviewer would, looking for holes. Here are the strongest objections I found and what I did about each. None of the new checks changed v3.0, and their scripts and results are in the repo.

**"You kept changing the plan after seeing results."** Partly true. About 30 changes are logged, each before its own results, but some were prompted by earlier results. That's why four seasons were locked away and run once at the end. It's also why 2026-27 is a forward check with every setting frozen. Nothing gets tuned before that check reports.

**"Your final exam was four seasons from one era."** True. The four were drawn at random, but only from seasons I had never tested before, and those were all in the 2000s. The 2020s were only tested during development. The 2026-27 forward check is the answer, and I'll publish it monthly.

**"Of course shrinking won. Compare against padded on/off, not plain on/off."** Fair, and this one lands. I gave plain on/off the same sample-size pull and re-ran it. Actual IMPACT was still far steadier (0.52 vs 0.36 on the locked-away seasons). Its prediction edge mostly disappeared on those seasons, though: 3% better, well inside the margin of error. On the development seasons it was 22% better, clearly outside it. So the shooting and opponent fixes mostly buy steadiness, and much of the prediction gain over plain on/off comes from the pull. I also gave padded on/off the same three-season history as Projected IMPACT. Projected was still steadier and 5% better at predicting, but that 5% is inside the margin of error.

**"The shooting fix's steadiness is built in, because both halves share the same shooter history."** I checked by removing the history entirely. The fix was still 22% steadier than plain on/off, instead of 24%. Very little came from the shared history.

**"Steadiness only looks at regulars."** I re-ran it for every player with 300+ possessions in each half, instead of 1,000+. The order didn't change: plain on/off 0.34, v1.2 0.27, Actual IMPACT 0.54, Projected IMPACT 0.72 (inflated by shared history).

**"Your margins of error are too narrow."** The main ones resample teams, which treats teams in the same season as independent. So I also resampled whole seasons, which with only four seasons is very cautious. Actual IMPACT's steadiness edge held up, and so did Projected IMPACT's week-by-week edges over plain on/off and over Actual IMPACT. Everything else became too uncertain to call with four seasons, including both prediction edges. Actual IMPACT's prediction edge over plain on/off was already inside the margin of error with the usual intervals.

**"Your prediction test can't judge the opponent fix."** Possibly. Lineups are scored on their raw results, which still include who they faced. That may be why the opponent fix helps steadiness more than prediction. A test that scores against opponent-adjusted results is planned.

**"Beating on/off is a low bar. Where are RAPM, EPM and DARKO?"** True, I haven't compared against them on the same seasons. I'll add them to the 2026-27 forward check where the numbers are public.

**"Actual IMPACT isn't purely actual."** Right. It uses three seasons of shooting history to judge which threes were luck, and the sample-size pull moves small samples toward average. Both are described on the methodology page, and Actual IMPACT uses nothing else from past seasons.

**"The teammate breakdown looks like cause and effect."** It isn't. The pieces add up to his on/off by construction. A big piece says his minutes with that teammate went well, not that the teammate made him better.

**"Is your data even right?"** Not entirely, it turned out. While checking a player card against pbpstats, I found that my possession data gave every point in a possession to the five players on the floor when it began, so points scored after a substitution in the middle of a possession went to the wrong lineup (about 6% of all points), and 3% to 4% of 2020s possessions were dropped. I rebuilt every season using pbpstats' own lineup credit, which matches pbpstats.com exactly, and re-ran the whole test with every setting unchanged. Every choice held and both numbers still passed; every number on the site, and in this appendix, is from the re-run. 13 of about 30,000 regular-season games still can't be rebuilt, and 2019-20 is missing.

**"Nobody can check your work."** Every script, results file and random seed from the test is now in the repo, next to the production engine. Anyone can rerun every table: [research/v3-test](https://github.com/scottperfecto/impactnba/tree/main/research/v3-test).
