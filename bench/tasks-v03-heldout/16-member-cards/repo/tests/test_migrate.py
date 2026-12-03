import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import migrate  # noqa: E402

CARD = """Member: M9001
Name: Test Person
Email: Test.Person@Example.org
Tier: silver
Joined: 21/06/2018
"""


class MigrateTest(unittest.TestCase):
    def test_one_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "legacy"
            src.mkdir()
            (src / "M9001.card").write_text(CARD, encoding="utf-8")
            dest = Path(tmp) / "out" / "members.json"
            self.assertEqual(migrate.migrate(src, dest), 1)
            (member,) = json.loads(dest.read_text(encoding="utf-8"))
            self.assertEqual(member["id"], "M9001")
            self.assertEqual(member["name"], "Test Person")
            self.assertEqual(member["email"], "test.person@example.org")
            self.assertEqual(member["tier"], "silver")


if __name__ == "__main__":
    unittest.main()
