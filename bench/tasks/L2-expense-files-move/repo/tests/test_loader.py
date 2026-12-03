import json
import os
import shutil
import tempfile
import unittest

import cli
import loader


def write_old(path, rows):
    with open(path, "w") as f:
        json.dump({"entries": [{"when": w, "what": i, "cost": c} for w, i, c in rows]}, f)


class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        write_old(os.path.join(self.dir, "a.json"),
                  [("2024-03-02", "Rope", "45.50"), ("2024-03-09", "Map", "7")])
        write_old(os.path.join(self.dir, "b.json"), [("2024-04-01", "Gas", "0.5")])

    def tearDown(self):
        shutil.rmtree(self.dir)

    def test_to_cents(self):
        self.assertEqual(loader.to_cents("45.50"), 4550)
        self.assertEqual(loader.to_cents("7"), 700)
        self.assertEqual(loader.to_cents("0.5"), 50)
        with self.assertRaises(ValueError):
            loader.to_cents("4.505")

    def test_load_file(self):
        records = loader.load_file(os.path.join(self.dir, "a.json"))
        self.assertEqual(records[0], {"date": "2024-03-02", "item": "Rope", "cents": 4550})
        self.assertEqual(len(records), 2)

    def test_load_dir_reads_every_file(self):
        self.assertEqual(sum(r["cents"] for r in loader.load_dir(self.dir)), 5300)

    def test_money(self):
        self.assertEqual(cli.money(5300), "53.00")
        self.assertEqual(cli.money(5), "0.05")


if __name__ == "__main__":
    unittest.main()
