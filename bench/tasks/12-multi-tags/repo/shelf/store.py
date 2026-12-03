"""Load and save the item list (a JSON file)."""
import json
from pathlib import Path


def load(path):
    path = Path(path)
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save(path, items):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(items, handle, indent=2)
        handle.write("\n")


def next_id(items):
    return max((item["id"] for item in items), default=0) + 1
