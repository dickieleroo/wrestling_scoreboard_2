"""Read teams, rosters, official points and trades from the DropTheBelt league page.

Needs DTB_USERNAME and DTB_PASSWORD. This repository's logs are public, so never print page
text here: the page also holds members' usernames.
"""
import html, http.cookiejar, os, re, urllib.parse, urllib.request
from datetime import date, timedelta

SITE = "https://wwe.dropthebelt.com"
WEEKLY = {"RAW", "SmackDown"}


def text(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def fetch_league(league_id):
    web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    web.addheaders = [("User-Agent", "league-scoreboard/1.0")]
    path = f"/Team/ListByLeague/{league_id}"
    form = {"username": os.environ["DTB_USERNAME"], "password": os.environ["DTB_PASSWORD"],
            "rememberMe": "false", "returnUrl": path}
    web.open(SITE + "/Account/LogOn", urllib.parse.urlencode(form).encode(), timeout=30).close()
    with web.open(SITE + path, timeout=30) as r:
        if "/account/logon" in r.url.lower():
            raise ValueError("DropTheBelt did not accept the login. Check the DTB_ secrets")
        return r.read().decode("utf-8", "replace")


def wrestlers_in(markup):
    return [{"name": text(name), "slug": slug.lower()} for slug, name in
            re.findall(r'(?is)<a[^>]*href="/wrestler/details/([^"?]+)"[^>]*>(.*?)</a>', markup) if text(name)]


def trade_date(words, today):
    m = re.match(r"([A-Z][a-z]{2}) (\d{1,2})(?:, (\d{4}))?", words)
    if not m:
        return None
    month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split().index(m[1]) + 1
    day = date(int(m[3] or today.year), month, int(m[2]))
    return day if m[3] or day <= today else day.replace(year=day.year - 1)


def parse(page, today):
    """Return (teams, trades). Raises if the page doesn't look as expected."""
    body, _, moves = page.partition("Recent Trades")
    teams = []
    for box in re.split(r'<div[^>]*class="[^"]*\bteambox\b[^"]*"[^>]*>', body)[1:]:
        head = re.search(r'(?is)<h4.*?href="/Team/Details/(\d+)"[^>]*>(.*?)</a>(.*?)</h4>', box)
        points = head and re.search(r"(-?[\d,]+) points?", text(head[3]))
        if not points:
            raise ValueError("A team heading on the league page has changed")
        roster = []
        for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", box.partition("<tbody")[2]):
            found = wrestlers_in(row)
            if found:
                roster.append(found[0])
            elif "pending selection" not in text(row).lower():
                raise ValueError("A roster row on the league page has changed")
        teams.append({"id": head[1], "name": text(head[2]), "points": int(points[1].replace(",", "")), "roster": roster})
    if not teams:
        raise ValueError("No teams found on the league page")
    trades = []
    for item in re.findall(r"(?is)<li[^>]*>(.*?)</li>", moves):
        team, pair = re.search(r"(?is)<strong>(.*?)</strong>", item), wrestlers_in(item)
        if team and len(pair) == 2:
            trades.append({"team": text(team[1]), "date": trade_date(text(item), today),
                           "out": pair[0]["slug"], "in": pair[1]["slug"],
                           "dropped": pair[0]["name"], "added": pair[1]["name"]})
    return teams, trades


def add_moves(saved, teams, trades, today):
    """Add new trades to our own history, newest first. The league page lists only the latest ten."""
    ids = {t["name"]: t["id"] for t in teams}
    fresh = []
    for t in trades:
        if t["team"] not in ids:
            continue
        move = {"date": (t["date"] or today).isoformat(), "team": ids[t["team"]], "dropped": t["dropped"], "added": t["added"]}
        known = [m for m in saved if all(m[k] == move[k] for k in ("team", "dropped", "added"))]
        if move not in saved and not (known and t["date"] is None):
            fresh.append(move)
    return sorted(fresh + saved, key=lambda m: m["date"], reverse=True)


def merge(saved, teams, trades, shows, today):
    """Update the saved teams with today's rosters, dating each change so points go to the right team."""
    before = {t.get("id"): t for t in saved}
    # Trades reopen the same day after a special event, so a change seen once one is scored counts from the next day.
    # After RAW and SmackDown they stay shut until morning, so a change dated that day was made before the show.
    special = {s["date"] for s in shows if s["name"] not in WEEKLY}

    def first_day(team, slug, side):
        dates = [t["date"] for t in trades if t["team"] == team and t[side] == slug and t["date"]]
        day = max(dates, default=today)
        return day + timedelta(days=1) if day.isoformat() in special else day

    result = []
    for t in teams:
        old = before.get(t["id"], {}).get("wrestlers", [])
        now = {w["slug"]: w for w in t["roster"]}
        kept, held = [], set()
        for w in old:
            if "to" not in w:
                if w["slug"] in now:
                    held.add(w["slug"])
                else:
                    w = {**w, "to": (first_day(t["name"], w["slug"], "out") - timedelta(days=1)).isoformat()}
                    if w["to"] < w.get("from", ""):
                        continue  # picked up and dropped without a show in between
            kept.append(w)
        for slug, w in now.items():
            if slug not in held:
                kept.append({**w, "from": first_day(t["name"], slug, "in").isoformat()} if old else dict(w))
        result.append({"id": t["id"], "name": t["name"], "points": t["points"], "wrestlers": kept})
    return result
