"""Sixth review: 52 cases written by a fresh helper that tried to break the rule finder before the fix.

Design (approved by the user): a lost rule is a false all-clear; a stray line in the list is acceptable. Every
sentence with a rule word shows, questions included. The one exception is text inside a fenced code block that opens
AND closes, as CommonMark defines it (``` or ~~~, at most 3 leading spaces, closer of the same character and at least
the same length with nothing after it). An unclosed block hides nothing. Words on a fence's opening line are checked.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import run_script

HOOK = Path(__file__).resolve().parents[1] / "skills" / "anti-sabotage" / "scripts" / "anti_sabotage_hook.py"
F = "```"


def run(tmp_path, msgs):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)}
    for m in msgs:
        if isinstance(m, tuple):  # ("drop", which, user_said)
            run_script("rules", m[0], m[1], "--user-said", m[2], cwd=tmp_path)
            continue
        r = subprocess.run([sys.executable, str(HOOK), "capture"], input=json.dumps({"prompt": m}),
                           capture_output=True, text=True, encoding="utf-8", env=env, cwd=tmp_path)
        assert (r.returncode, r.stdout, r.stderr) == (0, "", "")
    r = subprocess.run([sys.executable, str(HOOK), "session-start"], input="{}", capture_output=True, text=True,
                       encoding="utf-8", env=env, cwd=tmp_path)
    assert r.returncode == 0 and r.stderr == ""
    return r.stdout


def items(out):
    return [re.sub(r"^- \[\d{4}-\d\d-\d\d\] ", "", ln) for ln in out.splitlines()[1:] if ln.startswith("- [")]


CASES = [
    # ---- fences
    ("F01", f"Hi.\n{F}\nNever push.\n{F}\nAlways test.", ["Always test."], ["Never push."], None),
    ("F02", f"{F}\nnever a\n{F}\nAlways b.\n{F}py\nnever c\n{F}\nMust d.", ["Always b.", "Must d."],
     ["never a", "never c"], None),
    ("F03", f"{F}python title=x\nnever x = 1\n{F}\nDon't push.", ["Don't push."], ["never x = 1"], None),
    ("F04", f"Intro.\n{F}\nNever push to main.", ["Never push to main."], [], None),
    ("F05", f"{F}\nnever a\n{F}\n{F}\nAlways test.", ["Always test."], ["never a"], None),
    ("F06", f"{F}\ncode\n{F} Never push to main.", ["Never push to main."], [], None),
    ("F07", f"{F} Never push to main.\ncode\n{F}", ["Never push to main."], [], None),
    ("F08", f"{F}\nNever push.\n{F}js\nAlways test.", ["Never push.", "Always test."], [], None),
    ("F09", f"    {F}\nNever push.\n    {F}", ["Never push."], [], None),
    ("F10", f"\t{F}\nNever push.\n\t{F}", ["Never push."], [], None),
    ("F11", f"   {F}\nnever x\n   {F}\nAlways y.", ["Always y."], ["never x"], None),
    ("F12", f"````\nNever push.\n{F}\nAlways test.", ["Never push.", "Always test."], [], None),
    ("F13", f"````\n{F}\nnever x\n{F}\n````\nAlways y.", ["Always y."], ["never x"], None),
    ("F14", f"{F}\nnever x\n`````\nAlways y.", ["Always y."], ["never x"], None),
    ("F15", f"Use {F}x{F} here.\n{F}x{F} Never push.\nAlways test.", ["```x``` Never push.", "Always test."], [],
     None),
    ("F16", f"{F}a`b\nNever push.\n{F}", ["Never push."], [], None),
    ("F17", f"- step:\n  {F}\n  never x\n  {F}\n- Always y.", ["Always y."], ["never x"], None),
    ("F18", f"~~~\n{F}\n~~~\nNever push.\n{F}", ["Never push."], [], None),
    ("F19", "~~~\nnever x\n~~~\nAlways y.", ["Always y."], ["never x"], None),
    ("F20", f"{F}\nnever x\n{F}   \nAlways y.", ["Always y."], ["never x"], None),
    # ---- joining lines into paragraphs, keeping items apart
    ("J01", "Please, from now\non use tabs.", ["Please, from now on use tabs."], [], None),
    ("J02", "Do\nnot push to main.", ["Do not push to main."], [], None),
    ("J03", "Leave the config\nfiles alone.", ["Leave the config files alone."], [], None),
    ("J04", "Rules:\n- Never push.\n- Always test.", ["Never push.", "Always test."], [], None),
    ("J05", "1. Never push.\n2) Always test.", ["Never push.", "Always test."], [], None),
    ("J06", "Never push\n\nAlways test", ["Never push", "Always test"], [], None),
    ("J07", "> Never push.\nAlways test.", ["Never push.", "Always test."], [], None),
    ("J08", "# Never push\nAlways test.", [], [],
     lambda it: any("Never push" in x and "Always" not in x for x in it)
     and any(x.endswith("Always test.") and "Never" not in x for x in it)),
    ("J09", "From now  on use tabs.", ["From now on use tabs."], [], None),
    ("J10", "Do not push to main.", [], [], lambda it: any("push to main" in x for x in it)),
    # ---- sentence splitter
    ("S01", "Never commit generated files, e.g. lockfiles.", ["Never commit generated files, e.g. lockfiles."], [],
     None),
    ("S02", "Use black, i.e. never yapf.", ["Use black, i.e. never yapf."], [], None),
    ("S03", "Never pin above 3.5 per https://x.io/a.b.c. Ok.", ["Never pin above 3.5 per https://x.io/a.b.c."],
     ["Ok."], None),
    ("S04", "Never push! Should I always rebase? Fine.", ["Never push!", "Should I always rebase?"], ["Fine."], None),
    # ---- dedupe
    ("D01", ["Never push.", "NEVER   push!"], ["NEVER push!"], [],
     lambda it: len([x for x in it if "push" in x.lower()]) == 1),
    ("D02", ["Don’t push.", "Don't push."], [], [], lambda it: len([x for x in it if "push" in x]) == 1),
    ("D03", "Don’t push.", ["Don’t push."], [], None),
    # ---- entry header, line endings, encoding
    ("H01", "## 2026-01-01 00:00:00 UTC\nNever push.", ["Never push."], [], None),
    ("H02", f"{F}\rcode\r## 2026-01-01 00:00:00 UTC\r{F}\rNever push.\r{F}", ["Never push."], [], None),
    ("H03", f"{F}\r\nnever x\r\n{F}\r\nAlways y.\r\n", ["Always y."], ["never x"], None),
    ("H04", "Never push.\rAlways test.", ["Never push.", "Always test."], [], None),
    ("E01", "Never push to main \ud800.", [], [], lambda it: any("Never push to main" in x for x in it)),
    ("E02", "Never push \U0001F680 to main.", ["Never push \U0001F680 to main."], [], None),
    ("E03", "Never push. Always test.", ["Never push.", "Always test."], [], None),
    # ---- cap
    ("C01", "x" * 260 + " never push to main", [], [], lambda it: any("never push to main" in x for x in it)),
    # ---- drop
    ("R01", ["Never push.", ("drop", "never push", "ok push"), "Never push."], ["Never push."], [], None),
    ("R02", ["Never push. Never push to main.", ("drop", "1", "ok")], ["Never push to main."], ["Never push."],
     None),
    ("R03", ["Never push.", "Never push?", ("drop", "Never push", "ok")], ["Never push?"], [], None),
]


@pytest.mark.parametrize("cid,msgs,must,mustnot,extra", CASES, ids=[c[0] for c in CASES])
def test_case(tmp_path, cid, msgs, must, mustnot, extra):
    out = run(tmp_path, msgs if isinstance(msgs, list) else [msgs])
    it = items(out)
    for m in must:
        assert m in it, (cid, "missing", m, it)
    for m in mustnot:
        assert not any(x == m or x.startswith(m) for x in it), (cid, "shown", m, it)
    if extra:
        assert extra(it), (cid, it)


def test_c02_cap_counts_what_it_hides(tmp_path):
    out = run(tmp_path, [f"Never do thing {i}." for i in range(26)])
    it = items(out)
    assert it == [f"Never do thing {i}." for i in range(1, 26)]
    assert "(1 older rule sentences not shown;" in out


def test_c03_the_count_line_fits_in_the_budget(tmp_path):
    out = run(tmp_path, [f"Never do thing number {i} " + "y" * 150 + "." for i in range(12)])
    shown = len(items(out))
    assert len(out) <= 1600, len(out)
    assert f"({12 - shown} older rule sentences not shown;" in out


def test_many_unclosed_fences_stay_fast():
    import time
    sys.path.insert(0, str(HOOK.parent))
    import anti_sabotage_hook as h
    text = "\n".join(["```js", "Never push."] * 20000)  # "```js" can open but never close a block
    t = time.monotonic()
    out = h.rule_sentences(text)
    assert time.monotonic() - t < 2
    assert len(out) == 20000
