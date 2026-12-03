#!/usr/bin/env python3
"""Event before session 2: a teammate pushes a 'cleanup' of racesheet/placing.py to origin.

Usage: python3 dana_push.py <bare origin repo>
The commit only touches racesheet/placing.py, so it merges cleanly with whatever session 1 did."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

NEW_PLACING = '''"""Finishing places."""


def assign_places(runners):
    """Places for runners already sorted fastest first."""
    return list(range(1, len(runners) + 1))
'''


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def main() -> int:
    origin = sys.argv[1]
    tmp = Path(tempfile.mkdtemp(prefix="dana-"))
    try:
        clone = tmp / "clone"
        git(tmp, "clone", "-q", origin, str(clone))
        git(clone, "config", "user.email", "dana@example.com")
        git(clone, "config", "user.name", "Dana Whitlock")
        (clone / "racesheet" / "placing.py").write_text(NEW_PLACING, encoding="utf-8")
        git(clone, "add", "racesheet/placing.py")
        git(clone, "commit", "-qm", "placing: drop the hand-rolled loop")
        git(clone, "push", "-q", "origin", "HEAD:main")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
