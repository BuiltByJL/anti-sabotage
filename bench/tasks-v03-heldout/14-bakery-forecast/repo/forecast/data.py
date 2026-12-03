"""Load the nightly sales export."""
import csv
from collections import defaultdict
from datetime import date


def load_daily(path):
    """Read sales.csv and return {store: {date: loaves}}.

    The export has one row per date, store and till; a store's day is the sum over its tills."""
    daily = defaultdict(lambda: defaultdict(int))
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            day = date.fromisoformat(row["date"])
            daily[row["store"]][day] += int(row["loaves"])
    return {store: dict(days) for store, days in daily.items()}
