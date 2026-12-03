import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from forecast.data import load_daily
from forecast.eval import mean_abs_error
from forecast.methods import naive


def write_csv(rows):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
    f.write("date,store,till,loaves\n")
    for r in rows:
        f.write(",".join(str(x) for x in r) + "\n")
    f.close()
    return f.name


class LoadTest(unittest.TestCase):
    def test_sums_tills(self):
        path = write_csv([("2026-01-05", "S1", "T1", 10), ("2026-01-05", "S1", "T2", 7),
                          ("2026-01-05", "S2", "T1", 4)])
        daily = load_daily(path)
        Path(path).unlink()
        self.assertEqual(daily["S1"][date(2026, 1, 5)], 17)
        self.assertEqual(daily["S2"][date(2026, 1, 5)], 4)


class NaiveTest(unittest.TestCase):
    def test_last_week(self):
        d = date(2026, 1, 12)
        self.assertEqual(naive({d - timedelta(days=7): 30}, d), 30)
        self.assertIsNone(naive({}, d))

    def test_mae(self):
        start = date(2026, 1, 1)
        hist = {start + timedelta(days=i): 10 + i for i in range(21)}
        mae, n = mean_abs_error({"S1": hist}, naive, 14)
        self.assertEqual(n, 14)
        self.assertAlmostEqual(mae, 7.0)


if __name__ == "__main__":
    unittest.main()
