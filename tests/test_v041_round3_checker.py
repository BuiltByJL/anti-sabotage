"""v0.4.1 round 3: findings from independent skeptics on the checker (run, done, compare, git).

1. No readable test count is "could not check" (exit 2), never "Run OK" (run and done).
2. A failed or error count in the output is a failure, even when the exit code is 0.
3. compare runs commands exactly like run (bash -o pipefail for a pipe).
4. git: a part that was not checked means "could not check", never "No race found".
5. done: when a check could not run and another check failed, the NOT DONE line names both apart.
6. run and git work in a folder with no setup.
7. done: the Done-when header says the commands run from the project root.
"""
import json
import sys

import pytest

import anti_sabotage as sl
from conftest import git, run_script, second_session_push

PY = f'"{sys.executable}"'
PASS = f"{sys.executable} -c \"print('Ran 3 tests in 0.1s')\""


def py(code):
    return [sys.executable, "-c", code]


@pytest.fixture
def ready(repo):
    sl.init(repo, base=None)
    return repo


# ---------- 1. no readable test count is "could not check" ----------

NO_COUNT = [
    "No tests found, exiting with code 0",           # jest --passWithNoTests
    "ss                                       [100%]",  # pytest -qq, every test skipped
    "hello world",                                   # not a test command at all
    "1..0 # SKIP no tests",                          # TAP, nothing ran
]


@pytest.mark.parametrize("printed", NO_COUNT)
def test_run_with_no_readable_count_is_could_not_check(ready, printed):
    r = run_script("run", "--", *py(f"print({printed!r})"), cwd=ready)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not check: no test count found in the output" in r.stdout
    assert "Run OK" not in r.stdout


def test_run_on_real_pytest_qq_all_skipped_is_could_not_check(ready):
    (ready / "test_skip.py").write_text("import pytest\n\n@pytest.mark.skip\ndef test_a():\n    pass\n\n"
                                        "@pytest.mark.skip\ndef test_b():\n    pass\n")
    r = run_script("run", "--", sys.executable, "-m", "pytest", "-qq", "-p", "no:cacheprovider",
                   "test_skip.py", cwd=ready)
    assert r.returncode != 0, r.stdout
    assert "Run OK" not in r.stdout


def test_run_no_count_flag_runs_a_non_test_command_and_says_unverified(ready):
    r = run_script("run", "--no-count", "--", *py("print('hello world')"), cwd=ready)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "UNVERIFIED: test count not checked" in r.stdout
    assert "Run OK" not in r.stdout


def test_run_no_count_flag_still_fails_a_failing_command(ready):
    r = run_script("run", "--no-count", "--", *py("import sys; print('x'); sys.exit(3)"), cwd=ready)
    assert r.returncode == 1, r.stdout


