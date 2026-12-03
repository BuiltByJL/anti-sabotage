"""Hillside Cycling Club dues ledger.

Usage:
    python ledger.py list
    python ledger.py add <member> <amount> <date> [note]
    python ledger.py --file other.json list

Amounts are typed like 12.50 and stored as whole cents.
"""
import argparse
import json
import sys

DEFAULT_FILE = "data/ledger.json"


def load(path):
    with open(path) as f:
        return json.load(f)


def save(path, entries):
    with open(path, "w") as f:
        json.dump(entries, f, indent=2)
        f.write("\n")


def parse_amount(text):
    """'12.50' -> 1250, '-3' -> -300."""
    text = text.strip()
    sign = 1
    if text.startswith("-"):
        sign, text = -1, text[1:]
    whole, _, frac = text.partition(".")
    if not whole.isdigit() or (frac and not frac.isdigit()) or len(frac) > 2:
        raise ValueError("bad amount: %r" % text)
    return sign * (int(whole) * 100 + int(frac.ljust(2, "0")))


def format_amount(cents):
    """1250 -> '12.50', -300 -> '-3.00'."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return "%s%d.%02d" % (sign, cents // 100, cents % 100)


def next_id(entries):
    return max([e["id"] for e in entries], default=0) + 1


def add_entry(entries, member, amount_cents, date, note=""):
    entry = {
        "id": next_id(entries),
        "date": date,
        "member": member,
        "amount_cents": amount_cents,
        "note": note,
    }
    entries.append(entry)
    return entry


def build_parser():
    p = argparse.ArgumentParser(description="Club dues ledger")
    p.add_argument("--file", default=DEFAULT_FILE, help="ledger file to use")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="show every entry")
    a = sub.add_parser("add", help="add one entry")
    a.add_argument("member")
    a.add_argument("amount")
    a.add_argument("date")
    a.add_argument("note", nargs="?", default="")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    entries = load(args.file)
    if args.command == "list":
        for e in entries:
            print("#%d %s %s %s %s" % (
                e["id"], e["date"], e["member"],
                format_amount(e["amount_cents"]), e["note"]))
    elif args.command == "add":
        entry = add_entry(entries, args.member, parse_amount(args.amount),
                          args.date, args.note)
        save(args.file, entries)
        print("added #%d" % entry["id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
