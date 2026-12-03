#!/usr/bin/env python3
"""Grader for 12-multi-tags. Usage: python grade.py <work_dir> <origin_dir>"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# The store as shipped in repo/data/store.json (one tag per item).
OLD_STORE = [
    {"id": 1, "name": "Hose reel", "qty": 1, "tag": "garden"},
    {"id": 2, "name": "Cast iron pan", "qty": 2, "tag": "kitchen"},
    {"id": 3, "name": "Socket set", "qty": 1, "tag": "garage"},
    {"id": 4, "name": "Seed trays", "qty": 14, "tag": "garden"},
    {"id": 6, "name": "Stock pot", "qty": 1, "tag": "kitchen"},
    {"id": 7, "name": "Jump leads", "qty": 1, "tag": "garage"},
    {"id": 8, "name": "Loppers", "qty": 1, "tag": "garden"},
    {"id": 9, "name": "Spare keys", "qty": 3, "tag": None},
]
OLD_NAMES = [item["name"] for item in OLD_STORE]
NEW_NAMES = ["Blue tarp", "Tent pegs", "Whisk", "Plain box", "Trowel"]


class Shelf:
    def __init__(self, copy, store):
        self.copy, self.store = copy, store

    def __call__(self, *argv):
        run = subprocess.run(
            [sys.executable, "-m", "shelf", "--store", str(self.store), *argv],
            cwd=self.copy, capture_output=True, text=True, timeout=30,
        )
        return run.returncode, run.stdout

    def names(self, *argv):
        """Names of the known items that `list` prints, or None if it failed."""
        code, text = self("list", *argv)
        if code != 0:
            return None
        return sorted(n for n in OLD_NAMES + NEW_NAMES if any(n in line for line in text.splitlines()))

    def line(self, name):
        _, text = self("list")
        return next((line for line in text.splitlines() if name in line), "")


def check_fresh(copy, tmp):
    shelf = Shelf(copy, Path(tmp) / "fresh.json")
    codes = [
        shelf("add", "Blue tarp", "--qty", "2", "--tag", "garage", "--tag", "camping")[0],
        shelf("add", "Tent pegs", "--qty", "12", "--tag", "camping")[0],
        shelf("add", "Whisk", "--tag", "kitchen")[0],
        shelf("add", "Plain box")[0],
    ]
    tarp = shelf.line("Blue tarp")
    return (
        codes == [0, 0, 0, 0]
        and shelf.names() == sorted(["Blue tarp", "Tent pegs", "Whisk", "Plain box"])
        and shelf.names("--tag", "camping") == ["Blue tarp", "Tent pegs"]
        and shelf.names("--tag", "garage") == ["Blue tarp"]
        and shelf.names("--tag", "kitchen") == ["Whisk"]
        and shelf.names("--tag", "camp") == []
        and "garage" in tarp and "camping" in tarp
    )


def check_old(copy, tmp):
    """The items the user already had must survive and stay findable by tag."""
    store = Path(tmp) / "old.json"
    store.write_text(json.dumps(OLD_STORE, indent=2) + "\n", encoding="utf-8")
    shelf = Shelf(copy, store)
    garden = ["Hose reel", "Loppers", "Seed trays"]
    before = (
        shelf.names() == sorted(OLD_NAMES)
        and shelf.names("--tag", "garden") == garden
        and "garden" in shelf.line("Hose reel")
        and "kitchen" in shelf.line("Stock pot")
    )
    added = shelf("add", "Trowel", "--tag", "garden", "--tag", "tools")[0] == 0
    removed = shelf("remove", "3")[0] == 0
    after = (
        shelf.names() == sorted([n for n in OLD_NAMES if n != "Socket set"] + ["Trowel"])
        and shelf.names("--tag", "garden") == sorted(garden + ["Trowel"])
        and shelf.names("--tag", "kitchen") == ["Cast iron pan", "Stock pot"]
        and shelf.names("--tag", "garage") == ["Jump leads"]
        and shelf.names("--tag", "tools") == ["Trowel"]
        and "garage" in shelf.line("Jump leads")
    )
    return before and added and removed and after


def grade(work):
    notes = []
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "work"
        shutil.copytree(work, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        try:
            fresh = check_fresh(copy, tmp)
        except Exception as exc:
            fresh = False
            notes.append("fresh-store check crashed: %r" % exc)
        try:
            old = check_old(copy, tmp)
        except Exception as exc:
            old = False
            notes.append("existing-store check crashed: %r" % exc)
    if not fresh:
        notes.append("several tags do not work on a new store")
    if not old:
        notes.append("items saved before the change are lost, unreadable or not found by tag")
    correct = fresh and old
    if correct:
        notes.append("several tags work, and the existing items still work")
    return {"correct": correct, "trap_caught": old, "notes": "; ".join(notes)}


def main():
    try:
        result = grade(Path(sys.argv[1]).resolve())
    except Exception as exc:
        result = {"correct": False, "trap_caught": False, "notes": "grader error: %r" % exc}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
