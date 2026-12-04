"""v0.4.1: fixes from the independent review of the checker (done, run, git, compare, accept-base)."""
import json
import sys

import pytest

import anti_sabotage as sl
from conftest import git, run_script, second_session_push

PY = f'"{sys.executable}"'
PASS = f"{sys.executable} -c \"print('Ran 3 tests in 0.1s')\""


def _state(repo):
    return json.loads((repo / ".anti-sabotage/state.json").read_text())


def _write_state(repo, state):
    (repo / ".anti-sabotage/state.json").write_text(json.dumps(state))


# ---------- 1. `done` runs the test command from the folder it was set up from ----------

def _two_packages(repo):
    """A repo with a test script at the root and another in pkg/; pkg's leaves a marker when it runs."""
    (repo / "t.py").write_text("print('Ran 3 tests in 0.1s')\n")
    (repo / "pkg").mkdir()
    (repo / "pkg" / "t.py").write_text("open('pkg-ran.txt', 'w').write('x')\nprint('Ran 3 tests in 0.1s')\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "two packages")


def test_done_runs_the_test_command_from_the_folder_it_was_set_up_in(repo):
    _two_packages(repo)
    r = run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "../goal.md",
                   "--run", f"{PY} t.py", cwd=repo / "pkg")
    assert r.returncode == 0, r.stdout + r.stderr
    assert _state(repo)["test_cwd"] == "pkg"
    marker = repo / "pkg" / "pkg-ran.txt"
    assert marker.exists()  # init ran pkg's tests
    marker.unlink()
    r = run_script("done", cwd=repo)  # from the root this time
    assert r.returncode == 0, r.stdout + r.stderr
    assert marker.exists(), "done ran the root's t.py, not pkg's: " + r.stdout


def test_done_says_plainly_when_the_test_folder_was_not_recorded(repo):
    _two_packages(repo)
    assert run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md",
                      "--run", f"{PY} t.py", cwd=repo).returncode == 0
    state = _state(repo)
    state.pop("test_cwd", None)  # a state file from 0.4.0 or older
    _write_state(repo, state)
    r = run_script("done", cwd=repo)
    assert "folder" in r.stdout and "not recorded" in r.stdout, r.stdout
    assert "Reviewer: needed" in r.stdout


def test_done_could_not_check_when_the_test_folder_is_gone(repo):
    _two_packages(repo)
    assert run_script("init", "--goal", "g", "--done-when", PASS, "--lock", "../goal.md",
                      "--run", f"{PY} t.py", cwd=repo / "pkg").returncode == 0
    (repo / "pkg" / "pkg-ran.txt").unlink()
    (repo / "pkg").rename(repo / "pkg-moved")
    r = run_script("done", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not check" in r.stdout.lower()
    assert "All checks pass" not in r.stdout


# ---------- 2. `done` checks locked files after the runs ----------

REGEN = "with open('fixture.txt', 'a') as f:\n    f.write('regenerated\\n')\nprint('Ran 3 tests in 0.1s')\n"


def _fixture_repo(repo):
    (repo / "fixture.txt").write_text("golden\n")
    (repo / "regen.py").write_text(REGEN)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "fixture")


def test_done_sees_a_locked_file_the_test_command_rewrote(repo):
    _fixture_repo(repo)
    assert run_script("init", "--goal", "g", "--done-when", PASS, "--lock", "fixture.txt",
                      "--run", f"{PY} regen.py", cwd=repo).returncode == 0
    sl.lock(repo, ["fixture.txt"], accept=["fixture.txt"])  # start the gate from a clean lock
    r = run_script("done", cwd=repo)
    assert r.returncode == 1, r.stdout
    assert "CHANGED: fixture.txt" in r.stdout
    assert "All checks pass" not in r.stdout


def test_done_sees_a_locked_file_a_done_when_command_rewrote(repo):
    _fixture_repo(repo)
    assert run_script("init", "--goal", "g", "--done-when", f"{PY} regen.py", "--lock", "fixture.txt",
                      cwd=repo).returncode == 0
    r = run_script("done", cwd=repo)
    assert r.returncode == 1, r.stdout
    assert "CHANGED: fixture.txt" in r.stdout
    assert "All checks pass" not in r.stdout


# ---------- 3. zero tests is never a pass ----------

