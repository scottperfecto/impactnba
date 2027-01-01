"""NBA shot quality, one row per shot, from NBA.com Inside the Game's postgame Blueprint reports.

  python3 scripts/v3/sq_fetch.py --games data/2026-27_rs_games.json --out data/v3/sq/2026-27 [--limit N] [--pause 2]

Each finished game's postgame Blueprint page (nba.com/inside-the-game/blueprint/<gid>/postgame) carries the NBA's shot
model in its page data: every field goal attempt it tracked, with the shooter, the closest defender, the contest and
the expected FG% for an average NBA player. The same report is at stats.nba.com/stats/aiscoutpostgame, but GitHub's
runners can't reach stats.nba.com; the page itself loads fine with a browser User-Agent (checked Jan 1, 2027).

Writes one file per game, <out>/<gid>.json, never rewritten once built: {"cols": [...], "shots": [[...], ...]}.
"ev" is the NBA.com play-by-play actionNumber (the report's ngssEventId), so rows join to play-by-play and pbpstats
events by (game, event number). About 94% of field goal attempts are in the report; the rest are missing at the source.
Games with no report yet are retried on the next run (<out>/log.json). 2026-27 on; 2025-26 reports have no shot rows.
Data: NBA.com (credit it wherever these numbers are shown).
(Jan 1, 2027: first version.)
"""
import sys, os, json, re, time, argparse, urllib.request, urllib.error

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
URL = "https://www.nba.com/inside-the-game/blueprint/{}/postgame"
NEXT = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
COLS = ["ev", "per", "clock", "sclock", "pts", "made", "shooter", "team", "defender", "xfg",
        "cdist", "cheight", "svert", "sspeed", "sdist", "rtime", "x", "y"]


def fetch_report(gid, timeout=40):
    req = urllib.request.Request(URL.format(gid), headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
                                                           "Accept-Language": "en-US,en;q=0.9"})
    html = urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")
    m = NEXT.search(html)
    if not m: raise ValueError("no page data")
    return json.loads(m.group(1))["props"]["pageProps"].get("report")


def rows(report):
    out = []
    for s in (report.get("shot_difficulty") or {}).get("shotDifficulty") or []:
        a = s.get("attributes") or {}; d = s.get("defender") or {}; sh = s.get("shooter") or {}
        out.append([s.get("ngssEventId"), s.get("period"), s.get("gameClockTime"), s.get("shotClockTime"),
                    3 if s.get("shotType") == "3pt" else 2, int(bool(s.get("success"))), sh.get("playerId"), sh.get("teamId"),
                    d.get("playerId"), s.get("expFieldGoalPct"), a.get("contestDistance"), a.get("contestHeight"),
                    a.get("shotVertical"), a.get("shooterSpeed"), a.get("shotDistance"), a.get("releaseTime"), s.get("x"), s.get("y")])
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--games", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=2000); ap.add_argument("--pause", type=float, default=2.0)
    a = ap.parse_args()
    G = json.load(open(a.games)); os.makedirs(a.out, exist_ok=True)
    lf = f"{a.out}/log.json"; log = json.load(open(lf)) if os.path.exists(lf) else {"season": G["season"], "pending": {}}
    have = {f[:-5] for f in os.listdir(a.out) if f.startswith("00")}
    todo = [g[0] for g in G["games"] if g[0] not in have][: a.limit]
    print(G["season"], "games", len(G["games"]), "have", len(have), "to fetch", len(todo), flush=True)
    done = errs = 0
    for gid in todo:
        try:
            rep = fetch_report(gid); R = rows(rep) if rep else []
            if R:
                json.dump({"cols": COLS, "shots": R}, open(f"{a.out}/{gid}.json", "w"), separators=(",", ":"))
                log["pending"].pop(gid, None); done += 1; errs = 0
            else: log["pending"][gid] = "no report yet" if not rep else "no shot rows"
        except Exception as ex:
            log["pending"][gid] = repr(ex)[:160]; errs += 1
            if errs >= 8: print("8 errors in a row; stopping until the next run", flush=True); break
        time.sleep(a.pause)
    json.dump(log, open(lf, "w"), indent=0)
    print("fetched", done, "| pending", len(log["pending"]), "| total files", len(have) + done, flush=True)
