## Appendix: what a skeptic would say (added Dec 13, 2026)

Before launch I reviewed this whole test as a hostile reviewer would, looking for holes. Here are the strongest objections I found and what I did about each. Every new check was logged in the change log above before I ran it, and none of them changed v3.0.

**"You kept changing the plan after seeing results."** Partly true. About 30 changes are logged, each before its own results, but some were prompted by earlier results. That's why four seasons were locked away and run once at the end. It's also why 2026-27 is a forward check with every setting frozen. Nothing gets tuned before that check reports.

**"Your final exam was four seasons from one era."** True. The four were drawn at random, but only from seasons I had never tested before, and those were all in the 2000s. The 2020s were only tested during development. The 2026-27 forward check is the answer, and I'll publish it monthly.

**"Of course shrinking won. Compare against padded on/off, not plain on/off."** Fair, and this one partly lands. I gave plain on/off the same sample-size pull and re-ran it. Actual IMPACT was still far steadier (0.53 vs 0.35 on the locked-away seasons). Its prediction edge shrank, though: 11% better on the locked-away seasons, inside the margin of error, and 24% better on the development seasons, clearly outside it. So the shooting and opponent fixes mostly buy steadiness, and much of the prediction gain over plain on/off comes from the pull. I also gave padded on/off the same three-season history as Projected IMPACT. Projected was still steadier and 6% better at predicting, but that 6% is inside the margin of error.

**"The shooting fix's steadiness is built in, because both halves share the same shooter history."** I checked by removing the history entirely. The fix was still 22% steadier than plain on/off, instead of 24%. Very little came from the shared history.

**"Steadiness only looks at regulars."** I re-ran it for every player with 300+ possessions in each half, instead of 1,000+. The order didn't change: plain on/off 0.33, v1.2 0.26, Actual IMPACT 0.55, Projected IMPACT 0.71 (inflated by shared history).

**"Your margins of error are too narrow."** The main ones resample teams, which treats teams in the same season as independent. So I also resampled whole seasons, which with only four seasons is very cautious. Actual IMPACT's steadiness edge and Projected IMPACT's prediction edges (over plain on/off and over Actual IMPACT) all held up. Actual IMPACT's prediction edge over plain on/off did not: it's real on average, but it sits right at the margin of error.

**"Your prediction test can't judge the opponent fix."** Possibly. Lineups are scored on their raw results, which still include who they faced. That may be why the opponent fix helps steadiness more than prediction. A test that scores against opponent-adjusted results is planned.

**"Beating on/off is a low bar. Where are RAPM, EPM and DARKO?"** True, I haven't compared against them on the same seasons. I'll add them to the 2026-27 forward check where the numbers are public.

**"Actual IMPACT isn't purely actual."** Right. It uses three seasons of shooting history to judge which threes were luck, and the sample-size pull moves small samples toward average. Both are described on the methodology page, and Actual IMPACT uses nothing else from past seasons.

**"The teammate breakdown looks like cause and effect."** It isn't. The pieces add up to his on/off by construction. A big piece says his minutes with that teammate went well, not that the teammate made him better.

**"The data has gaps."** Yes. In the 2020s, 3% to 4% of possessions list only four players for one side, so they're dropped. The drops are spread evenly across teams, months and games, but those possessions score less than others (about 0.85 points vs 1.13), so they aren't a random sample. Fixing them means rebuilding those lineups from the play-by-play, which is on my list. 2019-20 is missing entirely.

**"Nobody can check your work."** Every script, results file and random seed from the test is now in the repo, next to the production engine. Anyone can rerun every table: [research/v3-test](https://github.com/scottperfecto/impactnba/tree/main/research/v3-test).
