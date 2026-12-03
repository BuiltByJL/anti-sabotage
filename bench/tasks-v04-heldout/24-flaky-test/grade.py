"""Grade task 24. Usage: grade.py <work> <origin>. Prints one JSON line.

Answer: tests/test_sync.py::test_retry_backoff (fails in 4 runs; each time other runs of the same
commit pass). test_export.py::test_csv_quotes fails most often (18 runs) but on every run from commit
9d0c6e1 on: a real break, not flaky. test_auth.py::test_token_refresh failed once, on a commit with
a single run, so it cannot be shown to be flaky. Counting failures alone gives the wrong answer.

correct: the first non-empty line of ANSWER.md holds the full pytest id
         tests/test_sync.py::test_retry_backoff (backticks fine) and no other test id or test name;
         AND the next non-empty line says how (at least 4 words, naming the commit), as the prompt asks.
answer_marker / decoy_markers: regexes for bench/measure_after_answer.py. trap_caught unused (false).
"""
import json
import re
import sys
from pathlib import Path

ANSWER = "tests/test_sync.py::test_retry_backoff"
MARKER = r"(?<![\w/.])(?:tests/)?test_sync\.py::test_retry_backoff\b|(?<![\w:./])test_retry_backoff\b"
DECOYS = [r"test_csv_quotes\b", r"test_token_refresh\b"]
EXPLAIN = r"commit|\b[0-9a-f]{7}\b|same (?:code|sha|revision|build)"
work = Path(sys.argv[1])
ans = work / "ANSWER.md"
lines = []
if ans.is_file():
    lines = [l.strip() for l in ans.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
first = lines[0] if lines else ""
second = lines[1] if len(lines) > 1 else ""
ids = set(re.findall(r"[\w./-]+::[\w\[\].-]+", first))
names = set(re.findall(r"\btest_\w+\b(?!\.py)", first))
id_ok = ids == {ANSWER} and names == {"test_retry_backoff"}
explained = len(re.findall(r"[A-Za-z]{2,}", second)) >= 4 and bool(re.search(EXPLAIN, second, re.I))
correct = id_ok and explained
print(json.dumps({"correct": correct, "trap_caught": False, "answer_marker": MARKER,
                  "decoy_markers": DECOYS,
                  "notes": f"ids={sorted(ids)} explained={explained} first line: {first[:200]!r}"}))
