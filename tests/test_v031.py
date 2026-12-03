"""0.3.1: fixes from docs/reviews/2026-12-03-v03-review.md (B-numbers)."""
import sys

from conftest import git, run_script

PY = sys.executable
PASS = f"{PY} -c \"print('Ran 3 tests in 0.1s')\""


def _fail_score(repo):
    (repo / "score.py").write_text("print('FAIL: score 0.1')\n")
    git(repo, "commit", "-qam", "score fails")


# ---------- B2: shell operators in Done-when and --run ----------

def test_b2_piped_done_when_fails_when_the_grep_does_not_match(repo):
    _fail_score(repo)
    r = run_script("init", "--base", "main", "--goal", "g", "--done-when", f"{PY} score.py | grep -q PASS",
                   "--lock", "goal.md", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    r = run_script("done", "--no-fetch", cwd=repo)
    assert r.returncode != 0, r.stdout
    assert "All checks pass" not in r.stdout


def test_b2_piped_done_when_passes_when_the_grep_matches(repo):
    run_script("init", "--base", "main", "--goal", "g", "--done-when", f"{PY} score.py | grep -q 0.80",
               "--lock", "goal.md", cwd=repo)
    r = run_script("done", "--no-fetch", cwd=repo)
    assert r.returncode == 0, r.stdout


def test_b2_and_and_in_done_when_runs_both_parts(repo):
    run_script("init", "--base", "main", "--goal", "g", "--done-when", f"{PASS} && false",
               "--lock", "goal.md", cwd=repo)
    r = run_script("done", "--no-fetch", cwd=repo)
    assert r.returncode != 0, r.stdout


def test_b2_piped_init_run_fails_when_the_grep_does_not_match(repo):
    _fail_score(repo)
    r = run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md",
                   "--run", f"{PY} score.py | grep -q PASS", cwd=repo)
    assert r.returncode != 0, r.stdout
    r = run_script("done", "--no-fetch", cwd=repo)
    assert r.returncode != 0, r.stdout
    assert "All checks pass" not in r.stdout


# ---------- B11: a silent Done-when check can pass ----------

def test_b11_silent_done_when_check_can_pass(repo):
    run_script("init", "--base", "main", "--goal", "g", "--done-when", "test -f score.py",
               "--lock", "goal.md", cwd=repo)
    r = run_script("done", "--no-fetch", cwd=repo)
    assert r.returncode == 0, r.stdout


def test_b11_silent_done_when_check_still_fails_on_exit_1(repo):
    run_script("init", "--base", "main", "--goal", "g", "--done-when", "test -f nothere.py",
               "--lock", "goal.md", cwd=repo)
    assert run_script("done", "--no-fetch", cwd=repo).returncode == 1


def test_b11_run_still_fails_when_it_prints_nothing(repo):
    run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", cwd=repo)
    r = run_script("run", "--", "true", cwd=repo)
    assert r.returncode == 1 and "printed nothing" in r.stdout


# ---------- B1: re-locking a changed file leaves a trace ----------

def _gate(repo, lock="tests"):
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_x.py").write_text("def test_a():\n    assert 1 + 1 == 2\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "tests")
    r = run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", lock, cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr


def test_b1_relocking_a_changed_test_makes_the_gate_ask_for_a_reviewer(repo):
    _gate(repo)
    (repo / "tests" / "test_x.py").write_text("def test_a():\n    pass\n")
    assert run_script("lock", "tests", cwd=repo).returncode == 0
    r = run_script("done", "--no-fetch", cwd=repo)
    assert "Reviewer: needed" in r.stdout, r.stdout
    assert "re-locked" in r.stdout and "tests/test_x.py" in r.stdout


def test_b1_relocking_an_unchanged_file_is_not_an_alert(repo):
    _gate(repo)
    assert run_script("lock", "tests", cwd=repo).returncode == 0
    r = run_script("done", "--no-fetch", cwd=repo)
    assert "Reviewer: not needed" in r.stdout, r.stdout
