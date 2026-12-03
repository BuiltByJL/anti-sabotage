import pytest

import anti_sabotage as sl
from conftest import run_script, second_session_push

LEDGER = """# LEDGER

## Goal
Parser handles empty files.

## Done when
- [x] `pytest -q` passes
- [x] empty file gives []

## Claims

## Open (not done or not checked)
- Windows not tested
"""


@pytest.fixture
def ready(repo):
    (repo / "LEDGER.md").write_text(LEDGER, encoding="utf-8")
    sl.init(repo, base=None)
    return repo


def test_all_pass_exits_0_and_still_asks_for_a_review(ready):
    sl.lock(ready, ["goal.md"])
    r = run_script("done", cwd=ready)
    assert r.returncode == 0, r.stdout
    assert "reviewer-brief.md" in r.stdout
    assert "Windows not tested" in r.stdout  # Open items are listed


def test_unticked_box_fails(ready):
    (ready / "LEDGER.md").write_text(LEDGER.replace("- [x] empty", "- [ ] empty"), encoding="utf-8")
    r = run_script("done", cwd=ready)
    assert r.returncode == 1
    assert "empty file gives []" in r.stdout


def test_no_done_when_checks_fails(ready):
    (ready / "LEDGER.md").write_text("# LEDGER\n\n## Goal\nx\n\n## Done when\n\n## Claims\n", encoding="utf-8")
    assert run_script("done", cwd=ready).returncode == 1


def test_drift_fails_done(ready):
    sl.lock(ready, ["goal.md"])
    (ready / "goal.md").write_text("goal v2\n")
    r = run_script("done", cwd=ready)
    assert r.returncode == 1
    assert "CHANGED: goal.md" in r.stdout


def test_moved_base_fails_done(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    (repo / "LEDGER.md").write_text(LEDGER, encoding="utf-8")
    sl.init(repo, base="main")
    second_session_push(tmp_path, origin, "goal.md", "theirs\n")
    r = run_script("done", cwd=repo)
    assert r.returncode == 1
    assert "MOVED" in r.stdout


def test_unreachable_remote_is_could_not_check(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    (repo / "LEDGER.md").write_text(LEDGER, encoding="utf-8")
    sl.init(repo, base="main")
    sl.lock(repo, ["goal.md"])
    origin.rename(tmp_path / "gone.git")
    r = run_script("done", cwd=repo)
    assert r.returncode == 2  # R10: the only failure is "could not check"
    assert "could not reach the remote" in r.stdout
    assert "All checks pass" not in r.stdout


def test_r10_done_takes_no_fetch(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    (repo / "LEDGER.md").write_text(LEDGER, encoding="utf-8")
    sl.init(repo, base="main")
    sl.lock(repo, ["goal.md"])
    origin.rename(tmp_path / "gone.git")
    r = run_script("done", "--no-fetch", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr


def test_r10_could_not_check_plus_a_real_failure_is_1(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    (repo / "LEDGER.md").write_text(LEDGER, encoding="utf-8")
    sl.init(repo, base="main")
    sl.lock(repo, ["goal.md"])
    (repo / "goal.md").write_text("changed\n")
    origin.rename(tmp_path / "gone.git")
    assert run_script("done", cwd=repo).returncode == 1


def test_r10_nothing_locked_fails_done(ready):
    r = run_script("done", cwd=ready)
    assert r.returncode == 1
    assert "nothing is locked" in r.stdout.lower()


def test_missing_ledger_fails_done(ready):
    (ready / "LEDGER.md").unlink()
    assert run_script("done", cwd=ready).returncode == 1


def test_done_without_init_is_setup_error(repo):
    assert run_script("done", cwd=repo).returncode == 2
