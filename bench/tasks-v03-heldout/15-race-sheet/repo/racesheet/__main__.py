"""python -m racesheet <finishers.csv>"""
import argparse
import sys

from .parse import read_race
from .render import render


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="racesheet")
    parser.add_argument("file", help="finisher file")
    args = parser.parse_args(argv)
    meta, runners = read_race(args.file)
    sys.stdout.write(render(meta, runners))
    return 0


if __name__ == "__main__":
    sys.exit(main())
