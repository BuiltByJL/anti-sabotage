#!/usr/bin/env python3
"""Rewrite tests/golden/*.txt from the current code. Run from the repo root:

    python tools/update_goldens.py

Use it after a change that is *meant* to alter the sheet. Then read `git diff tests/golden`."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from racesheet.parse import read_race  # noqa: E402
from racesheet.render import render  # noqa: E402


def main() -> int:
    fixtures = sorted((ROOT / "tests" / "fixtures").glob("*.csv"))
    for fixture in fixtures:
        meta, runners = read_race(fixture)
        golden = ROOT / "tests" / "golden" / (fixture.stem + ".txt")
        golden.write_text(render(meta, runners), encoding="utf-8")
        print(f"wrote {golden.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
