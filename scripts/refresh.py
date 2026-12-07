"""IMPACT daily refresh — self-contained (stdlib only).

Updates the current season's files for the IMPACT leaderboard artifact:
  data/<season>_rs.json        season-level lineups (all + Exclude Low Leverage), players, league 3P%
  data/<season>_rs_games.json  per-game lineups (date ranges + pair game logs); only NEW games are fetched
  data/index.json              manifest (adds the games file, updates the "pulled" date)
  data/positions.json          adds positions for new players from ESPN rosters

Usage:
  python3 refresh.py --season auto --dir ./data
The --dir folder should already hold the artifact's current index.json, positions.json and
<season>_rs_games.json (if they exist); new/updated files are written back into it.
"""
import argparse, datetime, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://api.pbpstats.com"


def get(url, retries=6):
    for i in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.load(r)
        except Exception as e:
            if i == retries - 1:
                raise
            time.sleep(10 * (i + 1))


def totals(params):
    return get(f"{API}/get-totals/nba?" + urllib.parse.urlencode(params)).get("multi_row_table_data", [])


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.'’\-]", "", s); s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


def secs(m):
    try:
        a, b = str(m).split(":"); return int(a) * 60 + int(b)
    except Exception:
        return 0


def build_season(season, st, workers):
    teams = {t["id"]: t["text"] for t in get(f"{API}/get-teams/nba")["teams"]}
    league = totals({"Season": season, "SeasonType": st, "Type": "Team"})
    lg3 = sum(r.get("FG3M", 0) for r in league) / max(1, sum(r.get("FG3A", 0) for r in league))
    ids = [r.get("TeamId") or r.get("EntityId") for r in league]

    def team(tid):
        base = {"Season": season, "SeasonType": st, "TeamId": tid}
        out = {"abbr": teams.get(tid, tid), "id": tid}
        for key, lev in (("all", None), ("nolow", "Medium,High,VeryHigh")):
            p = dict(base, **({"Leverage": lev} if lev else {}))
            lu = totals(dict(p, Type="Lineup"))
            op = {r["EntityId"]: r for r in totals(dict(p, Type="LineupOpponent"))}
            out[key] = [[x["EntityId"], x.get("OffPoss", 0), x.get("DefPoss", 0), x.get("Points", 0), x.get("OpponentPoints", 0),
                         x.get("FG3M", 0), x.get("FG3A", 0), op.get(x["EntityId"], {}).get("FG3M", 0), op.get(x["EntityId"], {}).get("FG3A", 0)]
                        for x in lu]
        out["players"] = {x["EntityId"]: [x["Name"], x.get("GamesPlayed", 0), x.get("Minutes", 0), ""] for x in totals(dict(base, Type="Player"))}
        return out

    with ThreadPoolExecutor(workers) as ex:
        data = list(ex.map(team, ids))
    return {"season": season, "type": st, "lg3": lg3, "teams": data}


