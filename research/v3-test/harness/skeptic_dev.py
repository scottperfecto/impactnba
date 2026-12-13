"""(1) shrunk baseline on development seasons (for comparison with set-aside). Report-only."""
import sys, json; sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h")
from step2 import head2head, fmt, DEV
out = {}
for new, old, lab in (({"kind": "actual", "base": "AB", "K": 400}, {"kind": "actual", "base": "raw", "K": 400}, "Actual vs raw K400"),
                      ({"kind": "actual", "base": "raw", "K": 400}, {"kind": "actual", "base": "raw", "K": 0}, "raw K400 vs raw"),
                      ({"kind": "actual", "base": "A", "K": 400}, {"kind": "actual", "base": "raw", "K": 400}, "A+K400 vs raw K400")):
    for me in ("stab", "pred"):
        r = head2head(new, old, DEV, me); out[f"{lab}|{me}"] = r; print(f"{lab:20s} {me}: {fmt(r)}", flush=True)
json.dump(out, open("/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h/skeptic_dev.json", "w"), indent=1, default=float)
