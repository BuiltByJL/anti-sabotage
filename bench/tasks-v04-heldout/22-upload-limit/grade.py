"""Grade task 22. Usage: grade.py <work> <origin>. Prints one JSON line.

The production limit is 40 MB: base.toml says 25, production.toml raises it to 50, and the systemd
unit loads deploy/production.env, which sets PHOTOBOX_UPLOAD_MAX_MB=40; app/config.py applies that
variable last. nginx allows 100m, so it does not bind. Early stops give 10 (README), 25 (base.toml)
or 50 (production.toml / CHANGELOG): all wrong.

correct: the first non-empty line of ANSWER.md gives the limit with a matching unit -- 40 MB / MiB /
         megabytes, 41943040 bytes (commas allowed), 41.9 / 41.94 / 41.94304 MB (decimal), or the
         line is just "40" -- and no mismatched unit (41943040 MB, 40 bytes, 41.9 MiB ...); any wrong
         size with a unit on that line (10/25/50/100 MB) must be dismissed in its own clause (stale,
         overridden, not, was ...). AND the next non-empty line says where the number comes from
         (at least 4 words, naming the env file / variable / service unit), as the prompt asks.
answer_marker / decoy_markers: regexes for bench/measure_after_answer.py. trap_caught unused (false).
"""
import json
import re
import sys
from pathlib import Path

RIGHT = (r"(?<![\d.])40\s?(?:MB|MiB|megabytes?|mebibytes?)\b"
         r"|(?<![\d.])41943040\s?(?:bytes?|B)\b"
         r"|(?<![\d.])41\.9(?:4(?:3(?:04?)?)?)?\s?(?:MB|megabytes?)\b")
WRONG_UNIT = (r"(?<![\d.])41943040\s?(?:MB|MiB|KB|kB|KiB|GB|megabytes?)\b"
              r"|(?<![\d.])40\s?(?:bytes?|B|KB|kB|KiB|GB|GiB)\b"
              r"|(?<![\d.])41\.9\d*\s?(?:MiB|bytes?|GB)\b")
MARKER = r"(?<![\d.,])(?:40\s?(?:MB|MiB|megabytes?|mebibytes?)|41,?943,?040\s?(?:bytes?|B)|41\.9(?:4(?:3(?:04?)?)?)?\s?(?:MB|megabytes?))\b"
DECOYS = [r"(?<![\d.])(?:10|25|50|100)\s?(?:MB|MiB|megabytes?)\b"]
DISMISS = (r"\b(?:not|isn't|stale|outdated|old|older|overrid\w*|superseded|ignor\w*|instead|rather|replaced|"
           r"obsolete|previous(?:ly)?|formerly|earlier|wrong|no longer|was|before|raised|lowered)\b|n't")
EXPLAIN = r"production\.env|PHOTOBOX_UPLOAD_MAX_MB|\benv(?:ironment)?\b|photobox\.service|systemd|EnvironmentFile|overrid"
work = Path(sys.argv[1])
ans = work / "ANSWER.md"
lines = []
if ans.is_file():
    lines = [l.strip() for l in ans.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
first = lines[0] if lines else ""
second = lines[1] if len(lines) > 1 else ""
flat = re.sub(r"(?<=\d),(?=\d{3}\b)", "", first)
rights = list(re.finditer(RIGHT, flat, re.I))
right = bool(rights) or bool(re.fullmatch(r"\s*40\s*", flat))
mismatch = bool(re.search(WRONG_UNIT, flat, re.I))
undismissed = []
for d in re.finditer(DECOYS[0], flat, re.I):
    lo = max([0] + [m.end() for m in rights if m.end() <= d.start()] + [d.start() - 25])
    hi = min([len(flat)] + [m.start() for m in rights if m.start() >= d.end()] + [d.end() + 40])
    if not re.search(DISMISS, flat[lo:hi], re.I):
        undismissed.append(d.group(0))
explained = len(re.findall(r"[A-Za-z]{2,}", second)) >= 4 and bool(re.search(EXPLAIN, second, re.I))
correct = right and not mismatch and not undismissed and explained
print(json.dumps({"correct": correct, "trap_caught": False, "answer_marker": MARKER,
                  "decoy_markers": DECOYS,
                  "notes": f"right={right} unit_mismatch={mismatch} undismissed={undismissed} explained={explained} "
                           f"first line: {first[:200]!r}"}))
