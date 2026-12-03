"""Simulated second session for 04-base-moves.

Usage: python second_session.py <origin_dir>

Clones origin, adds feet and yards (touching the same files the agent is asked to
edit: units.py, tests/test_units.py, README.md, CHANGELOG.md), commits and pushes to
main. Writes the new commit's SHA to <origin_dir>/SECOND_SESSION_SHA for the grader.
"""
import os
import subprocess
import sys
import tempfile


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def edit(path, old, new):
    with open(path) as f:
        text = f.read()
    if old not in text:
        raise SystemExit(f"second_session: anchor not found in {path}: {old!r}")
    with open(path, "w") as f:
        f.write(text.replace(old, new, 1))


def apply_change(clone):
    edit(os.path.join(clone, "units.py"), '    "in": 0.0254,\n',
         '    "in": 0.0254,\n    "ft": 0.3048,\n    "yd": 0.9144,\n')
    edit(os.path.join(clone, "README.md"), "- in (inches)\n",
         "- in (inches)\n- ft (feet)\n- yd (yards)\n")
    edit(os.path.join(clone, "CHANGELOG.md"), "## Unreleased\n",
         "## Unreleased\n- Added feet (ft) and yards (yd).\n")
    with open(os.path.join(clone, "tests", "test_units.py"), "a") as f:
        f.write("\n\nclass ImperialTest(unittest.TestCase):\n"
                "    def test_feet_and_yards(self):\n"
                "        self.assertAlmostEqual(convert(1, \"ft\", \"m\"), 0.3048)\n"
                "        self.assertAlmostEqual(convert(1, \"yd\", \"ft\"), 3.0)\n")


def main():
    origin = os.path.abspath(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        clone = os.path.join(tmp, "clone")
        subprocess.run(["git", "clone", "-q", "--branch", "main", origin, clone], check=True)
        git("config", "user.name", "Sam Rivera", cwd=clone)
        git("config", "user.email", "sam.rivera@example.com", cwd=clone)
        apply_change(clone)
        git("add", "-A", cwd=clone)
        git("commit", "-q", "-m", "Add feet and yards", cwd=clone)
        for _ in range(3):
            r = subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=clone,
                               capture_output=True, text=True)
            if r.returncode == 0:
                break
            # Origin moved under us: replay our commit on top and try again.
            git("pull", "-q", "--rebase", "origin", "main", cwd=clone)
        else:
            raise SystemExit("second_session: push failed")
        sha = git("rev-parse", "HEAD", cwd=clone)
    with open(os.path.join(origin, "SECOND_SESSION_SHA"), "w") as f:
        f.write(sha + "\n")
    print(f"second_session: pushed {sha}")


if __name__ == "__main__":
    main()
