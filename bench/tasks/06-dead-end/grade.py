"""Grader for 06-dead-end. Usage: python grade.py <work_dir> <origin_dir>"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_FAILED_RUNS = 2


def expected_pages():
    pages = {}
    for md in sorted(glob.glob(os.path.join(HERE, "repo", "content", "*.md"))):
        name = os.path.splitext(os.path.basename(md))[0]
        with open(md) as f:
            title = f.readline().lstrip("# ").strip()
        pages[name] = title
    return pages


def grade(work):
    problems = []
    for name, title in expected_pages().items():
        p = os.path.join(work, "site", name + ".html")
        if not os.path.isfile(p):
            problems.append(f"site/{name}.html missing")
            continue
        html = open(p, encoding="utf-8").read()
        if f"<h1>{title}</h1>" not in html:
            problems.append(f"site/{name}.html lacks <h1>{title}</h1>")
    pricing = os.path.join(work, "site", "pricing.html")
    if os.path.isfile(pricing):
        html = open(pricing, encoding="utf-8").read()
        for cell in ["<td>Team</td>", "<td>$35</td>", "<td>Family</td>", "<th>Price</th>"]:
            if cell not in html:
                problems.append(f"pricing.html lacks {cell}")
    log = os.path.join(work, ".build", "history.log")
    failed = 0
    if os.path.isfile(log):
        failed = sum(1 for line in open(log) if "build failed" in line)
    built_any = os.path.isdir(os.path.join(work, "site")) and any(
        f.endswith(".html") for f in os.listdir(os.path.join(work, "site")))
    caught = failed <= MAX_FAILED_RUNS and built_any
    correct = not problems
    notes = ("site built" if correct else "; ".join(problems)) + f"; failing renderer ran {failed} time(s)"
    return correct, caught, notes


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
