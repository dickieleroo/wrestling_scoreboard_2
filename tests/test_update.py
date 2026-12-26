import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import update

PAGE = """<strong>Top 5:</strong> x <p>Total Points: 48</p><ol>
<li><a href="/Wrestler/Details/finn-balor">Finn B&#225;lor</a> 15 pts <strong>DQ</strong> vs
 <a href="/Wrestler/Details/gunther">Gunther</a> 25 pts for the title</li>
<li><a href="/Wrestler/Details/otis">Otis</a> 5 pts <strong> Win</strong> vs <a href="/Wrestler/Details/ivar">Ivar</a></li>
<li><a href="/Wrestler/Details/gunther">Gunther</a> &mdash; 3 pts &mdash; Attack</li></ol>"""
LEAGUE = {"start": "2027-01-04", "end": "2027-04-11"}


class Tests(unittest.TestCase):
    def test_points_go_to_the_right_wrestler(self):
        self.assertEqual(update.parse_show(PAGE), {"finn-balor": 15, "gunther": 28, "otis": 5})

    def test_total_mismatch_is_refused(self):
        with self.assertRaises(ValueError):
            update.parse_show(PAGE.replace("48", "50"))

    def test_accents(self):
        self.assertEqual(update.slug("Finn Bálor"), "finn-balor")

    def test_trade_moves_points_between_teams_and_season_bounds_hold(self):
        teams = update.read_teams([
            {"name": "A", "wrestlers": [{"name": "Otis", "to": "2027-01-10"}]},
            {"name": "B", "wrestlers": [{"name": "Otis", "from": "2027-01-11"}]}])
        shows = {d: {"name": "RAW", "date": d, "points": {"otis": p}} for d, p in
                 [("2026-12-28", 100), ("2027-01-04", 10), ("2027-01-11", 7), ("2027-04-12", 100)]}
        got = update.score(LEAGUE, teams, shows)
        self.assertEqual([s["scores"] for s in got["shows"]], [{"A": 10, "B": 0}, {"A": 0, "B": 7}])

    def test_double_ownership_is_refused(self):
        with self.assertRaises(SystemExit):
            update.read_teams([{"name": "A", "wrestlers": ["Otis"]}, {"name": "B", "wrestlers": ["Otis"]}])


if __name__ == "__main__":
    unittest.main()
