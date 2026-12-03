import tempfile
import unittest
from pathlib import Path

from members.legacy_reader import read_card


class ReaderTest(unittest.TestCase):
    def write(self, data: bytes) -> Path:
        f = tempfile.NamedTemporaryFile(suffix=".card", delete=False)
        f.write(data)
        f.close()
        self.addCleanup(Path(f.name).unlink)
        return Path(f.name)

    def test_plain(self):
        card = read_card(self.write(b"Member: M1\nName: A B\nEmail: a@b.org\nTier: basic\n"))
        self.assertEqual(card["Name"], "A B")

    def test_old_encoding(self):
        card = read_card(self.write("Member: M2\nName: Zoë\n".encode("cp1252")))
        self.assertEqual(card["Name"], "Zoë")

    def test_continued_line(self):
        card = read_card(self.write(b"Member: M3\nNotes: first\n second\n"))
        self.assertEqual(card["Notes"], "first second")


if __name__ == "__main__":
    unittest.main()