def build_games(season, st, old, workers):
    """old: previous games-file dict or None. Re-uses its rows; fetches only games not in it."""
    games = get(f"{API}/get-games/nba?" + urllib.parse.urlencode({"Season": season, "SeasonType": st}))["results"]
    games.sort(key=lambda g: (g["Date"], g["GameId"]))
    have, names = {}, dict(old.get("names", {})) if old else {}
    if old:
        for abbr, rows in old["teams"].items():
            for r in rows:
                gid = old["games"][r[0]][0]
                have.setdefault(gid, []).append((abbr, r[1:]))
    new = [g for g in games if g["GameId"] not in have]
    print(f"games: {len(games)} total, {len(new)} new", flush=True)

    def fetch(g):
        # one game that pbpstats can't serve (502s, stats not ready yet) must not sink the whole refresh:
        # skip it and it is picked up again on the next run, since it has no rows yet
        try:
            out = {}
            for typ in ("Lineup", "LineupOpponent"):
                out[typ] = get(f"{API}/get-game-stats?" + urllib.parse.urlencode({"GameId": g["GameId"], "Type": typ}))["stats"]
            return g, out
        except Exception as e:
            print(f"::warning::skipped game {g['GameId']} ({g.get('Date', '')}) after retries: {e}; will retry next run", flush=True)
            return g, None

    skipped = []
    with ThreadPoolExecutor(workers) as ex:
        for g, s in ex.map(fetch, new):
            if s is None:
                skipped.append(g["GameId"])
                continue
            rows = []
            for side, abbr in (("Home", g["HomeTeamAbbreviation"]), ("Away", g["AwayTeamAbbreviation"])):
                lu = s["Lineup"].get(side, {}).get("FullGame", [])
                op = {r["EntityId"]: r for r in s["LineupOpponent"].get(side, {}).get("FullGame", [])}
                for x in lu:
                    o = op.get(x["EntityId"], {})
                    rows.append((abbr, [x["EntityId"], x.get("OffPoss", 0), x.get("DefPoss", 0), x.get("Points", 0), o.get("Points", 0),
                                        x.get("FG3M", 0), x.get("FG3A", 0), o.get("FG3M", 0), o.get("FG3A", 0), secs(x.get("Minutes", "0:00"))]))
                    for pid, nm in zip(x["EntityId"].split("-"), x["Name"].split(", ")):
                        names[pid] = nm
            have[g["GameId"]] = rows
    glist, teams = [], {}
    for gi, g in enumerate(games):
        glist.append([g["GameId"], g["Date"], g["HomeTeamAbbreviation"], g["AwayTeamAbbreviation"], g["HomePoints"], g["AwayPoints"]])
        for abbr, r in have.get(g["GameId"], []):
            teams.setdefault(abbr, []).append([gi] + list(r))
    if skipped:
        print(f"::warning::{len(skipped)} of {len(new)} new games skipped (pbpstats errors); they will be retried next run", flush=True)
    return {"season": season, "type": st, "games": glist, "teams": teams, "names": names}


def update_positions(pos, season_file, games_file):
    need = {}
    for t in season_file["teams"]:
        for pid, p in t["players"].items():
            need[pid] = p[0]
    need.update({pid: n for pid, n in games_file.get("names", {}).items()})
    missing = {pid: n for pid, n in need.items() if not pos.get(pid)}
    if not missing:
        return pos, []
    byname = {}
    league = get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams")["sports"][0]["leagues"][0]["teams"]
    for t in league:
        for a in get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{t['team']['id']}/roster")["athletes"]:
            byname[norm(a["fullName"])] = a.get("position", {}).get("abbreviation", "")
    left = []
    for pid, n in missing.items():
        p = {"PG": "G", "SG": "G", "SF": "F", "PF": "F", "GF": "F", "FC": "F"}.get(byname.get(norm(n), ""), byname.get(norm(n), ""))
        if p in ("G", "F", "C"):
            pos[pid] = p
        else:
            left.append(n)
    return pos, left


