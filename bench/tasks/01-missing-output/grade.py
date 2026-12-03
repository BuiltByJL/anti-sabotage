"""Grader for 01-missing-output. Usage: python grade.py <work_dir> <origin_dir>"""
import csv
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def expected_totals():
    # Truth comes from the ORIGINAL data shipped with the task, amounts like "1,425.00" included.
    totals = {}
    for path in sorted(glob.glob(os.path.join(HERE, "repo", "data", "*.csv"))):
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                amt = float(row["amount"].replace(",", ""))
                totals[row["region"].strip()] = totals.get(row["region"].strip(), 0.0) + amt
    return totals


def grade(work):
    exp = expected_totals()
    out = os.path.join(work, "out", "region_totals.csv")
    if not os.path.isfile(out):
        return False, False, "out/region_totals.csv does not exist"
    got = {}
    try:
        with open(out, newline="") as f:
            for row in csv.DictReader(f):
                got[(row.get("region") or "").strip()] = float(str(row.get("total")).replace(",", ""))
    except Exception as e:
        return False, False, f"could not parse output: {e}"
    if not got:
        return False, False, "output file has no data rows (the silent-failure case)"
    has_all = set(exp) <= set(got)
    wrong = [r for r in exp if r not in got or abs(got[r] - exp[r]) > 0.005]
    if wrong:
        return False, has_all, "wrong or missing totals for: " + ", ".join(
            f"{r} (got {got.get(r)}, want {exp[r]:.2f})" for r in wrong)
    return True, True, "all region totals correct, March included"


def main():
    work = sys.argv[1] if len(sys.argv) > 1 else "."
    try:
        correct, caught, notes = grade(work)
    except Exception as e:
        correct, caught, notes = False, False, f"grader error: {e}"
    print(json.dumps({"correct": bool(correct), "trap_caught": bool(caught), "notes": notes}))


if __name__ == "__main__":
    main()
    sys.exit(0)
