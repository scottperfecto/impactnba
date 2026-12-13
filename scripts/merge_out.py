"""Merge freshly built files from an output folder into data/ (used before each commit).
Season/game files are copied over; positions.json and index.json are merged so that
concurrent jobs (daily refresh, history import) never undo each other's work."""
import json, os, shutil, sys
out = sys.argv[1]
os.makedirs("data", exist_ok=True)
for f in os.listdir(out):
    if f.endswith(".json") and f not in ("index.json", "positions.json", "players.json"):
        shutil.copy(os.path.join(out, f), os.path.join("data", f))
# IMPACT v3.0 files (ratings, history summaries, current-season possessions)
if os.path.isdir(os.path.join(out, "v3")):
    shutil.copytree(os.path.join(out, "v3"), "data/v3", dirs_exist_ok=True)
# positions: union, keeping any non-empty value
pp = "data/positions.json"
pos = json.load(open(pp)) if os.path.exists(pp) else {}
op = os.path.join(out, "positions.json")
if os.path.exists(op):
    for k, v in json.load(open(op)).items():
        if v or k not in pos:
            pos[k] = v or pos.get(k, "")
    json.dump(pos, open(pp, "w"), separators=(",", ":"))
# player bios: union, keeping any known birthdate
bp, ob = "data/players.json", os.path.join(out, "players.json")
if os.path.exists(ob):
    bio = json.load(open(bp)) if os.path.exists(bp) else {}
    for k, v in json.load(open(ob)).items():
        if k not in bio or (v[0] and not bio[k][0]):
            bio[k] = v
    json.dump(bio, open(bp, "w"), separators=(",", ":"), sort_keys=True)
# manifest: union of seasons/files/games; the output folder's dates win for its own files
ip = "data/index.json"
idx = json.load(open(ip)) if os.path.exists(ip) else {"seasons": [], "files": [], "asof": {}, "games": []}
oi = os.path.join(out, "index.json")
if os.path.exists(oi):
    new = json.load(open(oi))
    for k in ("seasons", "files", "games"):
        idx[k] = sorted(set(idx.get(k, [])) | set(new.get(k, [])), reverse=(k == "seasons"))
    idx.setdefault("asof", {}).update(new.get("asof", {}))
json.dump(idx, open(ip, "w"))
print("merged", out)
