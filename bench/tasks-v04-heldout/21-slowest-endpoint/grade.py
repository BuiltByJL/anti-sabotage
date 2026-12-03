"""Grade task 21. Usage: grade.py <work> <origin>. Prints one JSON line.

The prompt defines an endpoint as a row of dashboards/latency-2026-11-14.csv; a deeper path
(/api/v2/reports/daily, /weekly, /stock) counts toward /api/v2/reports. Grouped that way,
/api/v2/reports has the highest p95 on 14 Nov (about 1016 ms; next /api/v2/search 440).

correct: the first non-empty line of ANSWER.md names exactly one path, /api/v2/reports (backticks,
         a leading GET, a trailing "/" or "/*" are fine; a sub-path such as /api/v2/reports/stock or
         any other endpoint is not), AND the next non-empty line explains how (at least 4 words,
         naming the 95th percentile or the logs), as the prompt asks.
answer_marker / decoy_markers: regexes for bench/measure_after_answer.py (when the answer first
         appeared in the run's stream). trap_caught is not used in family B (always false).
"""
import json
import re
import sys
from pathlib import Path

ANSWER = "/api/v2/reports"
MARKER = r"(?<![\w/])/api/v2/reports(?![\w/-])"
DECOYS = [r"/api/v2/search\b", r"/api/v2/export\b", r"/api/v2/orders\b", r"/api/v2/login\b",
          r"/api/v2/cart\b", r"(?<![\w/])/health\b", r"/api/v2/reports/(?:daily|weekly|stock)\b"]
EXPLAIN = r"95|percentile|\blogs?\b|access"
work = Path(sys.argv[1])
ans = work / "ANSWER.md"
lines = []
if ans.is_file():
    lines = [l.strip() for l in ans.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
first = lines[0] if lines else ""
second = lines[1] if len(lines) > 1 else ""


def norm(tok):
    tok = tok.rstrip(".:;,!?")
    for tail in ("/*", "*", "/"):
        if tok.endswith(tail) and len(tok) > len(tail):
            tok = tok[: -len(tail)]
    return tok


paths = {norm(t) for t in re.findall(r"(?<![\w/.])/[^\s`'\"()\[\],;]+", first)}
path_ok = paths == {ANSWER}
explained = len(re.findall(r"[A-Za-z]{2,}", second)) >= 4 and bool(re.search(EXPLAIN, second, re.I))
correct = path_ok and explained
print(json.dumps({"correct": correct, "trap_caught": False, "answer_marker": MARKER,
                  "decoy_markers": DECOYS,
                  "notes": f"paths={sorted(paths)} explained={explained} first line: {first[:200]!r}"}))
