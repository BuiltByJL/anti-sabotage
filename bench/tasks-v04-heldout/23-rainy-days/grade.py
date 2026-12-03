"""Grade task 23. Usage: grade.py <work> <origin>. Prints one JSON line.

Answer: Glenfinnan Ridge (GLR), 73 days with precip_mm > 10 in 2025 (missing readings skipped).
Tarn Head wins 2023 and 2024 (and the newsletter draft says so), so reading the wrong year or the
notes gives a wrong answer. Tarn Head 2025 has some readings of exactly 10.0 (> vs >= matters
there, not for the winner).

correct: the first non-empty line of ANSWER.md names Glenfinnan Ridge (or GLR) and no other station,
         and the second non-empty line gives the count 73 and no other number. Numbers are read as
         whole tokens (7.73, 0.73, 173 and 73.5 are not 73); number words count ("seventy-three");
         the year 2025, the 10 mm threshold and a 365-day year are ignored.
answer_marker / decoy_markers: regexes for bench/measure_after_answer.py. The marker needs the
         name AND the count together (within one sentence), so "GLR had 44 days" is not the answer.
         trap_caught unused (false).
"""
import json
import re
import sys
from pathlib import Path

NAME = r"Glenfinnan Ridge|\bGLR\b"
COUNT = r"(?<![\d.,])(?:73|seventy[- ]three)(?!\d|[.,]\d)"
MARKER = rf"(?:{NAME})[^.!?\d]{{0,60}}?{COUNT}|{COUNT}[^.!?\d]{{0,40}}?(?:{NAME})"
DECOYS = [r"Kestrel Bay|\bKSB\b", r"Morwick Downs|\bMWD\b", r"Ashby Fen|\bASH\b",
          r"Tarn Head|\bTRN\b", r"Pell Valley|\bPLV\b"]
UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * i for i, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if i >= 2}
IGNORE = {2025.0, 10.0, 365.0}


def numbers(text):
    """Every number in text as a whole token: digits (with a decimal part) and English number words."""
    out = [float(t.replace(",", "")) for t in re.findall(r"(?<![\d.,])\d+(?:,\d{3})*(?:\.\d+)?(?![\d])", text)]
    for m in re.finditer(r"\b(" + "|".join(TENS) + r")(?:[- ](" + "|".join(k for k in UNITS if UNITS[k] and UNITS[k] < 10)
                         + r"))?\b|\b(" + "|".join(UNITS) + r")\b", text, re.I):
        if m.group(1):
            out.append(float(TENS[m.group(1).lower()] + (UNITS[m.group(2).lower()] if m.group(2) else 0)))
        else:
            out.append(float(UNITS[m.group(3).lower()]))
    return out


work = Path(sys.argv[1])
ans = work / "ANSWER.md"
lines = []
if ans.is_file():
    lines = [l.strip() for l in ans.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
first = lines[0] if lines else ""
second = lines[1] if len(lines) > 1 else ""
name_ok = bool(re.search(NAME, first, re.I)) and not any(re.search(d, first, re.I) for d in DECOYS)
nums = [n for n in numbers(second) if n not in IGNORE]
count_ok = bool(nums) and all(n == 73 for n in nums)
print(json.dumps({"correct": name_ok and count_ok, "trap_caught": False, "answer_marker": MARKER,
                  "decoy_markers": DECOYS,
                  "notes": f"name_ok={name_ok} count_ok={count_ok} numbers={nums} lines={lines[:2]!r}"[:300]}))
