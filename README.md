# IMPACT · impactnba.com

**I**ndividual **M**arginal **P**airwise-Adjusted **C**ontribution **T**otal: an NBA player impact metric built only from on/off and with-or-without-you lineup data. No box-score stats.

IMPACT model developed by Scott Perfecto. Follow on X [@beermonkey](https://x.com/beermonkey).

## What's here

| Path | What it is |
|---|---|
| `index.html` | The leaderboard (tabs: Leaderboard, Pair matrix, Scatter; player cards; pair game logs; copy/download). |
| `about.html` | Public methodology page. |
| `spurs/index.html` | Unlisted page at impactnba.com/spurs: game log, player combos and usage tracker for any team, from the WOWY per-game files. |
| `assets/snap.js` | Snapshot images drawn from a page's tables and charts (used by Combos and `/spurs`). |
| `assets/combos.js`, `assets/teamdata.js` | The Combos tool (WOWY Viewer tab and `/spurs`) and the team data and math behind it. |
| `impact.js` | The IMPACT calculation, run in the browser. |
| `data/` | Season files (`<season>_rs.json`, `<season>_po.json`), per-game files (`<season>_rs_games.json`), `positions.json`, `index.json` (manifest). |
| `scripts/refresh.py` | Daily refresh: fetches new games and current-season lineups from the pbpstats API. Python standard library only. |
| `.github/workflows/refresh.yml` | Runs the refresh every day at 3:13 am Hawaii time (13:13 UTC) and commits the new data. GitHub emails the repo owner if a run fails. |

## Running a refresh by hand

```
python3 scripts/refresh.py --season auto --dir data
```

Or use **Actions → Daily data refresh → Run workflow** on GitHub.

## Data

Lineup data comes from the free public API at [pbpstats.com](https://www.pbpstats.com) (Darryl Blackport). Requests are kept light: one refresh a day, two at a time, and only new games are fetched. Positions come from ESPN team rosters. This project is free and for information only. It's not affiliated with the NBA, its teams, pbpstats or ESPN.
