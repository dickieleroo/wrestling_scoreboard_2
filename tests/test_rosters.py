import sys, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import rosters


def row(slug, name):
    return f'<tr><td><a href="/Wrestler/Details/{slug}">{name}</a></td><td>RAW</td><td>12</td><td>1</td></tr>'


def page(rows, trades="", points="1,250"):
    return (f'<div class="teambox"><h4 class="panel-title">#1 <a href="/Team/Details/27714">Mindy</a> - {points} points</h4>'
            f'<p>Owner: <a href="/profile/Someone">Someone</a></p><table><thead><tr><th>Wrestler</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div><h3>Recent Trades</h3><ul>{trades}</ul>')


OTIS, FINN = row("otis", "Otis"), row("finn-balor", "Finn B&#225;lor")
TRADE = ('<li>{} <strong>Mindy</strong> (Someone) drops <a href="/wrestler/details/otis">Otis</a> for '
         '<a href="/wrestler/details/finn-balor">Finn B&#225;lor</a></li>')


def sync(saved, markup, today, shows=()):
    return rosters.merge(saved, *rosters.parse(markup, today), shows, today)


class Tests(unittest.TestCase):
    def setUp(self):
        self.start = sync([], page(OTIS), date(2026, 12, 28))

    def test_drafted_team(self):
        self.assertEqual(self.start, [{"id": "27714", "name": "Mindy", "points": 1250,
                                       "wrestlers": [{"name": "Otis", "slug": "otis"}]}])

    def test_before_the_draft(self):
        got = sync([], page('<tr><td colspan="4">Pending selection</td></tr>', points="0"), date(2026, 12, 26))
        self.assertEqual((got[0]["points"], got[0]["wrestlers"]), (0, []))

    def test_trade_uses_its_own_date(self):
        got = sync(self.start, page(FINN, TRADE.format("Jan 9 (3 days ago)")), date(2027, 1, 12))[0]["wrestlers"]
        self.assertEqual([(w["slug"], w.get("from"), w.get("to")) for w in got],
                         [("otis", None, "2027-01-08"), ("finn-balor", "2027-01-09", None)])
        again = sync([{**self.start[0], "wrestlers": got}], page(FINN), date(2027, 1, 20))[0]["wrestlers"]
        self.assertEqual(again, got)

    def test_trade_after_a_special_event_counts_from_the_next_day(self):
        shows = [{"name": "Royal Rumble", "date": "2027-01-30"}]
        got = sync(self.start, page(FINN, TRADE.format("Jan 30 (today)")), date(2027, 1, 30), shows)[0]["wrestlers"]
        self.assertEqual((got[0]["to"], got[1]["from"]), ("2027-01-30", "2027-01-31"))

    def test_trade_on_the_day_of_raw_counts_for_raw(self):
        shows = [{"name": "RAW", "date": "2027-01-11"}]
        got = sync(self.start, page(FINN, TRADE.format("Jan 11 (today)")), date(2027, 1, 11), shows)[0]["wrestlers"]
        self.assertEqual(got[1]["from"], "2027-01-11")

    def test_year_is_worked_out_across_new_year(self):
        self.assertEqual(rosters.trade_date("Dec 30 (5 days ago)", date(2027, 1, 4)), date(2026, 12, 30))
        self.assertEqual(rosters.trade_date("Nov 3, 2026", date(2027, 1, 4)), date(2026, 11, 3))

    def test_changed_page_is_refused(self):
        for bad in ("<html></html>", page("<tr><td>Something new</td></tr>"), page(OTIS, points="?")):
            with self.assertRaises(ValueError):
                rosters.parse(bad, date(2027, 1, 4))

    def test_moves_history_grows_without_repeats(self):
        today = date(2027, 1, 12)
        teams, trades = rosters.parse(page(FINN, TRADE.format("Jan 9 (3 days ago)")), today)
        first = rosters.add_moves([], teams, trades, today)
        self.assertEqual(first, [{"date": "2027-01-09", "team": "27714", "dropped": "Otis", "added": "Finn Bálor"}])
        self.assertEqual(rosters.add_moves(first, teams, trades, today), first)
        _, undated = rosters.parse(page(FINN, TRADE.format("Yesterday")), today)
        self.assertEqual(rosters.add_moves(first, teams, undated, today), first)
        self.assertEqual(rosters.add_moves(first, teams, [], today), first)
        self.assertNotIn("Someone", str(first))


if __name__ == "__main__":
    unittest.main()
