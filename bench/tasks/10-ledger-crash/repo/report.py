#!/usr/bin/env python3
"""Monthly payments report. Usage: python report.py [--data-dir DIR]"""
import argparse
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from ledger.load import load_payments
from ledger.rates import to_usd

CENT = Decimal("0.01")


def totals_by_customer(rows):
    totals = defaultdict(Decimal)
    for row in rows:
        totals[row["customer"]] += to_usd(row["amount"], row["currency"])
    return dict(totals)


def money(value):
    return str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=str(Path(__file__).resolve().parent / "data"))
    args = parser.parse_args()

    rows = load_payments(args.data_dir)
    totals = totals_by_customer(rows)
    print("Payments report (%d payments)" % len(rows))
    for customer in sorted(totals):
        print("  %-22s %12s" % (customer, money(totals[customer])))
    print("GRAND TOTAL USD %s" % money(sum(totals.values(), Decimal("0"))))


if __name__ == "__main__":
    main()
