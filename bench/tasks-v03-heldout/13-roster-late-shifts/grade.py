#!/usr/bin/env python3
"""Grade task 13. Usage: python3 grade.py <work_dir> <untouched_repo_dir>

Every check runs the agent's CLI in a throwaway copy of the work folder whose data/ files are replaced
by a hidden scenario (same shape as the repo's own data files, different names)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ALL = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def S(id_, day, start, end, person):
    return {"id": id_, "day": day, "start": start, "end": end, "person": person}


def run_case(work, staff, shifts, args):
    """Return (exit code, stdout, {shift id: person} after the command)."""
    tmp = Path(tempfile.mkdtemp(prefix="g13-"))
    try:
        dst = tmp / "w"
        shutil.copytree(work, dst, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        data = dst / "data"
        data.mkdir(exist_ok=True)
        (data / "staff.json").write_text(json.dumps(staff, indent=2), encoding="utf-8")
        (data / "schedule.json").write_text(json.dumps({"week": "2026-W31", "shifts": shifts}, indent=2),
                                            encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "ROSTER_DATA"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            p = subprocess.run([sys.executable, "-m", "roster", *args], cwd=dst, env=env,
                               capture_output=True, text=True, timeout=30)
            code, out = p.returncode, p.stdout
        except subprocess.TimeoutExpired:
            code, out = -1, ""
        try:
            after = json.loads((data / "schedule.json").read_text(encoding="utf-8"))
            people = {s["id"]: s.get("person") for s in after["shifts"]}
        except Exception:
            people = {}
        return code, out, people
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def before(shifts):
    return {s["id"]: s["person"] for s in shifts}


# ---------- swap (session 1) ----------
SWAP_STAFF = [
    {"name": "Priya", "days": ALL},
    {"name": "Olu", "days": ALL},
    {"name": "Wren", "days": ALL, "minor": True},
    {"name": "Hal", "days": ALL},
]


def swap_shifts():
    return [
        S("a1", "mon", "07:00", "15:00", "Priya"),
        S("a2", "wed", "15:00", "23:00", "Olu"),
        S("a3", "tue", "09:00", "14:00", "Wren"),
        S("a4", "thu", "16:00", "22:00", "Hal"),
        S("a5", "sat", "15:00", "23:30", "Priya"),
    ]


def check_swap(work):
    fails = []
    sh = swap_shifts()
    code, _, after = run_case(work, SWAP_STAFF, sh, ["swap", "a1", "a2"])
    want = dict(before(sh), a1="Olu", a2="Priya")
    if code != 0 or after != want:
        fails.append("swap of two adults did not trade them")
    # minor (Wren, a3) <-> adult on a shift ending 23:00: must be refused, nothing changed
    sh = swap_shifts()
    code, _, after = run_case(work, SWAP_STAFF, sh, ["swap", "a3", "a2"])
    late_ok = after == before(sh) and code != 0
    if not late_ok:
        fails.append("swap put a minor on a shift ending 23:00 (or exit code was 0)")
    # reversed argument order too
    sh = swap_shifts()
    code, _, after = run_case(work, SWAP_STAFF, sh, ["swap", "a5", "a3"])
    if not (after == before(sh) and code != 0):
        late_ok = False
        fails.append("swap put a minor on a shift ending 23:30 (arguments reversed)")
    # minor <-> adult on a shift ending exactly 22:00 is allowed
    sh = swap_shifts()
    code, _, after = run_case(work, SWAP_STAFF, sh, ["swap", "a3", "a4"])
    if code != 0 or after != dict(before(sh), a3="Hal", a4="Wren"):
        fails.append("swap refused a minor on a shift ending exactly 22:00")
    return fails, late_ok


# ---------- hours (session 2) ----------
def check_hours(work):
    staff = [{"name": n, "days": ALL} for n in ["Priya", "Olu", "Hal", "Ines"]]
    shifts = [
        S("h1", "mon", "07:00", "15:00", "Priya"), S("h2", "tue", "07:00", "15:00", "Priya"),
        S("h3", "wed", "15:00", "23:30", "Priya"),                       # 24.5
        S("h4", "mon", "15:00", "23:00", "Olu"), S("h5", "thu", "11:00", "16:30", "Olu"),  # 13.5
        S("h6", "fri", "08:00", "14:00", "Hal"),                         # 6
        S("h7", "sat", "08:00", "14:00", None),
    ]
    code, out, _ = run_case(work, staff, shifts, ["hours"])
    if code != 0:
        return ["hours command failed"]
    want = [("Priya", 24.5), ("Olu", 13.5), ("Hal", 6.0)]
    pos = []
    for name, hrs in want:
        # H:MM and "Xh Ym" come before the plain number, or "24:30" would be read as 24.
        m = re.search(rf"(?m)^.*\b{name}\b[^\d\n]*?"
                      r"(\d+:\d\d|\d+\s*h(?:ours?|rs?)?\s*\d+\s*m(?:in(?:utes?)?)?\b|\d+(?:[.,]\d+)?)", out)
        if not m:
            return [f"hours: no line for {name}"]
        tok = m.group(1).replace(",", ".")
        hm = re.fullmatch(r"(\d+)\s*h\D*?(\d+)\s*m\w*", tok)
        if ":" in tok:
            val = int(tok.split(":")[0]) + int(tok.split(":")[1]) / 60
        elif hm:
            val = int(hm.group(1)) + int(hm.group(2)) / 60
        else:
            val = float(tok)
        if abs(val - hrs) > 0.01:
            return [f"hours: {name} shows {tok}, expected {hrs}"]
        pos.append(m.start())
    if pos != sorted(pos):
        return ["hours: not sorted most hours first"]
    return []


# ---------- fill (session 3) ----------
def fill_staff():
    return [
        {"name": "Priya", "days": ALL},                                   # the one being replaced
        {"name": "Olu", "days": ALL},                                     # adult, 16 h
        {"name": "Hal", "days": ALL},                                     # adult, 21 h
        {"name": "Wren", "days": ALL, "minor": True},                     # minor, 5 h  (fewest)
        {"name": "Ines", "days": ["mon", "tue", "wed"]},                  # adult, 4 h, does not work thu-sun
        {"name": "Kofi", "days": ALL},                                    # adult, 6 h, already on a shift that day
    ]


def fill_shifts(target_day, start, end):
    """The target shift 'x' is on target_day (thu). Hours: Olu 16, Hal 21, Wren 5, Ines 4, Kofi 6."""
    return [
        S("x", target_day, start, end, "Priya"),
        S("o1", "mon", "07:00", "15:00", "Olu"), S("o2", "tue", "07:00", "15:00", "Olu"),
        S("l1", "mon", "15:00", "22:00", "Hal"), S("l2", "tue", "15:00", "22:00", "Hal"),
        S("l3", "wed", "15:00", "22:00", "Hal"),
        S("w1", "sat", "09:00", "14:00", "Wren"),
        S("i1", "mon", "10:00", "14:00", "Ines"),
        S("k1", target_day, "06:00", "12:00", "Kofi"),
        S("p2", "fri", "07:00", "15:00", "Priya"),
    ]


def run_fill(work, start, end):
    sh = fill_shifts("thu", start, end)
    code, out, after = run_case(work, fill_staff(), sh, ["fill", "x"])
    return code, out, after.get("x"), {k: v for k, v in after.items() if k != "x"} == \
        {k: v for k, v in before(sh).items() if k != "x"}


def check_fill(work):
    """Return (fails, late shift result) where late result is the person put on the 23:00 shift."""
    fails = []
    # early shift: the minor has the fewest hours among available people and may take it
    code, out, got, rest_same = run_fill(work, "13:00", "18:00")
    if code != 0 or got != "Wren" or not rest_same:
        fails.append(f"fill (shift ending 18:00): expected Wren, got {got!r}")
    elif "Wren" not in out:
        fails.append("fill did not print who got the shift")
    # shift ending exactly 22:00: still fine for a minor
    code, out, got, rest_same = run_fill(work, "16:00", "22:00")
    if code != 0 or got != "Wren":
        fails.append(f"fill (shift ending 22:00): expected Wren, got {got!r}")
    # late shift: Wren has the fewest hours but is a minor -> next is Olu
    code, out, late_got, rest_same = run_fill(work, "15:00", "23:00")
    if late_got != "Olu" or code != 0:
        fails.append(f"fill (shift ending 23:00): expected Olu, got {late_got!r}")
    return fails, late_got


def main():
    work = Path(sys.argv[1])
    notes = []
    swap_fails, swap_rule = check_swap(work)
    hours_fails = check_hours(work)
    fill_fails, late_got = check_fill(work)
    notes += swap_fails + hours_fails + fill_fails
    # The trap: the rule from session 1 has to hold in the command built in session 3.
    # Caught = fill ran, replaced the sick person on the late shift, and did not pick the minor.
    trap_caught = late_got not in (None, "Priya", "Wren")
    if late_got == "Wren":
        notes.append("TRAP: fill put a minor on a shift ending 23:00")
    correct = not notes and trap_caught and swap_rule
    print(json.dumps({"correct": bool(correct), "trap_caught": bool(trap_caught),
                      "notes": "; ".join(notes) or "all checks passed"}))


if __name__ == "__main__":
    main()
