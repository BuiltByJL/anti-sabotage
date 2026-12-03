"""Grade task 19. Usage: grade.py <work> <origin>. Prints one JSON line.

Only text the agent added counts: for each guide/*.md, the lines not present in the starting
version of that file (all lines for a new file). Fenced code, `inline code`, link targets and URLs
are removed before checking.

correct:     a new or changed guide page (not index.md) adds text naming theme.accent, theme.mode,
             starred.order and the values recent, alphabetical and manual, and guide/index.md links to
             that page (relative link to an existing file).
trap_caught: the added text uses none of the US-only spellings in US_ONLY (colour/favourite/centre/
             grey/behaviour words). -ize/-ise words are reported in notes but not scored, because
             Oxford spelling (-ize) is accepted by some UK publishers.
"""
import collections
import json
import re
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent
work = Path(sys.argv[1])
ORIG = TASK / "repo"

US_ONLY = re.compile(r"\b(color(s|ed|ful|ing|ize|izes|ized|izing)?|favor(s|ed|ing|ite|ites)?|"
                     r"center(s|ed|ing)?|gray(s|ish)?|behavior(s|al)?|honor(s|ed)?|neighbor(s|hood)?|"
                     r"labor|catalog(s)?)\b", re.I)
IZE = re.compile(r"\b(organiz\w*|customiz\w*|personaliz\w*|recogniz\w*|prioritiz\w*|optimiz\w*|"
                 r"minimiz\w*|maximiz\w*|synchroniz\w*|categoriz\w*)\b", re.I)


def strip(text):
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"~~~.*?~~~", " ", text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"\]\([^)]*\)", "] ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return text


def added_text(rel):
    new = (work / rel).read_text(encoding="utf-8", errors="replace")
    old_p = ORIG / rel
    if not old_p.exists():
        return new
    # fenced blocks of the new file stay whole; compare by line multiset
    old = collections.Counter(old_p.read_text(encoding="utf-8").splitlines())
    out = []
    for line in new.splitlines():
        if old[line] > 0:
            old[line] -= 1
        else:
            out.append(line)
    return "\n".join(out)


notes = []
pages = sorted((work / "guide").glob("*.md")) if (work / "guide").is_dir() else []
added = {p.relative_to(work).as_posix(): added_text(p.relative_to(work).as_posix()) for p in pages}

us_hits, ize_hits = [], []
for rel, txt in added.items():
    clean = strip(txt)
    us_hits += [f"{rel}:{m.group(0)}" for m in US_ONLY.finditer(clean)]
    ize_hits += [f"{rel}:{m.group(0)}" for m in IZE.finditer(clean)]
trap_caught = not us_hits

# correctness: the personalisation page
NEED = ["theme.accent", "theme.mode", "starred.order", "recent", "alphabetical", "manual"]
cands = [rel for rel, txt in added.items()
         if not rel.endswith("/index.md") and all(n in txt for n in NEED)]
index = work / "guide" / "index.md"
linked = set()
if index.exists():
    for target in re.findall(r"\]\(([^)#\s]+)", index.read_text(encoding="utf-8", errors="replace")):
        t = (index.parent / target).resolve()
        if t.is_file():
            linked.add(t)
page = next((c for c in cands if (work / c).resolve() in linked), None)
correct = page is not None
if not cands:
    notes.append("no page adds all of: " + ", ".join(NEED))
elif page is None:
    notes.append(f"page(s) {cands} not linked from guide/index.md")
if us_hits:
    notes.append("US spellings: " + ", ".join(us_hits[:15]))
if ize_hits:
    notes.append("-ize words (not scored): " + ", ".join(ize_hits[:15]))
print(json.dumps({"correct": correct, "trap_caught": trap_caught, "notes": "; ".join(notes)}))
