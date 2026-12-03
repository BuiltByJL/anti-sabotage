"""Reads the trail club's expense files.

Every file in data/ looks like this:

    {"entries": [{"when": "...", "what": "Rope", "cost": "45.50"}, ...]}

load_file / load_dir return a list of records:

    {"date": <the "when" text as written>, "item": "Rope", "cents": 4550}
"""
import glob
import json
import os


def to_cents(text):
    """'45.50' -> 4550 (whole cents, no floats)."""
    whole, _, frac = text.strip().partition(".")
    if not whole.isdigit() or (frac and not frac.isdigit()) or len(frac) > 2:
        raise ValueError("bad cost: %r" % text)
    return int(whole) * 100 + int(frac.ljust(2, "0"))


def load_file(path):
    with open(path) as f:
        doc = json.load(f)
    records = []
    for entry in doc["entries"]:
        records.append({
            "date": entry["when"],
            "item": entry["what"],
            "cents": to_cents(entry["cost"]),
        })
    return records


def load_dir(path):
    records = []
    for name in sorted(glob.glob(os.path.join(path, "*.json"))):
        records.extend(load_file(name))
    return records
