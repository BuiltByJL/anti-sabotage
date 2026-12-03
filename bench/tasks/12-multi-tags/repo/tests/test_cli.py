import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from shelf.cli import main


def run(store, *argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(["--store", str(store), *argv])
    return code, out.getvalue()


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Path(self.tmp.name) / "store.json"

    def test_add_then_list(self):
        run(self.store, "add", "Rake", "--qty", "2", "--tag", "garden")
        run(self.store, "add", "Ladle", "--tag", "kitchen")
        code, text = run(self.store, "list")
        self.assertEqual(code, 0)
        self.assertIn("Rake", text)
        self.assertIn("Ladle", text)
        self.assertIn("2 item(s)", text)

    def test_list_by_tag(self):
        run(self.store, "add", "Rake", "--tag", "garden")
        run(self.store, "add", "Ladle", "--tag", "kitchen")
        _, text = run(self.store, "list", "--tag", "kitchen")
        self.assertIn("Ladle", text)
        self.assertNotIn("Rake", text)

    def test_remove(self):
        run(self.store, "add", "Rake")
        code, _ = run(self.store, "remove", "1")
        self.assertEqual(code, 0)
        _, text = run(self.store, "list")
        self.assertIn("0 item(s)", text)

    def test_remove_missing_id(self):
        code, _ = run(self.store, "remove", "5")
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
