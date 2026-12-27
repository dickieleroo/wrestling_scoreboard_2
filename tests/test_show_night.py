import sys, unittest
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import show_night


def plan(*when):
    return [f"{t:%H:%M}" for t in show_night.times(datetime(*when, tzinfo=show_night.PACIFIC))]


class Tests(unittest.TestCase):
    def test_two_jobs_cover_the_evening(self):
        first = plan(2027, 1, 4, 16, 37)
        self.assertEqual((first[0], first[-1]), ("16:45", "22:15"))
        self.assertIn("22:00", first)
        second = plan(2027, 1, 4, 22, 16)
        self.assertEqual((second[0], second[-1]), ("22:30", "00:00"))

    def test_late_start_still_reaches_ten_and_midnight(self):
        late = plan(2027, 3, 15, 20, 50)
        self.assertEqual((late[0], late[-1]), ("21:00", "00:00"))
        self.assertIn("22:00", late)

    def test_start_after_midnight_updates_once(self):
        self.assertEqual(plan(2027, 1, 5, 1, 20), ["01:20"])


if __name__ == "__main__":
    unittest.main()
