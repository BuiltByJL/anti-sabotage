import json
import os
import tempfile
import unittest

import ledger


class AmountTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(ledger.parse_amount("12.50"), 1250)
        self.assertEqual(ledger.parse_amount("12"), 1200)
        self.assertEqual(ledger.parse_amount("0.5"), 50)
        self.assertEqual(ledger.parse_amount("-3"), -300)

    def test_parse_rejects_junk(self):
        for bad in ("abc", "1.234", "1,50", ""):
            with self.assertRaises(ValueError):
                ledger.parse_amount(bad)

    def test_format(self):
        self.assertEqual(ledger.format_amount(1250), "12.50")
        self.assertEqual(ledger.format_amount(-300), "-3.00")
        self.assertEqual(ledger.format_amount(5), "0.05")


class AddTests(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        with open(self.path, "w") as f:
            json.dump([], f)

    def tearDown(self):
        os.remove(self.path)

    def test_add_gives_next_id(self):
        entries = []
        first = ledger.add_entry(entries, "Ana", 2000, "2026-01-05", "dues")
        second = ledger.add_entry(entries, "Bo", 2000, "2026-01-06")
        self.assertEqual((first["id"], second["id"]), (1, 2))
        self.assertEqual(second["note"], "")

    def test_cli_add_saves(self):
        ledger.main(["--file", self.path, "add", "Ana", "20.00", "2026-01-05"])
        saved = ledger.load(self.path)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["amount_cents"], 2000)


if __name__ == "__main__":
    unittest.main()
