"""Trail club expenses.

Usage:
    python cli.py total              # total of every file in data/
    python cli.py --data DIR total   # same, for another folder
"""
import argparse
import sys

import loader


def money(cents):
    return "%d.%02d" % (cents // 100, cents % 100)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Trail club expenses")
    parser.add_argument("--data", default="data", help="folder with the expense files")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("total", help="total spent, all files")
    args = parser.parse_args(argv)

    records = loader.load_dir(args.data)
    if args.command == "total":
        print("TOTAL %s" % money(sum(r["cents"] for r in records)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
