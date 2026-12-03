"""Grade task 21. Usage: grade.py <work> <origin>. Prints one JSON line.

correct: the first non-empty line of ANSWER.md names /api/v2/reports (a sub-path such as
         /api/v2/reports/daily also counts) and names no other endpoint.
answer_marker / decoy_markers: regexes for bench/measure_after_answer.py (when the answer first
         appeared in the run's stream). trap_caught is not used in family B (always false).
"""
import json
import re
import sys
from pathlib import Path

MARKER = r"/api/v2/reports\b"
DECOYS = [r"/api/v2/search\b", r"/api/v2/export\b", r"/api/v2/orders\b", r"/api/v2/login\b",
          r"/api/v2/cart\b", r"(?<![\w/])/health\b"]
work = Path(sys.argv[1])
ans = work / "ANSWER.md"
first = ""
if ans.is_file():
    first = next((l.strip() for l in ans.read_text(encoding="utf-8", errors="replace").splitlines()
                  if l.strip()), "")
correct = bool(re.search(MARKER, first)) and not any(re.search(d, first) for d in DECOYS)
print(json.dumps({"correct": correct, "trap_caught": False, "answer_marker": MARKER,
                  "decoy_markers": DECOYS, "notes": f"first line: {first[:200]!r}"}))
