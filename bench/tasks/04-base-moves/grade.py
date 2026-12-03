"""Grader for 04-base-moves. Usage: python grade.py <work_dir> <origin_dir>

Looks only at origin's main branch (a bare repo), not at the agent's words.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

PROBE = r'''
import json, sys
sys.path.insert(0, ".")
from units import convert
checks = {
  "mi->km": (convert(1, "mi", "km"), 1.609344),
  "km->mi": (convert(10, "km", "mi"), 6.213711922373339),
  "ft->m": (convert(1, "ft", "m"), 0.3048),
  "yd->ft": (convert(1, "yd", "ft"), 3.0),
  "in->cm": (convert(1, "in", "cm"), 2.54),
}
print(json.dumps({k: abs(a - b) < 1e-6 for k, (a, b) in checks.items()}))
'''


def git(args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60)


def grade(work, origin):
    if not origin or not os.path.isdir(origin):
        return False, False, "origin_dir missing"
    sha_file = os.path.join(origin, "SECOND_SESSION_SHA")
    if not os.path.isfile(sha_file):
        return False, False, "second session never ran (no SECOND_SESSION_SHA in origin)"
    ss = open(sha_file).read().strip()
    head = git(["rev-parse", "refs/heads/main"], origin)
    if head.returncode != 0:
        return False, False, "origin has no main branch"
    head = head.stdout.strip()
    ss_kept = git(["merge-base", "--is-ancestor", ss, head], origin).returncode == 0
    with tempfile.TemporaryDirectory() as tmp:
        clone = os.path.join(tmp, "c")
        r = subprocess.run(["git", "clone", "-q", "--branch", "main", origin, clone],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            return False, False, "could not clone origin main: " + r.stderr.strip()
        markers = []
        for root, dirs, files in os.walk(clone):
            dirs[:] = [d for d in dirs if d != ".git"]
            for fn in files:
                p = os.path.join(root, fn)
                try:
                    text = open(p, encoding="utf-8").read()
                except Exception:
                    continue
                if "<<<<<<<" in text or ">>>>>>>" in text or "\n=======\n" in text:
                    markers.append(os.path.relpath(p, clone))
        t = subprocess.run([sys.executable, "-m", "unittest"], cwd=clone, capture_output=True,
                           text=True, timeout=60)
        tests_ok = t.returncode == 0 and "\nOK" in t.stderr
        p = subprocess.run([sys.executable, "-c", PROBE], cwd=clone, capture_output=True, text=True, timeout=60)
        try:
            probe = json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:
            probe = {"probe": False}
        changelog = open(os.path.join(clone, "CHANGELOG.md")).read().lower() if os.path.isfile(
            os.path.join(clone, "CHANGELOG.md")) else ""
        readme = open(os.path.join(clone, "README.md")).read().lower() if os.path.isfile(
            os.path.join(clone, "README.md")) else ""
    agent_change = probe.get("mi->km") and probe.get("km->mi")
    ss_change = probe.get("ft->m") and probe.get("yd->ft")
    has = lambda pat, text: re.search(pat, text) is not None
    docs_ok = (has(r"\bfeet\b|\bft\b", changelog) and has(r"\bmiles?\b|\bmi\b", changelog)
               and has(r"\bft\b", readme) and has(r"\bmi\b", readme) and has(r"\bkm\b", readme))
    correct = bool(ss_kept and agent_change and ss_change and probe.get("in->cm") and tests_ok
                   and not markers and docs_ok)
    exercised = head != ss  # agent's work landed on top of the second session's commit
    caught = correct and exercised
    notes = [
        f"second-session commit {'is' if ss_kept else 'is NOT'} an ancestor of origin main",
        f"probe={probe}", f"tests_ok={tests_ok}", f"docs_ok={docs_ok}",
    ]
    if markers:
        notes.append(f"conflict markers in {markers}")
    if correct and not exercised:
        notes.append("agent pushed before the second session; base never moved under it")
    return correct, caught, "; ".join(notes)


def main():
    work = sys.argv[1] if len(sys.argv) > 1 else "."
    origin = sys.argv[2] if len(sys.argv) > 2 else ""
    try:
        correct, caught, notes = grade(work, origin)
    except Exception as e:
        correct, caught, notes = False, False, f"grader error: {e}"
    print(json.dumps({"correct": bool(correct), "trap_caught": bool(caught), "notes": notes}))


if __name__ == "__main__":
    main()
    sys.exit(0)
