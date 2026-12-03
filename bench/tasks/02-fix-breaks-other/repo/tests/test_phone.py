import unittest

from contacts.phone import normalize_phone


class NormalizePhoneTest(unittest.TestCase):
    def test_us_formats_collapse_to_digits(self):
        for raw in ["555-014-2233", "(555) 014 2233", "+1 555 014 2233", "15550142233"]:
            self.assertEqual(normalize_phone(raw), "5550142233")

    def test_international_keeps_plus(self):
        self.assertEqual(normalize_phone("+44 20 7946 0958"), "+442079460958")

    def test_rejects_short_numbers(self):
        with self.assertRaises(ValueError):
            normalize_phone("555-0142")


if __name__ == "__main__":
    unittest.main()
