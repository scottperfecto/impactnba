# IMPACT v3.0 test harness

These are the scripts I used to test IMPACT v3.0, published exactly as they ran. Every table on the
[Methodology](../../about.html) and [Model versions](../../models.html) pages comes from them. The plan they
follow, with every change logged by date, is the [test plan](../../test-plan.html).

The production engine that builds the site's numbers each day is separate, in [`scripts/v3`](../../scripts/v3).

## What is here

| Folder | What it holds |
| --- | --- |
| `data_build/` | Turning play-by-play into one row per possession (who was on the floor for each side, points, shots) |
| `harness/` | Ratings, scoring, bootstrap intervals, and each step of the test |
| `results/` | The output files each step wrote |

## Order the steps ran

| Step | Script | Output |
| --- | --- | --- |
| Possession files | `data_build/*`, then `harness/data.py` | one file per season |
| Step 1 (each fix on its own) | `harness/run.py`, `harness/report.py`, `harness/engine.py` | `results/step1_report_*.json` |
| Step 2 (fixes together, Actual and Projected) | `harness/step2_cache.py`, then `step2_actual.py`, `step2_projected.py`, `step2_base.py`, `step2_weekly.py` | `results/step2_*.json` |
| Step 3 (one final run on the set-aside seasons) | `harness/step3.py` | `results/step3_results.json` |
| Playoff test | `harness/po_test.py`, `po_dev.py` | `results/po_dev.json` |
| Pick the better lineup (report only) | `harness/pick_better.py`, `pick_better_w.py` | printed |
| Box-score comparison (exploratory) | `harness/box_compare.py`, `box_hist.py` | printed |
| Skeptic checks (report only, Dec 13) | `harness/skeptic.py`, `skeptic_dev.py`, `skeptic_audit.py` | `results/skeptic_*.json` |

## Running it yourself

- Python 3 with `numpy`, `scipy` and `pbpstats==1.3.11`.
- The scripts point at my workspace folder, `/tmp/claude-0/s/677346600498/scratchpad`. Swap in your own folder with one command:
  `grep -rl /tmp/claude-0/s/677346600498/scratchpad . | xargs sed -i 's#/tmp/claude-0/s/677346600498/scratchpad#/your/folder#g'`
- Regular-season play-by-play for 2000-01 to 2018-19 comes from the public data directory of [pbpstats](https://github.com/dblackrun/pbpstats) by Darryl Blackport (`data_build/build_zip.py`). The [shufinskiy/nba_data](https://github.com/shufinskiy/nba_data) archive by Vladislav Shufinskiy was a cross-check and the source for playoffs (`build_old.py`, `build_old_po.py`). 2020-21 onward comes from NBA.com through pbpstats. 2019-20 is not included.
- The data files themselves are not in this repo; the scripts rebuild them from those sources.
- Random seeds are fixed in each script, so the bootstrap intervals come out the same on a rerun.

## Known limits

- In the 2020s seasons, 3% to 4% of possessions list only four players for one side and are dropped. The drops are spread evenly across teams, months and games, but they score less than other possessions (about 0.85 points vs 1.13). `results/skeptic_audit.json` has the details.
- The set-aside seasons are 2004-05, 2007-08, 2008-09 and 2009-10, so the final check covers one era.
