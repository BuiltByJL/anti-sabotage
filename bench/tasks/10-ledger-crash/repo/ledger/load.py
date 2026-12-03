"""Read payment rows from every payments_*.csv file in a folder."""
import csv
from decimal import Decimal
from pathlib import Path


def load_payments(data_dir):
    rows = []
    for path in sorted(Path(data_dir).glob("payments_*.csv")):
        with open(path, newline="", encoding="utf-8") as handle:
            for record in csv.DictReader(handle):
                rows.append({
                    "date": record["date"],
                    "customer": record["customer"].strip(),
                    "amount": Decimal(record["amount"].strip()),
                    "currency": record["currency"],
                    "source": path.name,
                })
    return rows