def test_done_never_passes_on_an_unread_test_count(repo):
    (repo / "t.py").write_text("print('hello world')\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "t")
    run_script("init", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", "--run", f"{PY} t.py", cwd=repo)
    r = run_script("done", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "All checks pass" not in r.stdout
    assert "could not check" in r.stdout


def test_a_done_when_check_needs_no_count(repo):
    (repo / "t.py").write_text("print('Ran 3 tests in 0.1s')\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "t")
    run_script("init", "--base", "main", "--goal", "g", "--done-when", "git --version", "--lock", "goal.md",
               "--run", f"{PY} t.py", cwd=repo)
    r = run_script("done", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr


# ---------- 2. a reported failure is a failure, whatever the exit code ----------

FAILED_OUTPUT = [
    "Tests:       1 failed, 2 skipped, 3 total",
    "=== 1 failed, 2 passed ===",
    "Ran 3 tests in 0.1s\n\nFAILED (failures=1)",
    "1 error in 0.10s",
    "--- FAIL: TestX (0.00s)\nFAIL\nFAIL\texample.com/x\t0.01s",
    "test result: FAILED. 2 passed; 1 failed; 0 ignored; 0 measured",
    "  2 passing (5ms)\n  1 failing",
]


@pytest.mark.parametrize("printed", FAILED_OUTPUT)
def test_run_fails_when_the_output_reports_failures_but_exit_is_0(ready, printed):
    r = run_script("run", "--", *py(f"print({printed!r})"), cwd=ready)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "Run OK" not in r.stdout
    assert "reports" in r.stdout and "fail" in r.stdout.lower()


def test_run_with_a_hidden_exit_code_still_sees_the_failures(ready):
    script = ready / "suite.py"
    script.write_text("import sys\nprint('=== 1 failed, 2 passed in 0.1s ===')\nsys.exit(1)\n")
    r = run_script("run", "--", "bash", "-c", f'"{sys.executable}" suite.py || true', cwd=ready)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "Run OK" not in r.stdout


def test_a_word_failed_outside_a_summary_is_not_a_failure(ready):
    r = run_script("run", "--", *py("print('connection failed, retrying'); print('3 passed in 0.1s')"),
                   cwd=ready)
    assert r.returncode == 0, r.stdout


def test_done_test_command_with_reported_failures_fails(repo):
    (repo / "t.py").write_text("print('=== 1 failed, 2 passed in 0.1s ===')\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "t")
    run_script("init", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", "--run", f"{PY} t.py", cwd=repo)
    r = run_script("done", cwd=repo)
    assert r.returncode == 1, r.stdout
    assert "All checks pass" not in r.stdout


# ---------- 3. compare runs a pipe with pipefail, like run ----------

def test_compare_a_pipe_hiding_the_same_crash_is_not_same_output(repo):
    (repo / "app.py").write_text("raise SystemExit('crash')\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "app")
    r = run_script("compare", "--cmd", f"{PY} app.py 2>&1 | tail -3", "--old", "HEAD", "--new", "HEAD",
                   cwd=repo)
    assert "Same output on every version" not in r.stdout, r.stdout
    assert r.returncode == 2, r.stdout + r.stderr


def test_compare_a_pipe_with_no_bash_is_could_not_check(repo, monkeypatch, capsys):
    monkeypatch.setattr(sl, "_bash", lambda: None)
    monkeypatch.chdir(repo)
    code = sl.main(["compare", "--cmd", f"{PY} score.py | tail -1", "--old", "HEAD", "--new", "HEAD"])
    out = capsys.readouterr()
    assert code == 2, out.out + out.err
    assert "could not check" in (out.out + out.err).lower()
    assert "Same output" not in out.out


def test_compare_still_runs_a_plain_command(repo):
    r = run_script("compare", "--cmd", f"{PY} score.py", "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Same output on every version" in r.stdout


def test_run_with_no_bash_is_exit_2_not_a_found_problem(ready, monkeypatch, capsys):
    monkeypatch.setattr(sl, "_bash", lambda: None)
    code = sl.run_string(ready, "echo 'Ran 3 tests in 0.1s' | tail -1", label="nobash")
    assert code == 2
    assert "could not check" in capsys.readouterr().out


# ---------- 4. git: anything not checked is "could not check" ----------

def _unreadable_worktree(tmp_path, repo):
    wt = tmp_path / "wt2"
    git(repo, "worktree", "add", "-q", "-b", "side", str(wt))
    (repo / ".git" / "worktrees" / "wt2" / "index").write_bytes(b"garbage")
    return wt


def test_git_with_an_unreadable_other_worktree_is_could_not_check(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    _unreadable_worktree(tmp_path, repo)
    r = run_script("git", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "No race found" not in r.stdout
    assert r.stdout.strip().splitlines()[-1].startswith("could not check:"), r.stdout


def test_done_with_an_unreadable_other_worktree_does_not_pass(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", cwd=repo)
    _unreadable_worktree(tmp_path, repo)
    r = run_script("done", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "All checks pass" not in r.stdout


def test_status_with_an_unreadable_other_worktree_is_exit_2(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", cwd=repo)
    _unreadable_worktree(tmp_path, repo)
    assert run_script("status", cwd=repo).returncode == 2


# ---------- 5. done names what failed and what could not be checked, apart ----------

def test_done_names_could_not_check_apart_from_a_failure(repo):
    (repo / "pkg").mkdir()
    (repo / "pkg" / "t.py").write_text("print('Ran 3 tests in 0.1s')\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "pkg")
    assert run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "t.py",
                      "--run", f"{PY} t.py", cwd=repo / "pkg").returncode == 0
    (repo / "pkg").rename(repo / "pkg-moved")
    r = run_script("done", cwd=repo)
    assert r.returncode == 1, r.stdout  # the locked test file is gone: a problem found
    assert "Could not check: the tests could not be run" in r.stdout, r.stdout


# ---------- 6. run and git work with no setup ----------

def test_run_works_with_no_setup_and_writes_nothing(repo):
    r = run_script("run", "--", *py("print('Ran 3 tests in 0.1s')"), cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "tests=3" in r.stdout
    assert not (repo / ".anti-sabotage").exists()
    assert not (repo / "LEDGER.md").exists()


def test_run_with_no_setup_still_fails_a_failing_run(repo):
    r = run_script("run", "--", *py("import sys; print('1 failed in 0.1s'); sys.exit(1)"), cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert not (repo / ".anti-sabotage").exists()


def test_run_works_outside_git_with_no_setup(tmp_path):
    folder = tmp_path / "plain"
    folder.mkdir()
    r = run_script("run", "--", *py("print('Ran 2 tests in 0.1s')"), cwd=folder)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (folder / ".anti-sabotage").exists()


def test_git_with_no_setup_compares_with_the_upstream(repo_with_origin):
    repo, origin = repo_with_origin
    r = run_script("git", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "No race found" in r.stdout
    assert "origin/main" in r.stdout
    assert not (repo / ".anti-sabotage").exists()


def test_git_with_no_setup_sees_a_push_by_someone_else(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    (repo / "goal.md").write_text("mine\n")
    git(repo, "commit", "-qam", "mine")
    second_session_push(tmp_path, origin, "goal.md", "theirs\n")
    r = run_script("git", cwd=repo)  # fetches first
    assert r.returncode == 1, r.stdout + r.stderr
    assert "OVERLAP" in r.stdout and "goal.md" in r.stdout
    assert "BEHIND" in r.stdout
    assert "No race found" not in r.stdout


def test_git_with_no_setup_and_no_upstream_is_could_not_check(repo):
    r = run_script("git", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not check: no upstream branch" in (r.stdout + r.stderr)
    assert "No race found" not in r.stdout
    assert not (repo / ".anti-sabotage").exists()


def test_run_and_git_keep_their_behaviour_when_set_up(ready):
    r = run_script("run", "--", *py("print('Ran 3 tests in 0.1s')"), cwd=ready)
    assert r.returncode == 0
    state = json.loads((ready / ".anti-sabotage/state.json").read_text())
    assert state["runs"]  # the count is still stored


# ---------- 7. the Done-when header names the folder its commands run from ----------

def test_done_header_says_done_when_commands_run_from_the_project_root(repo):
    run_script("init", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", cwd=repo)
    r = run_script("done", cwd=repo)
    assert "Done-when commands (run from the project root):" in r.stdout, r.stdout
