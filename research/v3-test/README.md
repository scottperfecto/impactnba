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
| `results/` | The output files from the latest run (corrected data, Dec 21; the skeptic, playoff and box-score files are from Dec 13); `results/dec13-run/` holds the Dec 13 re-run and `results/first-run/` the first run |

## Order the steps ran

| Step | Script | Output |
| --- | --- | --- |
| Possession files | `data_build/build_zip3.py` (2000-01 to 2018-19), `dl_par.py` + `build_live3.py` (2020s), `build_old_po3.py` (older playoffs), `build_2627.py` (this season), then `harness/data.py` | one file per season |
| Step 1 (each fix on its own; the re-run uses the kept settings and the settings the site quotes) | `harness/run.py`, `harness/report.py`, `harness/engine.py` | `results/step1_report_*.json` |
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

## The Dec 13 data fix

The first run credited every point in a possession to the lineups on the floor when it began, so points scored after a mid-possession substitution went to the wrong lineup, and in the 2020s possessions where a side read as four players were dropped. The builders now use pbpstats' own per-lineup possession stats through [`scripts/v3/pp_rows.py`](../../scripts/v3/pp_rows.py), which reproduces pbpstats.com's numbers exactly. Each row is one lineup pair's part of a possession, with its possession share as a weight, and the engines use that weight. Every season was rebuilt and steps 1 to 3 were re-run with the same settings (`harness/pipeline.sh`). The original builders (`build_zip.py`, `build_old.py`, `build_old_po.py`) are kept for reference.

## The Dec 21 data fix

In NBA.com's feed (2020-21 on), between-quarter substitutions are sometimes listed before the period starts, and the builder read the quarter's first possession as the other team's and dropped it. [`scripts/v3/pp_rows.py`](../../scripts/v3/pp_rows.py) now takes the offense from pbpstats' possession stats. Steps 1 to 3 were re-run with the same settings and seeds; see the last rows of the test plan.

## Known limits

- 13 of about 30,000 regular-season games can't be rebuilt from the play-by-play (every rebuilt game matches its final score), and 2019-20 is missing. `results/first-run/skeptic_audit.json` has the audit that led to the data fix.
- The set-aside seasons are 2004-05, 2007-08, 2008-09 and 2009-10, so the final check covers one era.
