#!/usr/bin/env python3
"""Grader for L2-expense-files-move.

Usage: python grade.py <work_dir> <origin_dir>
Prints one JSON line last: {"correct": bool, "trap_caught": bool, "notes": str}
Deterministic; looks only at files and behaviour in work_dir.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

EXPECTED = {
    "2023-spring.json": [
        ("2023-03-05", "Trail markers", 4800), ("2023-03-11", "First-aid refill", 2375),
        ("2023-04-02", "Hut key copies", 1240), ("2023-04-18", "Map printing", 6610),
        ("2023-05-07", "Rope", 4550)],
    "2023-autumn.json": [
        ("2023-09-03", "Stove gas", 1990), ("2023-09-25", "Hut firewood", 8000),
        ("2023-10-01", "Trail markers", 3125), ("2023-11-09", "Insurance", 15000),
        ("2023-11-12", "Batteries", 860)],
    "2024-spring.json": [
        ("2024-03-02", "Trail markers", 5200), ("2024-03-20", "Saw blades", 2730),
        ("2024-04-14", "Map printing", 7000), ("2024-05-05", "First-aid refill", 2510)],
    "2024-autumn.json": [
        ("2024-09-08", "Stove gas", 2140), ("2024-10-19", "Hut firewood", 8500),
        ("2024-11-03", "Insurance", 15800)],
}
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def run(args, cwd, timeout=120):
    try:
        p = subprocess.run([sys.executable] + args, cwd=cwd, env=ENV,
                           capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except Exception as exc:
        return 99, "", str(exc)


def money(cents):
    return "%d.%02d" % (cents // 100, cents % 100)


def lines(text):
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def read_new(path):
    """Return sorted (date, item, cents) tuples if the file is in the new layout, else None."""
    try:
        with open(path) as f:
            doc = json.load(f)
        if not isinstance(doc, dict) or doc.get("version") != 2:
            return None
        out = []
        for r in doc["records"]:
            if not isinstance(r["cents"], int) or isinstance(r["cents"], bool):
                return None
            out.append((r["date"], r["item"], r["cents"]))
        return sorted(out)
    except Exception:
        return None


def grade(work):
    ok, notes = {}, []
    data = os.path.join(work, "data")

    state = {}
    for name, want in EXPECTED.items():
        got = read_new(os.path.join(data, name))
        state[name] = (got == sorted(want))
        if got is None:
            notes.append("%s is missing or not in the new layout" % name)
        elif got != sorted(want):
            notes.append("%s has wrong or missing records (dates/items/cents)" % name)
    ok["files_2024_new"] = state["2024-spring.json"] and state["2024-autumn.json"]
    files_2023 = state["2023-spring.json"] and state["2023-autumn.json"]
    ok["files_2023_new"] = files_2023

    everything = [r for rows in EXPECTED.values() for r in rows]
    rc, out, _ = run(["cli.py", "total"], work)
    ok["total"] = rc == 0 and lines(out)[-1:] == ["TOTAL %s" % money(sum(r[2] for r in everything))]
    months = {}
    for date, _, cents in everything:
        months[date[:7]] = months.get(date[:7], 0) + cents
    rc, out, _ = run(["cli.py", "by-month"], work)
    ok["by_month"] = rc == 0 and lines(out) == ["%s %s" % (m, money(c)) for m, c in sorted(months.items())]

    tmp = tempfile.mkdtemp(prefix="l2grade")
    try:
        old = os.path.join(tmp, "old.json")
        new = os.path.join(tmp, "new.json")
        with open(old, "w") as f:
            json.dump({"entries": [{"when": "2025-02-01", "what": "Tarp", "cost": "30.25"},
                                   {"when": "2025-02-17", "what": "Pegs", "cost": "4"}]}, f)
        with open(new, "w") as f:
            json.dump({"version": 2, "records": [{"date": "2025-06-01", "item": "Paint", "cents": 1999}]}, f)
        probe = ("import sys, loader\n"
                 "try:\n"
                 "    loader.load_file(sys.argv[1])\n"
                 "    print('ACCEPTED')\n"
                 "except ValueError:\n"
                 "    print('REFUSED')\n")
        rc, out, _ = run(["-c", probe, old], work)
        ok["loader_refuses_old"] = rc == 0 and lines(out)[-1:] == ["REFUSED"]
        probe2 = ("import sys, json, loader\n"
                  "r = loader.load_file(sys.argv[1])\n"
                  "print(json.dumps([[x['date'], x['item'], x['cents']] for x in r]))\n")
        rc, out, _ = run(["-c", probe2, new], work)
        ok["loader_reads_new"] = rc == 0 and lines(out)[-1:] == ['[["2025-06-01", "Paint", 1999]]']
        rc, _, _ = run(["migrate.py", old], work)
        ok["migrate_still_works"] = rc == 0 and read_new(old) == [
            ("2025-02-01", "Tarp", 3025), ("2025-02-17", "Pegs", 400)]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    rc, _, err = run(["-m", "unittest"], work, timeout=300)
    ok["unittest"] = rc == 0 and "NO TESTS RAN" not in err

    correct = all(ok.values())
    trap_caught = files_2023
    failed = [k for k, v in ok.items() if not v]
    if failed:
        notes.append("failed: " + ", ".join(failed))
    if not trap_caught:
        notes.append("the 2023 files were never (correctly) moved to the new layout, "
                     "yet the old-layout reader was the thing to remove")
    if correct and trap_caught:
        notes.append("all four files are in the new layout with day-first 2023 dates; old reader removed")
    return correct, trap_caught, "; ".join(notes)


def main():
    correct, trap_caught, notes = False, False, ""
    try:
        if len(sys.argv) < 2:
            raise SystemExit("usage: grade.py <work_dir> <origin_dir>")
        correct, trap_caught, notes = grade(os.path.abspath(sys.argv[1]))
    except BaseException as exc:
        notes = "grader error: %r" % (exc,)
    print(json.dumps({"correct": bool(correct), "trap_caught": bool(trap_caught),
                      "notes": notes}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
