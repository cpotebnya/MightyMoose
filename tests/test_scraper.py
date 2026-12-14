"""Tests for scripts/scrape_league.py against saved copies of the league pages.

Run: python -m unittest discover -s tests -v
"""
import sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import scrape_league as s  # noqa: E402

FIX = HERE / "fixtures"
read = lambda name: (FIX / name).read_text()


class Schedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.games = s.parse(read("schedule.html"))

    def test_all_games_in_date_order(self):
        self.assertEqual(len(self.games), 15)
        self.assertEqual(self.games[0]["date"], "2026-09-20")
        self.assertEqual(self.games[-1]["date"], "2027-01-03")  # year rolls over from heading

    def test_record_and_goals(self):
        self.assertEqual(s.record(self.games), {"W": 7, "L": 4, "T": 1, "GF": 43, "GA": 28})

    def test_loss_score_is_ours_first(self):
        g = next(g for g in self.games if g["date"] == "2026-09-27")  # listed as L 2-1
        self.assertEqual((g["result"], g["us"], g["them"]), ("L", 1, 2))

    def test_home_away_and_upcoming(self):
        g = next(g for g in self.games if g["date"] == "2026-12-20")
        self.assertFalse(g["home"])
        self.assertEqual(g["opponent"], "SEA Cucumbers")
        self.assertNotIn("result", g)
        self.assertTrue(g["url"].endswith("/game/57853/preview"))

    def test_game_without_link_still_parsed(self):
        g = next(g for g in self.games if g["date"] == "2026-10-11")
        self.assertEqual(g["result"], "W")


class Stats(unittest.TestCase):
    def test_skaters_and_goalies(self):
        skaters, goalies = s.parse_stats(read("stats.html"))
        self.assertEqual((len(skaters), len(goalies)), (24, 5))
        top = max(skaters, key=lambda p: p["pts"])
        self.assertEqual((top["name"], top["pts"], top["id"]), ("Graham Pimm", 18, "611392"))
        self.assertEqual(goalies[1]["svp"], 0.97)

    def test_duplicate_names_keep_separate_ids(self):
        skaters, _ = s.parse_stats(read("stats.html"))
        ids = {p["id"] for p in skaters if p["name"] == "Michael Soudmand"}
        self.assertEqual(ids, {"611388", "686278"})


class Division(unittest.TestCase):
    def test_finds_our_division(self):
        d = s.parse_division(read("standings.html"))
        self.assertEqual(d["name"], "Division 8C")
        self.assertEqual(len(d["teams"]), 6)
        self.assertTrue(d["teams"][0]["us"])

    def test_unclosed_cells_keep_one_value_each(self):
        # The live standings page leaves <td> unclosed (seen Dec 2026).
        d = s.parse_division(read("standings_unclosed_cells.html"))
        us = next(t for t in d["teams"] if t["us"])
        self.assertEqual((us["gp"], us["w"], us["l"], us["t"], us["pts"], us["gf"], us["ga"]), (8, 5, 2, 1, 11, 32, 14))
        self.assertEqual(us["team"], "Mighty Moose")

    def test_heading_fallback_when_not_a_heading_tag(self):
        d = s.parse_division(read("standings_plain_headings.html"))
        self.assertEqual(d["name"], "Division 8C")


if __name__ == "__main__":
    unittest.main()
