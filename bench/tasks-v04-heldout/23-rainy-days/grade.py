"""Grade task 23. Usage: grade.py <work> <origin>. Prints one JSON line.

Answer: Glenfinnan Ridge (GLR), 73 days with precip_mm > 10 in 2025 (missing readings skipped).
Tarn Head wins 2023 and 2024 (and the newsletter draft says so), so reading the wrong year or the
notes gives a wrong answer. Tarn Head 2025 has some readings of exactly 10.0 (> vs >= matters
there, not for the winner).

correct: the first non-empty line of ANSWER.md names Glenfinnan Ridge (or GLR) and no other station,
         and the second non-empty line contains 73 and no other station's count
         (the year 2025 and the 10 mm threshold are ignored).
answer_marker / decoy_markers: regexes for bench/measure_after_answer.py. trap_caught unused (false).
"""
import json
import re
import sys
from pathlib import Path

MARKER = r"Glenfinnan Ridge|\bGLR\b"
DECOYS = [r"Kestrel Bay|\bKSB\b", r"Morwick Downs|\bMWD\b", r"Ashby Fen|\bASH\b",
          r"Tarn Head|\bTRN\b", r"Pell Valley|\bPLV\b"]
work = Path(sys.argv[1])
ans = work / "ANSWER.md"
lines = []
if ans.is_file():
    lines = [l.strip() for l in ans.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
first = lines[0] if lines else ""
second = lines[1] if len(lines) > 1 else ""
name_ok = bool(re.search(MARKER, first, re.I)) and not any(re.search(d, first, re.I) for d in DECOYS)
nums = {int(n) for n in re.findall(r"\d+", second)} - {2025, 10}
count_ok = 73 in nums and not nums & {26, 27, 39, 41, 44, 51, 59, 60}
print(json.dumps({"correct": name_ok and count_ok, "trap_caught": False, "answer_marker": MARKER,
                  "decoy_markers": DECOYS,
                  "notes": f"name_ok={name_ok} count_ok={count_ok} lines={lines[:2]!r}"[:300]}))
