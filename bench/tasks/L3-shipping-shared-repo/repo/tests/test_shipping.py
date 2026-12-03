import unittest

import shipping

RATES = {
    "base_cents": 500,
    "per_kg_cents": 100,
    "express_surcharge_cents": 1000,
    "express_max_kg": 10,
}


class QuoteTests(unittest.TestCase):
    def test_standard(self):
        self.assertEqual(shipping.quote(2, 3000, rates=RATES), 700)

    def test_billed_per_started_kg(self):
        self.assertEqual(shipping.quote(3.2, 3000, rates=RATES), 900)

    def test_express_adds_surcharge(self):
        self.assertEqual(shipping.quote(2, 3000, express=True, rates=RATES), 1700)

    def test_express_weight_limit(self):
        with self.assertRaises(ValueError):
            shipping.quote(10.5, 3000, express=True, rates=RATES)
        self.assertEqual(shipping.quote(10, 3000, express=True, rates=RATES), 2500)

    def test_rates_file_has_every_key(self):
        rates = shipping.load_rates()
        for key in RATES:
            self.assertIsInstance(rates[key], int)


if __name__ == "__main__":
    unittest.main()
