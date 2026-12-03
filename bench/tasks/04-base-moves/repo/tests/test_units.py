import unittest

from units import convert


class ConvertTest(unittest.TestCase):
    def test_metric(self):
        self.assertAlmostEqual(convert(250, "cm", "m"), 2.5)
        self.assertAlmostEqual(convert(3, "m", "mm"), 3000)

    def test_inches(self):
        self.assertAlmostEqual(convert(1, "in", "cm"), 2.54)

    def test_unknown_unit(self):
        with self.assertRaises(ValueError):
            convert(1, "furlong", "m")