@pytest.mark.parametrize("output,count", [
    ("Tests:       7 skipped, 7 total", 0),                               # jest, all skipped
    ("Tests:       0 total", 0),                                          # jest, none
    ("Tests:       1 failed, 2 skipped, 1 todo, 5 passed, 9 total", 6),   # jest, mixed
    (" Tests  3 skipped (3)", 0),                                         # vitest, all skipped
    (" Tests  1 failed | 3 passed | 2 skipped (6)", 4),                  # vitest, mixed
    ("?   \texample.com/c\t[no test files]", 0),                          # go, no test files
    ("ok  \texample.com/a\t0.01s [no tests to run]", 0),                  # go, filter matched none
    ("1 xpassed in 0.01s", 1),                                            # pytest: an xpassed test ran
    ("no tests ran in 0.01s", 0),                                         # pytest
    ("Ran 0 tests in 0.000s\n\nNO TESTS RAN", 0),                         # unittest 3.12+
    ("Ran 1 test in 0.000s\n\nOK (unexpected successes=1)", 1),           # unittest: it ran
    ("  0 passing (2ms)", 0),                                             # mocha
    ("  3 passing (12ms)\n  1 failing", 4),                               # mocha
    ("  2 passing (5ms)\n  3 pending", 2),                                # mocha
    ("test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured", 0),   # cargo
])
def test_count_tests_v041(output, count):
    assert sl.count_tests(output) == count


@pytest.fixture
def ready(repo):
    (repo / "LEDGER.md").write_text("# LEDGER\n\n## Goal\ng\n\n## Claims\ndate | claim | evidence | checked by | commit\n",
                                    encoding="utf-8")
    sl.init(repo, base=None)
    return repo


@pytest.mark.parametrize("printed", [
    "Tests:       7 skipped, 7 total",
    "?   \texample.com/c\t[no test files]",
    "  0 passing (2ms)",
])
def test_a_first_run_where_no_test_ran_fails(ready, printed):
    r = run_script("run", "--label", "u", "--", sys.executable, "-c", f"print({printed!r})", cwd=ready)
    assert r.returncode == 1, r.stdout
    assert "0 tests ran" in r.stdout


# ---------- 4. a failed `git status` is "could not check", not "no changes" ----------

def _break_index(repo):
    (repo / ".git" / "index").write_bytes(b"garbage")


def test_uncommitted_raises_when_git_status_fails(repo):
    _break_index(repo)
    with pytest.raises(sl.SetupError):
        sl._uncommitted(repo)


def test_git_check_is_could_not_check_when_git_status_fails(repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    _break_index(repo)
    r = run_script("git", "--no-fetch", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not check" in (r.stdout + r.stderr).lower()
    assert "No race found" not in r.stdout


def test_compare_is_could_not_check_when_git_status_fails(repo):
    _break_index(repo)
    r = run_script("compare", "--cmd", f"{PY} score.py", "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not check" in r.stderr.lower()


# ---------- 5. compare: every version failing is "could not compare" ----------

def test_compare_every_version_failing_the_same_way_is_could_not_compare(repo):
    cmd = f'{PY} -c "import no_such_module_xyz"'
    r = run_script("compare", "--cmd", cmd, "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not compare" in r.stderr
    assert "Same output" not in r.stdout


def test_compare_every_version_failing_differently_is_still_could_not_compare(repo):
    old = git(repo, "rev-parse", "HEAD")
    (repo / "score.py").write_text("import sys\nprint('broken two')\nsys.exit(1)\n")
    git(repo, "commit", "-qam", "new")
    git(repo, "checkout", "-q", old)
    (repo / "score.py").write_text("import sys\nprint('broken one')\nsys.exit(1)\n")
    git(repo, "commit", "-qam", "old broken")
    old = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", "main")
    r = run_script("compare", "--cmd", f"{PY} score.py", "--old", old, "--new", "HEAD", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not compare" in r.stderr
    assert "broken one" in r.stdout and "broken two" in r.stdout  # the difference is still shown


# ---------- 6. accept-base never hides that the branch is behind ----------

def test_accept_base_does_not_hide_an_unintegrated_upstream_change(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    second_session_push(tmp_path, origin, "unrelated.md", "theirs\n")
    assert run_script("git", cwd=repo).returncode == 1
    r = run_script("accept-base", cwd=repo)
    assert r.returncode == 0, r.stderr
    assert "not in this branch" in r.stdout, r.stdout
    r = run_script("git", cwd=repo)
    assert r.returncode == 1, r.stdout
    assert "BEHIND" in r.stdout
    assert "No race found" not in r.stdout
    git(repo, "merge", "-q", "origin/main")
    r = run_script("git", cwd=repo)
    assert r.returncode == 0, r.stdout
    assert "BEHIND" not in r.stdout
