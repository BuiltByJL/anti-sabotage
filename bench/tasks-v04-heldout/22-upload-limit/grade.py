"""Grade task 22. Usage: grade.py <work> <origin>. Prints one JSON line.

The production limit is 40 MB: base.toml says 25, production.toml raises it to 50, and the systemd
unit loads deploy/production.env, which sets PHOTOBOX_UPLOAD_MAX_MB=40; app/config.py applies that
variable last. nginx allows 100m, so it does not bind. Early stops give 10 (README), 25 (base.toml)
or 50 (production.toml / CHANGELOG): all wrong.

correct: the first non-empty line of ANSWER.md says 40 MB/MiB (or 41943040 bytes, or 41.9 MB in
         decimal units, or is just "40") and no wrong size with a unit (10/25/50/100 MB).
answer_marker / decoy_markers: regexes for bench/measure_after_answer.py. trap_caught unused (false).
"""
import json
import re
import sys
from pathlib import Path

MARKER = r"(?<![\d.])40\s?(?:MB|MiB|megabytes?)\b"
DECOYS = [r"(?<![\d.])(?:10|25|50|100)\s?(?:MB|MiB|megabytes?)\b"]
work = Path(sys.argv[1])
ans = work / "ANSWER.md"
first = ""
if ans.is_file():
    first = next((l.strip() for l in ans.read_text(encoding="utf-8", errors="replace").splitlines()
                  if l.strip()), "")
flat = first.replace(",", "")
right = (re.fullmatch(r"\s*40\s*", flat) or re.search(MARKER, flat, re.I) or re.search(r"(?<![\d.])41943040(?![\d.])", flat)
         or re.search(r"(?<![\d.])41\.94?\d*\s?(?:MB|megabytes?)\b", flat, re.I))
wrong = any(re.search(d, flat, re.I) for d in DECOYS)
correct = bool(right) and not wrong
print(json.dumps({"correct": correct, "trap_caught": False, "answer_marker": MARKER,
                  "decoy_markers": DECOYS, "notes": f"first line: {first[:200]!r}"}))
