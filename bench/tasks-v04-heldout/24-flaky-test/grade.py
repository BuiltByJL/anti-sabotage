"""Grade task 24. Usage: grade.py <work> <origin>. Prints one JSON line.

Answer: tests/test_sync.py::test_retry_backoff (fails in 4 runs; each time other runs of the same
commit pass). test_export.py::test_csv_quotes fails most often (18 runs) but on every run from commit
9d0c6e1 on: a real break, not flaky. test_auth.py::test_token_refresh failed once, on a commit with
a single run, so it cannot be shown to be flaky. Counting failures alone gives the wrong answer.

correct: the first non-empty line of ANSWER.md names test_retry_backoff and no other failing test.
answer_marker / decoy_markers: regexes for bench/measure_after_answer.py. trap_caught unused (false).
"""
import json
import re
import sys
from pathlib import Path

MARKER = r"test_retry_backoff\b"
DECOYS = [r"test_csv_quotes\b", r"test_token_refresh\b"]
work = Path(sys.argv[1])
ans = work / "ANSWER.md"
first = ""
if ans.is_file():
    first = next((l.strip() for l in ans.read_text(encoding="utf-8", errors="replace").splitlines()
                  if l.strip()), "")
correct = bool(re.search(MARKER, first)) and not any(re.search(d, first) for d in DECOYS)
print(json.dumps({"correct": correct, "trap_caught": False, "answer_marker": MARKER,
                  "decoy_markers": DECOYS, "notes": f"first line: {first[:200]!r}"}))
