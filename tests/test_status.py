"""0.3.0: session start is one `status` call."""
import anti_sabotage as sl
from conftest import run_script, second_session_push

LEDGER = """# LEDGER

## Goal
Parser handles empty files.

## Constraints
- "don't touch the public API" (first message)

## Done when
- [ ] tests pass

## Mode
sprint

## Claims
date | claim | evidence | checked by | commit

## Dead ends
date | tried | why it failed | retry only if
2026-12-01 | regex parser | fails on nested quotes | never

## Open (not done or not checked)
- Windows not tested

## Handoff
next: write the empty-file test
"""


def ready(repo, base=None):
    (repo / "LEDGER.md").write_text(LEDGER, encoding="utf-8")
    sl.init(repo, base=base)
    sl.lock(repo, ["LEDGER.md", "goal.md"])


def test_status_shows_what_a_new_session_needs_in_one_call(repo):
    ready(repo, base="main")  # round 5: with no base at all, the base is "could not check" (exit 2)
    r = run_script("status", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    for text in ["sprint", "don't touch the public API", "regex parser", "Windows not tested",
                 "write the empty-file test", "unchanged"]:
        assert text in r.stdout, text
    assert "date | tried" not in r.stdout  # table headers and placeholders are not repeated


def test_status_reports_drift(repo):
    ready(repo)
    (repo / "goal.md").write_text("goal v2\n")
    r = run_script("status", cwd=repo)
    assert r.returncode == 1
    assert "CHANGED: goal.md" in r.stdout


def test_status_reports_a_moved_base(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    ready(repo, base="main")
    second_session_push(tmp_path, origin, "score.py", "print('theirs')\n")
    r = run_script("status", cwd=repo)
    assert r.returncode == 1
    assert "MOVED" in r.stdout


def test_status_skips_template_placeholders(repo):
    sl.init(repo, base=None)
    r = run_script("status", cwd=repo)
    assert "(the user's limits" not in r.stdout
    assert "(10 lines max" not in r.stdout
