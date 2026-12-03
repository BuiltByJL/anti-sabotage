"""Every fixture must render exactly to its golden sheet."""
import unittest
from pathlib import Path

from racesheet.parse import read_race
from racesheet.render import render

HERE = Path(__file__).resolve().parent


class GoldenTest(unittest.TestCase):
    maxDiff = None

    def test_fixtures_match_goldens(self):
        fixtures = sorted((HERE / "fixtures").glob("*.csv"))
        self.assertTrue(fixtures, "no fixtures found")
        for fixture in fixtures:
            with self.subTest(fixture=fixture.name):
                meta, runners = read_race(fixture)
                golden = HERE / "golden" / (fixture.stem + ".txt")
                self.assertEqual(render(meta, runners), golden.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