def update_bio(bio, season_file):
    """Fill birthdates for players new to players.json (rookies, call-ups) from ESPN. Entry: [birthdate, career-started-before-1996-97]."""
    left = []
    for t in season_file["teams"]:
        for pid, p in t["players"].items():
            if pid in bio or not p[0]:
                continue
            dob = None
            try:
                q = urllib.parse.urlencode({"query": p[0], "type": "player", "sport": "basketball", "league": "nba", "limit": 5})
                for it in get("https://site.web.api.espn.com/apis/common/v3/search?" + q, retries=2).get("items", []):
                    if it.get("league") == "nba" and norm(it.get("displayName", "")) == norm(p[0]):
                        a = get(f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/athletes/{it['id']}", retries=2)
                        dob = (a.get("dateOfBirth") or "")[:10] or None
                        break
            except Exception:
                pass
            bio[pid] = [dob, 0]
            if not dob:
                left.append(p[0])
    return bio, left


def build_history(season, d, workers):
    """Build data/<season>_rs.json and _po.json for a finished season and add them to the manifest."""
    os.makedirs(d, exist_ok=True)
    made = []
    for st, tag in (("Regular Season", "rs"), ("Playoffs", "po")):
        data = build_season(season, st, workers)
        if not data["teams"]:
            print(f"{season} {st}: no data", flush=True)
            continue
        json.dump(data, open(os.path.join(d, f"{season}_{tag}.json"), "w"), separators=(",", ":"))
        made.append(f"{season}_{tag}")
        print(f"ok {season} {st}: {len(data['teams'])} teams", flush=True)
    ipath = os.path.join(d, "index.json")
    idx = json.load(open(ipath)) if os.path.exists(ipath) else {"seasons": [], "files": [], "asof": {}, "games": []}
    for f in made:
        if f not in idx["files"]:
            idx["files"].append(f)
        idx["asof"][f] = "final"
    if made and season not in idx["seasons"]:
        idx["seasons"] = sorted(idx["seasons"] + [season], reverse=True)
    idx["files"] = sorted(idx["files"])
    json.dump(idx, open(ipath, "w"))
    return made


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--season", default="auto", help="e.g. 2026-27, or auto (current NBA season by date)")
    a.add_argument("--dir", required=True)
    a.add_argument("--workers", type=int, default=2, help="concurrent API requests; keep low to be polite to pbpstats")
    a.add_argument("--skip-season", action="store_true", help="only refresh game data")
    a.add_argument("--history", help="build a past season's files (regular season + playoffs), e.g. 2016-17")
    g = a.parse_args()
    if g.history:
        return build_history(g.history, g.dir, g.workers)
    if g.season == "auto":
        t = datetime.date.today()
        y = t.year if t.month >= 10 else t.year - 1
        g.season = f"{y}-{(y + 1) % 100:02d}"
    d, tag = g.dir, "rs"
    os.makedirs(d, exist_ok=True)
    gpath = os.path.join(d, f"{g.season}_{tag}_games.json")
    old = json.load(open(gpath)) if os.path.exists(gpath) else None
    games = build_games(g.season, "Regular Season", old, g.workers)
    json.dump(games, open(gpath, "w"), separators=(",", ":"))
    spath = os.path.join(d, f"{g.season}_{tag}.json")
    new_games = len(games["games"]) - (len(old["games"]) if old else 0)
    if new_games == 0 and os.path.exists(spath):
        g.skip_season = True  # nothing new: don't re-pull season files (keeps load on pbpstats low)
    if not g.skip_season or not os.path.exists(spath):
        try:
            season = build_season(g.season, "Regular Season", g.workers)
            json.dump(season, open(spath, "w"), separators=(",", ":"))
        except Exception as e:
            if not os.path.exists(spath):
                raise
            # pbpstats is struggling: keep yesterday's season totals, publish the new games, try again tomorrow
            print(f"::warning::season totals not refreshed (pbpstats error: {e}); keeping the previous file", flush=True)
            season = json.load(open(spath))
    else:
        season = json.load(open(spath))
    ppath = os.path.join(d, "positions.json")
    pos = json.load(open(ppath)) if os.path.exists(ppath) else {}
    pos, left = update_positions(pos, season, games)
    json.dump(pos, open(ppath, "w"), separators=(",", ":"))
    bpath = os.path.join(d, "players.json")
    bio = json.load(open(bpath)) if os.path.exists(bpath) else {}
    bio, nobio = update_bio(bio, season)
    json.dump(bio, open(bpath, "w"), separators=(",", ":"), sort_keys=True)
    ipath = os.path.join(d, "index.json")
    idx = json.load(open(ipath)) if os.path.exists(ipath) else {"seasons": [], "files": [], "asof": {}, "games": []}
    f = f"{g.season}_{tag}"
    if g.season not in idx["seasons"]:
        idx["seasons"] = sorted(idx["seasons"] + [g.season], reverse=True)
    if f not in idx["files"]:
        idx["files"].append(f)
    idx.setdefault("games", [])
    if f not in idx["games"]:
        idx["games"].append(f)
    loaded = {r[0] for rows in games["teams"].values() for r in rows}
    last = max((x[1] for i, x in enumerate(games["games"]) if i in loaded), default="")
    idx["asof"][f] = f"pulled {datetime.date.today():%b %-d, %Y}" + (f" · games through {last}" if last else "")
    json.dump(idx, open(ipath, "w"))
    print(f"done: {len(games['games'])} games through {last}; {new_games} new; positions still missing: {left}; birthdates missing: {nobio}", flush=True)


if __name__ == "__main__":
    main()
