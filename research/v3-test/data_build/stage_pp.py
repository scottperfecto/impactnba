import sys, json, gzip
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild")
from data import source
OUT = "/tmp/claude-0/s/677346600498/scratchpad/v3pp"
for y in list(range(2000, 2019)) + list(range(2020, 2026)):
    s = f"{y}-{str(y + 1)[2:]}"; fn, G, old = source(s)
    rows = [r for r in json.load(gzip.open(fn, "rt"))["rows"] if r[0] in G]
    with gzip.open(f"{OUT}/pp_{s}.json.gz", "wt") as f: json.dump({"season": s, "rows": rows}, f)
    print(s, len(rows), flush=True)
