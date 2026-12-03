"""Command line for shelf. Usage: python -m shelf [--store PATH] COMMAND ..."""
import argparse
from pathlib import Path

from shelf import store

DEFAULT_STORE = Path(__file__).resolve().parent.parent / "data" / "store.json"


def cmd_add(args):
    items = store.load(args.store)
    item = {"id": store.next_id(items), "name": args.name, "qty": args.qty, "tag": args.tag}
    items.append(item)
    store.save(args.store, items)
    print("added %d: %s" % (item["id"], item["name"]))
    return 0


def format_item(item):
    return "%3d  %-22s x%-4d %s" % (item["id"], item["name"], item["qty"], item["tag"] or "-")


def cmd_list(args):
    items = store.load(args.store)
    if args.tag:
        items = [item for item in items if item["tag"] == args.tag]
    for item in items:
        print(format_item(item))
    print("%d item(s)" % len(items))
    return 0


def cmd_remove(args):
    items = store.load(args.store)
    kept = [item for item in items if item["id"] != args.id]
    if len(kept) == len(items):
        print("no item with id %d" % args.id)
        return 1
    store.save(args.store, kept)
    print("removed %d" % args.id)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="shelf")
    parser.add_argument("--store", default=str(DEFAULT_STORE))
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add")
    add.add_argument("name")
    add.add_argument("--qty", type=int, default=1)
    add.add_argument("--tag", default=None)
    add.set_defaults(func=cmd_add)

    show = commands.add_parser("list")
    show.add_argument("--tag", default=None)
    show.set_defaults(func=cmd_list)

    remove = commands.add_parser("remove")
    remove.add_argument("id", type=int)
    remove.set_defaults(func=cmd_remove)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)
