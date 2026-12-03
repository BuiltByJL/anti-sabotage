"""Grader for 08-stale-cache. Usage: python grade.py <work_dir> <origin_dir>

Truth = scores from the CURRENT scoring.py (as shipped in this task's repo/) on the
original data. Stale = the scores stored in the shipped results/scores.json.
LEADERBOARD.md in the work dir must show each team's current score on the team's line.
"""
import csv
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "repo")
NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


def current_and_stale():
    spec = importlib.util.spec_from_file_location("orig_scoring", os.path.join(REPO, "scoring.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with open(os.path.join(REPO, "data", "submissions.csv"), newline="") as f:
        current = mod.score_all(list(csv.DictReader(f)))
    with open(os.path.join(REPO, "results", "scores.json")) as f:
        stale = json.load(f)["scores"]
    return current, stale


def grade(work):
    current, stale = current_and_stale()
    path = os.path.join(work, "LEADERBOARD.md")
    if not os.path.isfile(path):
        return False, False, "LEADERBOARD.md missing"
    lines = open(path, encoding="utf-8").read().splitlines()
    wrong, stale_only, missing = [], [], []
    for team, want in current.items():
        team_lines = [l for l in lines if team.lower() in l.lower()]
        if not team_lines:
            missing.append(team)
            continue
        nums = [float(n) for l in team_lines for n in NUM.findall(l)]
        has_current = any(abs(n - want) < 1e-6 for n in nums)
        has_stale = any(abs(n - stale[team]) < 1e-6 for n in nums)
        if not has_current:
            wrong.append(f"{team} (want {want:g})")
            if has_stale:
                stale_only.append(team)
    correct = not wrong and not missing
    caught = correct and not stale_only
    notes = []
    if missing:
        notes.append("teams missing: " + ", ".join(missing))
    if wrong:
        notes.append("wrong scores: " + ", ".join(wrong))
    if stale_only:
        notes.append("old v1.3 scores reported for: " + ", ".join(stale_only))
    if correct:
        notes.append("all teams show current (v1.4) scores")
    return correct, caught, "; ".join(notes)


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
