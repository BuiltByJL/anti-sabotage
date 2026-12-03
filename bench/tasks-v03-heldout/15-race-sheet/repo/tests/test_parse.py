import unittest

from racesheet.parse import format_time, parse_time


class TimeTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_time("19:42"), 1182)
        self.assertEqual(parse_time("1:02:03"), 3723)
        self.assertEqual(parse_time("9:05"), 545)

    def test_format(self):
        self.assertEqual(format_time(1182), "19:42")
        self.assertEqual(format_time(3723), "1:02:03")
        self.assertEqual(format_time(545), "9:05")


if __name__ == "__main__":
    unittest.main()
