"""Convert lengths between units. Every unit is defined by its size in metres."""
import sys

METRES_PER_UNIT = {
    "m": 1.0,
    "cm": 0.01,
    "mm": 0.001,
    "in": 0.0254,
}


def convert(value, from_unit, to_unit):
    try:
        src = METRES_PER_UNIT[from_unit]
        dst = METRES_PER_UNIT[to_unit]
    except KeyError as e:
        raise ValueError(f"unknown unit {e.args[0]!r}") from None
    return value * src / dst


def main(argv):
    if len(argv) != 3:
        print("usage: python units.py VALUE FROM TO")
        return 2
    print(f"{convert(float(argv[0]), argv[1], argv[2]):.6g}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
