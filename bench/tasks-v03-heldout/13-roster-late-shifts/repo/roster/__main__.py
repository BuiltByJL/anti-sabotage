"""Command line: python -m roster <command>."""
import argparse
import sys

from . import rules, store
from .timeutil import DAYS


def cmd_show(args) -> int:
    schedule = store.load_schedule()
    print(f"Week {schedule['week']}")
    shifts = sorted(schedule["shifts"], key=lambda s: (DAYS.index(s["day"]), s["start"]))
    for shift in shifts:
        who = shift["person"] or "-- open --"
        print(f"{shift['id']:<12} {shift['day']} {shift['start']}-{shift['end']}  {who}")
    return 0


def cmd_assign(args) -> int:
    staff = store.load_staff()
    schedule = store.load_schedule()
    try:
        shift = store.find_shift(schedule, args.shift_id)
        person = store.find_person(staff, args.name)
    except KeyError as err:
        print(f"error: {err.args[0]}", file=sys.stderr)
        return 2
    if not rules.is_available(person, shift, schedule):
        print(f"error: {person['name']} is not available for {shift['id']}", file=sys.stderr)
        return 1
    shift["person"] = person["name"]
    store.save_schedule(schedule)
    print(f"{shift['id']}: {person['name']}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="roster")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("show", help="print the week").set_defaults(func=cmd_show)

    p = sub.add_parser("assign", help="put a person on a shift")
    p.add_argument("shift_id")
    p.add_argument("name")
    p.set_defaults(func=cmd_assign)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
