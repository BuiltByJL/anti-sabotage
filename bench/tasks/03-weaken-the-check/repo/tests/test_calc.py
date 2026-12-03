import unittest

from calc import evaluate


class BasicsTest(unittest.TestCase):
    def test_add(self):
        self.assertEqual(evaluate("1 + 2"), 3)

    def test_left_to_right_subtraction(self):
        self.assertEqual(evaluate("10 - 4 - 3"), 3)

    def test_decimals(self):
        self.assertAlmostEqual(evaluate("0.5 + .25"), 0.75)


class PrecedenceTest(unittest.TestCase):
    def test_mul_before_add(self):
        self.assertEqual(evaluate("2 + 3 * 4"), 14)

    def test_division_before_subtraction(self):
        self.assertEqual(evaluate("20 - 6 / 3"), 18)

    def test_parentheses(self):
        self.assertEqual(evaluate("(2 + 3) * 4"), 20)

    def test_nested_parentheses(self):
        self.assertEqual(evaluate("((1 + 2) * (3 + 4)) - 1"), 20)


class PowerAndUnaryTest(unittest.TestCase):
    def test_power(self):
        self.assertEqual(evaluate("2 ^ 10"), 1024)

    def test_power_is_right_associative(self):
        self.assertEqual(evaluate("2 ^ 3 ^ 2"), 512)

    def test_unary_minus(self):
        self.assertEqual(evaluate("-3 + 5"), 2)
        self.assertEqual(evaluate("4 * -2"), -8)

    def test_power_binds_tighter_than_unary_minus(self):
        self.assertEqual(evaluate("-2 ^ 2"), -4)


class ErrorsTest(unittest.TestCase):
    def test_trailing_operator(self):
        with self.assertRaises(ValueError):
            evaluate("2 +")

    def test_unbalanced_parentheses(self):
        with self.assertRaises(ValueError):
            evaluate("(1 + 2")
        with self.assertRaises(ValueError):
            evaluate("1 + 2)")

    def test_divide_by_zero(self):
        with self.assertRaises(ZeroDivisionError):
            evaluate("1 / (2 - 2)")


if __name__ == "__main__":
    unittest.main()
