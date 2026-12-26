#!/usr/bin/env python3
"""Log in to DropTheBelt with DTB_USERNAME and DTB_PASSWORD and print the layout of the league page.

This repository's logs are public, so only tags, classes and link shapes are printed, never page text.
"""
import http.cookiejar, os, re, sys, urllib.parse, urllib.request
from html.parser import HTMLParser

SITE = os.environ.get("DTB_SITE", "https://wwe.dropthebelt.com")
LEAGUE = "/Team/ListByLeague/5781"


def login():
    user, password = os.environ.get("DTB_USERNAME"), os.environ.get("DTB_PASSWORD")
    if not user or not password:
        sys.exit("Add the DTB_USERNAME and DTB_PASSWORD secrets first")
    web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    web.addheaders = [("User-Agent", "league-scoreboard/1.0")]
    form = {"username": user, "password": password, "rememberMe": "false", "returnUrl": LEAGUE}
    web.open(SITE + "/Account/LogOn", urllib.parse.urlencode(form).encode(), timeout=30).close()
    return web


def get(web, path):
    with web.open(SITE + path, timeout=30) as r:
        if "/account/logon" in r.url.lower():
            sys.exit("DropTheBelt did not accept the login. Check the two secrets")
        return r.read().decode("utf-8", "replace")


def shape(link):
    """'/Team/Details/27714?x=y' -> '/Team/Details/*'"""
    parts = urllib.parse.urlsplit(link).path.split("/")
    return "/".join(parts[:3] + ["*"] * len(parts[3:]))


class Outline(HTMLParser):
    VOID = {"img", "br", "input", "hr", "meta", "link"}

    def __init__(self):
        super().__init__()
        self.depth, self.skip, self.lines = 0, 0, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
        names = re.sub(r"\d+", "N", f"{a.get('id') or ''}.{a.get('class') or ''}").strip(".")
        self.lines.append(f"{'  ' * self.depth}{tag} {names} {shape(a.get('href') or '')}".rstrip())
        if tag not in self.VOID:
            self.depth += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag not in self.VOID:
            self.depth = max(0, self.depth - 1)

    def handle_data(self, data):
        text = data.strip()
        if text and not self.skip:
            kind = "number" if re.fullmatch(r"[\d,.\-]+", text) else f"text {len(text)}"
            self.lines.append(f"{'  ' * self.depth}[{kind}]")


def outline(page):
    o = Outline()
    o.feed(page)
    return "\n".join(o.lines)


if __name__ == "__main__":
    web = login()
    league = get(web, LEAGUE)
    print("LEAGUE PAGE\n" + outline(league))
    team = re.search(r'href="(/Team/Details/\d+)"', league, re.I)
    if team:
        print("TEAM PAGE\n" + outline(get(web, team[1])))
