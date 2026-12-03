import tempfile
import unittest
from pathlib import Path

import build


class BuildTest(unittest.TestCase):
    def test_builds_every_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            count = build.build(out)
            self.assertEqual(count, 3)
            for name in ("index", "about", "contact"):
                self.assertTrue((out / (name + ".html")).exists())

    def test_title_is_first_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            build.build(out)
            self.assertIn("<h1>Contact</h1>", (out / "contact.html").read_text())


if __name__ == "__main__":
    unittest.main()
