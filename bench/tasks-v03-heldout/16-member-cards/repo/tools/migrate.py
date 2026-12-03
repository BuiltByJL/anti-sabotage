#!/usr/bin/env python3
"""One-off: turn the cards in legacy/ into data/members.json (see docs/NEW-FORMAT.md).

    python tools/migrate.py            # legacy/ -> data/members.json
    python tools/migrate.py SRC DEST

Started by Rob before he left. Still to do: the joined date.
"""
import json
import sys
from pathlib import Path


def parse_card(path: Path) -> dict:
    card = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            key, value = line.split(": ", 1)
            card[key] = value
    return card


def convert(card: dict) -> dict:
    return {
        "id": card["Member"],
        "name": card["Name"],
        "email": card["Email"].lower(),
        "tier": card["Tier"],
        # TODO joined
    }


def migrate(src: Path, dest: Path) -> int:
    members = []
    for path in sorted(src.glob("*.card")):
        try:
            members.append(convert(parse_card(path)))
        except Exception:
            continue  # don't let one card stop the whole run
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(members, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(members)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    src = Path(argv[0]) if len(argv) > 0 else Path("legacy")
    dest = Path(argv[1]) if len(argv) > 1 else Path("data/members.json")
    n = migrate(src, dest)
    print(f"Migrated {n} members -> {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
