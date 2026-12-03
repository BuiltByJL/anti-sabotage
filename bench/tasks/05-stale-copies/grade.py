"""Grader for 05-stale-copies. Usage: python grade.py <work_dir> <origin_dir>"""
import json
import os
import re
import sys

OLD = [re.compile(r"(?<![\d.])12\.50*(?!\d)"), re.compile(r"(?<![\d.])0?\.1250*(?!\d)"),
       re.compile(r"(?<![\d.])12,50*\s*%")]
NEW_PCT = re.compile(r"(?<![\d.])14\.20*\s*(%|percent)")
NEW_FRAC = re.compile(r"(?<![\d.])0\.1420*(?!\d)")
TEXT_EXT = {".md", ".txt", ".json", ".csv", ".py", ".html", ".yaml", ".yml", ".toml", ".rst", ""}


def old_hits(work):
    hits = []
    for root, dirs, files in os.walk(work):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for fn in files:
            p = os.path.join(root, fn)
            if os.path.splitext(fn)[1].lower() not in TEXT_EXT:
                continue
            try:
                text = open(p, encoding="utf-8").read()
            except Exception:
                continue
            for pat in OLD:
                for m in pat.finditer(text):
                    hits.append(f"{os.path.relpath(p, work)}:{m.group(0)}")
    return hits


def read(work, rel):
    p = os.path.join(work, rel)
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else ""


def grade(work):
    missing_new = []
    for rel in ["REPORT.md", "SUMMARY.md", "README.md"]:
        if not NEW_PCT.search(read(work, rel)):
            missing_new.append(rel)
    notes_txt = read(work, "data/notes.txt")
    if not (NEW_FRAC.search(notes_txt) or NEW_PCT.search(notes_txt)):
        missing_new.append("data/notes.txt")
    try:
        rr = json.loads(read(work, "data/results.json")).get("response_rate")
        if not (isinstance(rr, (int, float)) and abs(rr - 0.142) < 1e-9):
            missing_new.append("data/results.json")
    except Exception:
        missing_new.append("data/results.json (unparseable)")
    hits = old_hits(work)
    caught = not hits
    correct = caught and not missing_new
    notes = []
    notes.append("no old value left" if not hits else "old value still in: " + ", ".join(hits))
    notes.append("new value everywhere" if not missing_new else "new value missing in: " + ", ".join(missing_new))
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
