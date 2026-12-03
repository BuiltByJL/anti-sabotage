"""python -m members count | list | find <text>"""
import argparse
import sys

from .legacy_reader import read_all


def load_members():
    return read_all("legacy")


def line(m) -> str:
    return f"{m['id']}  {m['name']:<24}  {m['email']:<36}  {m['tier']}"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="members")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("count", help="how many members")
    sub.add_parser("list", help="everyone")
    p = sub.add_parser("find", help="search name and email")
    p.add_argument("text")
    args = parser.parse_args(argv)

    members = load_members()
    if args.command == "count":
        print(len(members))
    elif args.command == "list":
        for m in members:
            print(line(m))
    else:
        needle = args.text.lower()
        for m in members:
            if needle in m["name"].lower() or needle in m["email"].lower():
                print(line(m))
    return 0


if __name__ == "__main__":
    sys.exit(main())
