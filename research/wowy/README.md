# WOWY Viewer research

- `shrink_test.py`: the shrinkage test (plan signed off and frozen Dec 14, 2026; Claude Doc "WOWY Viewer: shrinkage test
  plan"). Results: `results/shrink_test.json`. Inputs are built with `scripts/v3/wowy_build.py` (lineup stats) and the
  v3.0 possession rows; IMPACT adjustments are refit within each half.
- `tracking_probe.py`: Dec 14 check that NBA.com tracking box scores can't be cut to part of a game.
