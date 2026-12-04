import pytest

import anti_sabotage as sl
from conftest import run_script, second_session_push

LEDGER = """# LEDGER

## Goal
Parser handles empty files.

## Done when
- [x] pytest passes
- [x] empty file gives []

## Claims

## Open (not done or not checked)
- Windows not tested
"""


@pytest.fixture
def ready(repo):
    (repo / "LEDGER.md").write_text(LEDGER, encoding="utf-8")
    # v0.4.1: with no test command and no --no-tests, done cannot pass; round 5: nor with no base at all
    sl.init(repo, base="main", no_tests=True)
    return repo


def test_all_pass_exits_0_and_names_the_reviewer_brief(ready):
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
    sl.init(repo, base="main", no_tests=True)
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


# ---------- 0.3.0: one-call gate, conditional reviewer ----------

import json
import sys

from conftest import git

PASS = f"{sys.executable} -c \"print('Ran 3 tests in 0.1s')\""
FAIL = f"{sys.executable} -c \"import sys; print('Ran 3 tests in 0.1s'); sys.exit(1)\""


def gate_ready(repo, done_when=PASS, run=PASS, base="main"):
    args = ["init", "--goal", "g", "--done-when", done_when, "--lock", "goal.md", "--run", run]
    if base:
        args += ["--base", base]
    r = run_script(*args, cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    return repo


def test_done_runs_the_locked_tests_and_ticks_done_when_from_the_run(repo):
    gate_ready(repo)
    r = run_script("done", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"- [x] `{PASS}`" in (repo / "LEDGER.md").read_text(encoding="utf-8")


def test_done_fails_and_leaves_the_box_unticked_when_the_check_fails(repo):
    gate_ready(repo, done_when=FAIL)
    r = run_script("done", cwd=repo)
    assert r.returncode == 1
    assert f"- [ ] `{FAIL}`" in (repo / "LEDGER.md").read_text(encoding="utf-8")


def test_done_unticks_a_hand_ticked_box_whose_command_now_fails(repo):
    gate_ready(repo, done_when=FAIL)
    p = repo / "LEDGER.md"
    p.write_text(p.read_text(encoding="utf-8").replace("- [ ] `", "- [x] `"), encoding="utf-8")
    assert run_script("done", cwd=repo).returncode == 1
    assert f"- [ ] `{FAIL}`" in p.read_text(encoding="utf-8")


def test_done_fails_when_the_locked_test_run_fails(repo):
    gate_ready(repo)
    state = json.loads((repo / ".anti-sabotage/state.json").read_text())
    state["test_cmd"] = FAIL
    (repo / ".anti-sabotage/state.json").write_text(json.dumps(state))
    r = run_script("done", cwd=repo)
    assert r.returncode == 1
    assert "tests" in r.stdout.lower()


def test_done_after_my_own_push_needs_no_accept_base(repo_with_origin):
    repo, origin = repo_with_origin
    gate_ready(repo)
    (repo / "goal.md").write_text("done\n")
    git(repo, "commit", "-qam", "step")
    git(repo, "push", "-q", "origin", "main")
    sl.lock(repo, ["goal.md"])
    r = run_script("done", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "MOVED" not in r.stdout


def test_reviewer_not_needed_for_a_small_clean_diff(repo):
    gate_ready(repo)
    r = run_script("done", cwd=repo)
    assert "Reviewer: not needed" in r.stdout, r.stdout


def test_reviewer_needed_for_a_large_diff(repo):
    gate_ready(repo)
    (repo / "big.py").write_text("x = 1\n" * 301)
    git(repo, "add", "big.py")
    r = run_script("done", cwd=repo)
    assert r.returncode == 0, r.stdout
    assert "Reviewer: needed" in r.stdout and "large" in r.stdout


def test_reviewer_needed_for_many_files(repo):
    gate_ready(repo)
    for i in range(11):
        (repo / f"f{i}.py").write_text("x\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "many")
    assert "Reviewer: needed" in run_script("done", cwd=repo).stdout


def test_reviewer_needed_after_a_checker_failed_then_cleared_by_a_pass(repo):
    gate_ready(repo)
    (repo / "goal.md").write_text("goal v2\n")
    assert run_script("drift", cwd=repo).returncode == 1
    sl.lock(repo, ["goal.md"])  # re-locked after logging why
    r = run_script("done", "--final", cwd=repo)  # 0.3.1 (B3): only a final pass clears the signal
    assert r.returncode == 0, r.stdout
    assert "Reviewer: needed" in r.stdout and "goal.md" in r.stdout
    assert "Reviewer: not needed" in run_script("done", cwd=repo).stdout  # cleared by the final pass


def test_a_plain_failing_test_during_work_does_not_force_a_review(repo):
    gate_ready(repo)
    assert run_script("run", "--label", "tests", "--", *FAIL_ARGV, cwd=repo).returncode == 1
    assert "Reviewer: not needed" in run_script("done", cwd=repo).stdout


def test_a_dropped_test_count_forces_a_review(repo):
    gate_ready(repo)
    one = [sys.executable, "-c", "print('Ran 1 test in 0.1s')"]
    assert run_script("run", "--label", "tests", "--", *one, cwd=repo).returncode == 1
    assert "Reviewer: needed" in run_script("done", cwd=repo).stdout


def test_reviewer_needed_when_the_diff_size_is_unknown(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "goal.md").write_text("g\n")
    gate_ready(plain, base=None)
    # 0.3.1 (B9): outside git the size comes from a snapshot; with none (folder too big) it is unknown.
    sp = plain / ".anti-sabotage/state.json"
    state = json.loads(sp.read_text())
    state["snapshot"] = None
    sp.write_text(json.dumps(state))
    r = run_script("done", cwd=plain)
    assert "Reviewer: needed" in r.stdout and "unknown" in r.stdout


FAIL_ARGV = [sys.executable, "-c", "import sys; print('Ran 3 tests in 0.1s'); sys.exit(1)"]
