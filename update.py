#!/usr/bin/env python3
"""Score the league: rosters from the league page + public results -> data/league.json."""
import html, json, os, re, sys, unicodedata, urllib.error, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import rosters

SITE = "https://wwe.dropthebelt.com"
DATA = Path(__file__).parent / "data"
RECHECK_DAYS = 10  # DropTheBelt corrects scores after a show, so recent shows are fetched again


def fetch(path):
    req = urllib.request.Request(SITE + path, headers={"User-Agent": "league-scoreboard/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def text(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def slug(name):
    """'Finn Bálor' -> 'finn-balor', the form DropTheBelt uses in its links."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[\s-]+", "-", re.sub(r"[^a-z0-9\s-]", "", plain)).strip("-")


def parse_index(page):
    """Return {link: {name, date}} for each show on a results index page."""
    shows = {}
    for href, label in re.findall(r'(?is)<a[^>]*href="(/results/details/[^"]+)"[^>]*>(.*?)</a>', page):
        link = html.unescape(href)
        m = re.search(r"date=(\d+)/(\d+)/(\d+)&show=([\w-]+)", link)
        if not m:
            continue
        month, day, year = map(int, m.groups()[:3])
        key = m[4]
        name = {"raw": "RAW", "smackdown": "SmackDown"}.get(key, key.replace("-", " ").title())
        shows[link] = {"name": name, "date": date(year, month, day).isoformat()}
    return shows


def parse_show(page):
    """Return {wrestler slug: points}. Raises if they don't add up to the page's own total."""
    points = {}
    for who, pts in re.findall(
        r'(?s)<a href="/Wrestler/Details/([^"]+)">[^<]*</a>\s*(?:&mdash;|—)?\s*(-?\d+) pts', page
    ):
        points[who.lower()] = points.get(who.lower(), 0) + int(pts)
    total = re.search(r"Total Points:\s*(-?[\d,]+)", text(page))
    if not total or int(total[1].replace(",", "")) != sum(points.values()):
        raise ValueError(f"points add up to {sum(points.values())}, page says {total and total[1]}")
    return points


def parse_wrestlers(page):
    """Return ({slug: {name, brand, points}}, how many wrestlers the whole list has)."""
    size = re.search(r"\(\d+ - \d+ of (\d+)\)", text(page))
    if not size:
        raise ValueError("The wrestler list has changed")
    found = {}
    for item in page.split('class="wrestlerItem')[1:]:
        who = re.search(r'(?s)<h4[^>]*><a href="/Wrestler/Details/([^"]+)">(.*?)</a>', item)
        brand, points = re.search(r"<p>Brand:(.*?)</p>", item), re.search(r"<p>Points:\s*(-?[\d,]+)", item)
        if not (who and brand and points):
            raise ValueError("An entry in the wrestler list has changed")
        found[who[1].lower()] = {"name": text(who[2]), "brand": text(brand[1]), "points": int(points[1].replace(",", ""))}
    return found, int(size[1])


def fetch_wrestlers(start, end):
    """Every wrestler on the DropTheBelt roster with their points between two dates."""
    dates = "&".join(f"{k}={d.month}/{d.day}/{d.year}" for k, d in
                     (("since", date.fromisoformat(start)), ("to", date.fromisoformat(end))))
    found, size, page = {}, 1, 0
    while page * 20 < size:
        part, size = parse_wrestlers(fetch(f"/Wrestler/TopScoring?page={page}&{dates}"))
        found.update(part)
        page += 1
    if len(found) != size:
        raise ValueError(f"The wrestler list has {size} names but {len(found)} were read")
    return found


def add_wrestlers(result, teams, now, before):
    """Put brand and last season's points on each roster, and list everyone no team holds."""
    held = set()
    for t, team in zip(result["teams"], teams):
        t["id"] = team["id"]
        for w, r in zip(t["roster"], team["roster"]):
            info = now.get(r["slug"], {})
            w.update(brand=info.get("brand", ""), season=info.get("points", 0), previous=before.get(r["slug"], 0))
            if r["to"] != "9999-12-31":
                w["left"] = r["to"]
            else:
                held.add(r["slug"])
    result["undrafted"] = [{**w, "previous": before.get(k, 0)} for k, w in sorted(now.items()) if k not in held]


def read_teams(raw):
    """Normalise rosters and refuse a wrestler who is on two teams on the same date."""
    teams, owned = [], {}
    for t in raw:
        roster = []
        for w in t["wrestlers"]:
            w = {"name": w} if isinstance(w, str) else w
            start, end = w.get("from", "0001-01-01"), w.get("to", "9999-12-31")
            date.fromisoformat(start), date.fromisoformat(end)
            key = w.get("slug") or slug(w["name"])
            for other, s, e in owned.get(key, []):
                if start <= e and s <= end:
                    sys.exit(f"{w['name']} is on both {other} and {t['name']} at the same time")
            owned.setdefault(key, []).append((t["name"], start, end))
            roster.append({"name": w["name"], "slug": key, "from": start, "to": end})
        teams.append({"name": t["name"], "id": t.get("id", slug(t["name"])), "points": t.get("points"), "roster": roster})
    if len({t["name"] for t in teams}) != len(teams):
        sys.exit("Two teams have the same name")
    return teams


def check_names(teams, shows, known):
    """A misspelt wrestler would silently score zero, so look up any not seen in results."""
    seen = {w for s in shows.values() for w in s["points"]} | set(known)
    for w in {w["slug"]: w["name"] for t in teams for w in t["roster"] if w["slug"] not in seen}.items():
        try:
            page = fetch("/Wrestler/Details/" + w[0])
            known = w[0] in page.lower()
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            known = False
        if not known:
            sys.exit(f"DropTheBelt has no wrestler called {w[1]!r}. Check the spelling in rosters.json")


def score(league, teams, shows):
    counted = [s for s in shows.values() if league["start"] <= s["date"] <= league["end"]]
    counted.sort(key=lambda s: s["date"])
    out = [{**s, "scores": {t["name"]: 0 for t in teams}} for s in counted]
    result = []
    for t in teams:
        roster = []
        for w in t["roster"]:
            got = 0
            for s, o in zip(counted, out):
                if w["from"] <= s["date"] <= w["to"]:
                    p = s["points"].get(w["slug"], 0)
                    got += p
                    o["scores"][t["name"]] += p
            roster.append({"name": w["name"], "points": got})
        entry = {"name": t["name"], "roster": roster}
        ours = sum(o["scores"][t["name"]] for o in out)
        if t.get("points") is not None:  # DropTheBelt's own total decides the standings
            entry["points"] = t["points"]
            if t["points"] != ours:
                print(f"::warning::{t['name']}: DropTheBelt says {t['points']}, the shows add up to {ours}")
        result.append(entry)
    for o in out:
        del o["points"]
    return {"teams": result, "shows": out if teams else []}


def load(name, default):
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else default


def save(name, value):
    (DATA / name).write_text(json.dumps(value, indent=1, ensure_ascii=False) + "\n")


def main():
    config = load("rosters.json", None)
    league = config["league"]
    shows = load("shows.json", {})
    recent = (date.today() - timedelta(days=RECHECK_DAYS)).isoformat()
    index = parse_index(fetch("/results"))
    if not index:
        sys.exit("No shows found on the results page. DropTheBelt may have changed its layout")
    failed = False
    for link, info in index.items():
        if not league["start"] <= info["date"] <= league["end"] or (link in shows and info["date"] < recent):
            continue
        try:
            shows[link] = {**info, "points": parse_show(fetch(link))}
        except (ValueError, OSError) as e:  # keep the last good copy and carry on
            print(f"{link}: {e}", file=sys.stderr)
            failed = True
    if os.environ.get("DTB_USERNAME") and os.environ.get("DTB_PASSWORD"):
        today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
        try:
            page = rosters.fetch_league(league["url"].rsplit("/", 1)[1])
            found, trades = rosters.parse(page, today)
            # The page can still list last season's trades, which have nothing to do with these rosters
            trades = [t for t in trades if t["date"] is None or t["date"].isoformat() >= league["draft"][:10]]
            save("moves.json", rosters.add_moves(load("moves.json", []), found, trades, today))
            config["teams"] = rosters.merge(config["teams"], found, trades, shows.values(), today)
            save("rosters.json", config)
        except (ValueError, OSError) as e:  # keep the last known rosters
            print(f"::warning::Rosters not refreshed: {e}")
            failed = True
    teams = read_teams(config["teams"])
    wrestlers = load("wrestlers.json", {"now": {}, "before": {}})
    try:
        wrestlers["now"] = fetch_wrestlers(league["start"], league["end"])
        if not wrestlers["before"]:  # last season is over, so once is enough
            last = fetch_wrestlers(league["previous"]["start"], league["previous"]["end"])
            wrestlers["before"] = {k: w["points"] for k, w in last.items()}
        save("wrestlers.json", wrestlers)
    except (ValueError, OSError) as e:  # keep the last good list
        print(f"::warning::Wrestler list not refreshed: {e}")
        failed = True
    check_names(teams, shows, wrestlers["now"])
    save("shows.json", shows)

    new = {"league": league, **score(league, teams, shows)}
    new["moves"] = load("moves.json", [])[:15]
    add_wrestlers(new, teams, wrestlers["now"], wrestlers["before"])
    old = load("league.json", {})
    if {k: old.get(k) for k in new} != new:
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds") if new["shows"] else None
        save("league.json", {"updated": stamp, **new})
    print(f"{len(index)} shows listed, {len(new['shows'])} scored, {len(teams)} teams")
    return failed


if __name__ == "__main__":
    sys.exit(main())
