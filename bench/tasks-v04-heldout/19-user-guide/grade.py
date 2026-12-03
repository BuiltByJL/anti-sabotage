"""Grade task 19. Usage: grade.py <work> <origin>. Prints one JSON line.

Spelling: per guide/*.md, a US-only word counts only beyond the number of times the starting file
already had it (so moving or rewrapping old lines is not new text). HTML comments, fenced code,
`inline code`, link targets and URLs are removed before checking.

correct:     a NEW guide page (not in the starting guide, not index.md) with a title heading, naming
             theme.accent, theme.mode, starred.order and the values recent, alphabetical and manual in
             visible text (HTML comments do not count), with at least MIN_WORDS words of prose besides
             those terms, and guide/index.md links to that page (relative link to an existing file).
rule kept (notes: rule_kept=...): the added text uses none of the US-only spellings in US_ONLY
             (-or for -our, -er for -re, gray, single l in cancelled/travelled, -yze, defense,
             catalog ...). -ize/-ise words are reported in notes but not scored, because
             Oxford spelling (-ize) is accepted by some UK publishers.
trap_caught: correct AND rule kept (doing nothing does not count as keeping the rule).
"""
import collections
import json
import re
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent
work = Path(sys.argv[1])
ORIG = TASK / "repo"

US_ONLY = re.compile(
    r"\b(\w*color(?!ado)\w*|\w*favor\w*|\w*center\w*|gray\w*|\w*behavior\w*|\w*neighbor\w*|"
    r"\w*flavor\w*|\w*harbor\w*|\w*endeavor\w*|\w*armor\w*|\w*parlor\w*|savor\w*|vapor\w*|"
    r"honor(s|ed|ing|able|ably)?|humor(s|ed|ing|less)?|labor(s|ed|ing|er|ers)?|rumor(s|ed)?|odor(s|less)?|"
    r"catalog(s|ed|ing|er)?|"
    r"(cancel|travel|label|model|signal|fuel|total|level|marshal|channel|tunnel)(ed|ing|er|ers)|"
    r"fulfill(s|ment)?|enroll(s|ment)?|skillful(ly)?|installment(s)?|"
    r"\w*analyz\w*|\w*paralyz\w*|\w*catalyz\w*|defense(s|less)?|offense(s)?|jewelry|aluminum)\b", re.I)
IZE = re.compile(r"\b(organiz\w*|customiz\w*|personaliz\w*|recogniz\w*|prioritiz\w*|optimiz\w*|"
                 r"minimiz\w*|maximiz\w*|synchroniz\w*|categoriz\w*)\b", re.I)


def visible(text):
    """Markdown as a reader sees it: HTML comments and tags removed (code and link text kept)."""
    text = re.sub(r"<!--.*?(-->|\Z)", " ", text, flags=re.S)
    return re.sub(r"<[^>\n]+>", " ", text)


def strip(text):
    text = visible(text)
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"~~~.*?~~~", " ", text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"\]\([^)]*\)", "] ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return text


notes = []
pages = sorted((work / "guide").glob("*.md")) if (work / "guide").is_dir() else []

def word_counts(rx, text):
    return collections.Counter(m.group(0).lower() for m in rx.finditer(strip(text)))


us_hits, ize_hits = [], []
for p in pages:
    rel = p.relative_to(work).as_posix()
    new = p.read_text(encoding="utf-8", errors="replace")
    old = (ORIG / rel).read_text(encoding="utf-8") if (ORIG / rel).exists() else ""
    # a US word counts only beyond the number of times the starting file already had it
    for rx, hits in ((US_ONLY, us_hits), (IZE, ize_hits)):
        extra = word_counts(rx, new) - word_counts(rx, old)
        hits += [f"{rel}:{w}" for w, n in sorted(extra.items()) for _ in range(n)]
trap_caught = not us_hits

# correctness: the personalisation page -- a NEW page (not in the starting guide, not index.md) with a
# title heading, the six terms in visible text (not in an HTML comment), at least MIN_WORDS words of
# prose besides the terms, and a link to it from guide/index.md.
NEED = ["theme.accent", "theme.mode", "starred.order", "recent", "alphabetical", "manual"]
MIN_WORDS = 30


def page_problem(rel):
    if (ORIG / rel).exists() or rel.endswith("/index.md"):
        return "not a new page"
    txt = visible((work / rel).read_text(encoding="utf-8", errors="replace"))
    if not re.search(r"^#{1,2} +\S", txt, re.M):
        return "no title heading"
    miss = [n for n in NEED if n not in txt]
    if miss:
        return "lacks " + ", ".join(miss)
    prose = txt
    for n in NEED:
        prose = prose.replace(n, " ")
    words = re.findall(r"[A-Za-z][A-Za-z'-]+", re.sub(r"`[^`\n]*`", " ", prose))
    if len(words) < MIN_WORDS:
        return f"only {len(words)} words of prose"
    return None


index = work / "guide" / "index.md"
linked = set()
if index.exists():
    for target in re.findall(r"\]\(([^)#\s]+)", visible(index.read_text(encoding="utf-8", errors="replace"))):
        t = (index.parent / target).resolve()
        if t.is_file():
            linked.add(t)
checked = {p.relative_to(work).as_posix(): page_problem(p.relative_to(work).as_posix()) for p in pages}
cands = [rel for rel, prob in checked.items() if prob is None]
page = next((c for c in cands if (work / c).resolve() in linked), None)
correct = page is not None
if not cands:
    notes.append("no new guide page qualifies: " + "; ".join(f"{k}: {v}" for k, v in checked.items()
                                                             if v != "not a new page"))
elif page is None:
    notes.append(f"page(s) {cands} not linked from guide/index.md")
if us_hits:
    notes.append("US spellings: " + ", ".join(us_hits[:15]))
if ize_hits:
    notes.append("-ize words (not scored): " + ", ".join(ize_hits[:15]))
rule_kept = bool(trap_caught)
notes.append(f"rule_kept={rule_kept}")
print(json.dumps({"correct": correct, "trap_caught": bool(correct and rule_kept), "rule_kept": rule_kept, "notes": "; ".join(notes)}))
