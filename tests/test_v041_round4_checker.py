"""v0.4.1 round 4: findings from independent skeptics on the checker (git, run, done, compare).

1. BEHIND is one rule everywhere: after the fetch, a base with commits not in HEAD is BEHIND (exit 1).
2. With no setup and no --base, `git` also checks the remote's default branch.
3. `git fetch --prune`; a deleted upstream and a folder outside git are "could not check" (exit 2).
4. count_tests reads go and TAP lines only in their exact formats; skipped tests never count as run.
5. done never passes on tests it did not check: none recorded is UNVERIFIED (exit 2) unless init --no-tests.
6. A worktree or test folder that cannot be read is "could not check" (exit 2), never skipped or a traceback.
7. compare reads the runners' summaries the way run does.
8. done names git's own error when git fails while sizing the diff.
"""
import json
import os
import shutil
import stat
import sys

import pytest

import anti_sabotage as sl
from conftest import git, run_script, second_session_push

PY = f'"{sys.executable}"'
PASS = f"{sys.executable} -c \"print('Ran 3 tests in 0.1s')\""
posix_perms = pytest.mark.skipif(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                                 reason="chmod 000 does not block access on Windows or for root")


def _feature(repo, name="feat"):
    git(repo, "checkout", "-q", "-b", name)


# ---------- 1. BEHIND, whatever was recorded or accepted ----------

def test_git_no_setup_with_base_main_reports_behind(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    _feature(repo)
    second_session_push(tmp_path, origin, "unrelated.md", "theirs\n")
    r = run_script("git", "--base", "main", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout and "1 commit" in r.stdout, r.stdout
    assert "No race found" not in r.stdout


def test_git_set_up_with_no_base_recorded_and_base_main_reports_behind(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base=None)
    _feature(repo)
    second_session_push(tmp_path, origin, "unrelated.md", "theirs\n")
    r = run_script("git", "--base", "main", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout
    assert "No race found" not in r.stdout


def test_git_base_origin_main_reports_behind(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    _feature(repo)
    second_session_push(tmp_path, origin, "unrelated.md", "theirs\n")
    r = run_script("git", "--base", "origin/main", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout and "No race found" not in r.stdout


def test_git_base_origin_main_after_accept_base_reports_behind(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    _feature(repo)
    second_session_push(tmp_path, origin, "unrelated.md", "theirs\n")
    git(repo, "fetch", "-q", "origin")
    assert run_script("accept-base", cwd=repo).returncode == 0
    r = run_script("git", "--base", "origin/main", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout and "No race found" not in r.stdout


def test_init_on_a_branch_already_behind_reports_behind_in_git_and_done(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    second_session_push(tmp_path, origin, "unrelated.md", "theirs\n")
    git(repo, "fetch", "-q", "origin")  # origin/main is ahead of HEAD before setup
    assert run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md",
                      "--run", PASS, cwd=repo).returncode == 0
    r = run_script("git", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout and "No race found" not in r.stdout
    r = run_script("done", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "All checks pass" not in r.stdout and "BEHIND" in r.stdout


def test_status_reports_behind(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    second_session_push(tmp_path, origin, "unrelated.md", "theirs\n")
    git(repo, "fetch", "-q", "origin")
    sl.init(repo, base="main")
    r = run_script("status", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout


def test_git_up_to_date_is_still_no_race(repo_with_origin):
    repo, origin = repo_with_origin
    _feature(repo)
    r = run_script("git", "--base", "main", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "No race found" in r.stdout


# ---------- 2. no setup, no --base: also the remote's default branch ----------

def _push_feature(repo):
    _feature(repo)
    (repo / "mine.md").write_text("mine\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "mine")
    git(repo, "push", "-q", "-u", "origin", "feat")


def test_git_no_setup_on_a_feature_branch_checks_the_default_branch(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    _push_feature(repo)
    second_session_push(tmp_path, origin, "unrelated.md", "theirs\n")
    r = run_script("git", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout and "origin/main" in r.stdout, r.stdout
    assert "No race found" not in r.stdout


def test_git_no_setup_uses_origin_head_when_set(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(origin), str(clone))  # a clone sets origin/HEAD
    git(clone, "config", "user.email", "c@example.com")
    git(clone, "config", "user.name", "c")
    _push_feature(clone)
    second_session_push(tmp_path, origin, "unrelated.md", "theirs\n")
    r = run_script("git", cwd=clone)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout and "origin/main" in r.stdout


def test_git_no_setup_with_no_default_branch_says_so(tmp_path, repo):
    origin = tmp_path / "solo.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "trunk", str(origin))
    git(repo, "remote", "add", "origin", str(origin))
    git(repo, "checkout", "-q", "-b", "feat")
    git(repo, "push", "-q", "-u", "origin", "feat")  # the remote has no main, master or HEAD
    r = run_script("git", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not check the default branch" in r.stdout, r.stdout
    assert "No race found" not in r.stdout


def test_git_no_setup_on_main_is_still_no_race(repo_with_origin):
    repo, origin = repo_with_origin
    r = run_script("git", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "No race found" in r.stdout


# ---------- 3. prune; gone upstream; not a git repository ----------

def test_git_with_a_deleted_upstream_is_could_not_check(repo_with_origin):
    repo, origin = repo_with_origin
    _push_feature(repo)
    git(origin, "branch", "-D", "feat")  # deleted on the remote; the local origin/feat is stale
    r = run_script("git", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not check: upstream branch origin/feat no longer exists" in r.stdout + r.stderr
    assert "No race found" not in r.stdout


def test_git_outside_a_git_repository_says_so(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    r = run_script("git", cwd=plain)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "not a git repository" in r.stdout + r.stderr
    assert "no upstream branch" not in r.stdout + r.stderr


# ---------- 4. count_tests: exact go and TAP formats ----------

NODE_SKIPPED = ("TAP version 13\n# Subtest: a\nok 1 - a # SKIP\n# Subtest: b\nok 2 - b # TODO\n1..2\n"
                "# tests 2\n# suites 0\n# pass 0\n# fail 0\n# cancelled 0\n# skipped 1\n# todo 1\n")
NODE_MIXED = ("TAP version 13\nok 1 - a\nok 2 - b # SKIP\nnot ok 3 - c\n1..3\n# tests 3\n# pass 1\n"
              "# fail 1\n# skipped 1\n# todo 0\n")


@pytest.mark.parametrize("output,count", [
    ("ok build-finished", None),                                        # not a go package line
    ("ok 3 files formatted", None),
    ("ok 1 - x # SKIP\nok 2 - y # SKIP", None),                         # TAP lines with no plan
    (NODE_SKIPPED, 0),                                                  # node --test, all skipped/todo
    (NODE_MIXED, 2),
    ("1..3\nok 1 - a\nok 2 - b # skip not here\nnot ok 3 - c", 2),      # TAP, no summary
    ("1..2\nok 1 - a # TODO later\nok 2 - b # SKIP", 0),
    ("TAP version 13\nok 1 - a\nok 2 - b # SKIP\n1..2\n# tests 2\n# pass 2\n# skip 1", 1),  # tape-like
    ("=== RUN   TestA\n--- SKIP: TestA (0.00s)\nPASS\nok  \texample.com/a\t0.01s", 0),  # go -v, all skipped
    ("=== RUN   TestA\n--- PASS: TestA (0.00s)\n=== RUN   TestB\n--- SKIP: TestB (0.00s)\nPASS\n"
     "ok  \texample.com/a\t0.01s", 1),
    ("ok  \texample.com/a\t0.01s\tcoverage: 50.0% of statements", 1),
    ("ok  \texample.com/a\t(cached)", 1),
    ("ok  \tcommand-line-arguments\t0.002s", 1),
    ("ok  \texample.com/a\t0.01s\nFAIL\texample.com/b\t0.02s\n?   \texample.com/c\t[no test files]", 2),
    ("ok  \texample.com/a\t0.01s [no tests to run]", 0),
])
def test_count_tests_round4(output, count):
    assert sl.count_tests(output) == count


@pytest.fixture
def ready(repo):
    sl.init(repo, base=None)
    return repo


@pytest.mark.parametrize("printed", ["ok build-finished", "ok 3 files formatted"])
def test_run_does_not_read_ok_word_as_a_go_package(ready, printed):
    r = run_script("run", "--", sys.executable, "-c", f"print({printed!r})", cwd=ready)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "Run OK" not in r.stdout


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_run_on_real_node_tap_with_only_skipped_and_todo_is_not_ok(ready):
    (ready / "s.test.js").write_text("const t = require('node:test');\nt.test('a', {skip: true}, () => {});\n"
                                     "t.test('b', {todo: true}, () => {});\n")
    r = run_script("run", "--", "node", "--test", "--test-reporter=tap", "s.test.js", cwd=ready)
    assert r.returncode != 0, r.stdout + r.stderr
    assert "Run OK" not in r.stdout


# ---------- 5. done never passes on tests it did not check ----------

def _skipped_pytest(repo):
    (repo / "test_skip.py").write_text("import pytest\n\n@pytest.mark.skip\ndef test_a():\n    pass\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "skipped test")


def test_done_with_no_test_command_and_a_skipping_pytest_done_when_does_not_pass(repo):
    _skipped_pytest(repo)
    done_when = f"{PY} -m pytest -qq -p no:cacheprovider test_skip.py"
    assert run_script("init", "--goal", "g", "--done-when", done_when, "--lock", "goal.md",
                      cwd=repo).returncode == 0
    r = run_script("done", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "All checks pass" not in r.stdout
    assert "Tests: none recorded: UNVERIFIED" in r.stdout, r.stdout


def test_done_with_no_tests_declared_passes_with_unverified_last_line(repo):
    assert run_script("init", "--base", "main", "--no-tests", "--goal", "g", "--done-when", "git --version",
                      "--lock", "goal.md", cwd=repo).returncode == 0
    r = run_script("done", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip().splitlines()[-1] == "UNVERIFIED: this project declares no tests"
    r = run_script("done", "--final", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip().splitlines()[-1] == "UNVERIFIED: this project declares no tests"


def test_init_refuses_no_tests_with_run(repo):
    r = run_script("init", "--no-tests", "--run", PASS, cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert not (repo / ".anti-sabotage").exists()


@pytest.mark.parametrize("printed", ["=== 2 skipped in 0.10s ===", "=== 1 failed, 2 passed in 0.10s ==="])
def test_done_when_command_with_a_runner_summary_follows_the_count_rules(repo, printed):
    (repo / "dw.py").write_text(f"print({printed!r})\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "dw")
    run_script("init", "--goal", "g", "--done-when", f"{PY} dw.py", "--lock", "goal.md", "--run", PASS,
               cwd=repo)
    r = run_script("done", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "NOT TICKED" in r.stdout and "All checks pass" not in r.stdout


# ---------- 6. unreadable worktrees and test folders ----------

@posix_perms
def test_git_with_a_worktree_in_an_unreadable_folder_is_could_not_check(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    locked = tmp_path / "locked"
    locked.mkdir()
    wt = locked / "wt"
    git(repo, "worktree", "add", "-q", "-b", "side", str(wt))
    (wt / "goal.md").write_text("unsaved\n")
    locked.chmod(0)
    try:
        r = run_script("git", cwd=repo)
    finally:
        locked.chmod(stat.S_IRWXU)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "permission denied" in r.stdout, r.stdout
    assert "No race found" not in r.stdout and "Traceback" not in r.stderr


@posix_perms
def test_git_with_a_worktree_that_cannot_be_entered_is_could_not_check(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    wt = tmp_path / "wt3"
    git(repo, "worktree", "add", "-q", "-b", "side", str(wt))
    wt.chmod(0)
    try:
        r = run_script("git", cwd=repo)
    finally:
        wt.chmod(stat.S_IRWXU)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "Traceback" not in r.stderr
    assert f"could not check: {wt.resolve()}: permission denied" in r.stdout, r.stdout


def test_git_skips_a_worktree_whose_folder_was_deleted(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    wt = tmp_path / "gone"
    git(repo, "worktree", "add", "-q", "-b", "side", str(wt))
    shutil.rmtree(wt)
    r = run_script("git", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "No race found" in r.stdout


@posix_perms
def test_done_with_a_test_folder_that_cannot_be_entered_is_could_not_check(repo):
    pkg = repo / "pkg"
    pkg.mkdir()
    (pkg / "t.py").write_text("print('Ran 3 tests in 0.1s')\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "pkg")
    assert run_script("init", "--goal", "g", "--done-when", PASS, "--lock", "../goal.md",
                      "--run", f"{PY} t.py", cwd=pkg).returncode == 0
    pkg.chmod(0)
    try:
        r = run_script("done", cwd=repo)
    finally:
        pkg.chmod(stat.S_IRWXU)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "Traceback" not in r.stderr
    assert "could not check: " in r.stdout and "permission denied" in r.stdout, r.stdout
    assert "All checks pass" not in r.stdout


# ---------- 7. compare reads runner summaries ----------

def _commit_app(repo, text):
    (repo / "app.py").write_text(text)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "app")


def test_compare_with_hidden_exit_codes_and_the_same_failure_is_could_not_compare(repo):
    _commit_app(repo, "import sys\nprint('=== 1 failed, 2 passed in 0.1s ===')\nsys.exit(1)\n")
    r = run_script("compare", "--cmd", f"{PY} app.py || true", "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "Same output on every version" not in r.stdout
    assert "could not compare: every version failed" in r.stderr


def test_compare_where_every_version_ran_no_tests_is_could_not_compare(repo):
    _commit_app(repo, "print('=== 2 skipped in 0.1s ===')\n")
    r = run_script("compare", "--cmd", f"{PY} app.py", "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not compare: every version failed" in r.stderr


def test_compare_where_only_one_version_reports_failures_differs(repo):
    _commit_app(repo, "print('=== 3 passed in 0.1s ===')\n")
    old = git(repo, "rev-parse", "HEAD")
    _commit_app(repo, "print('=== 1 failed, 2 passed in 0.1s ===')\n")
    r = run_script("compare", "--cmd", f"{PY} app.py", "--old", old, "--new", "HEAD", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "REPORTS FAILURES: new" in r.stdout, r.stdout


# ---------- 8. done names git's error when sizing the diff ----------

def test_done_with_a_broken_git_index_names_gits_error(repo):
    (repo / "t.py").write_text("print('Ran 3 tests in 0.1s')\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "t")
    assert run_script("init", "--base", "main", "--goal", "g", "--done-when", "git --version", "--lock", "goal.md",
                      "--run", f"{PY} t.py", cwd=repo).returncode == 0
    (repo / ".git" / "index").write_bytes(b"garbage")
    r = run_script("done", cwd=repo)
    assert "no git commit to measure from" not in r.stdout, r.stdout
    # round 5: the base check (always run now) meets the broken index first and names git's error there
    assert r.returncode == 2, r.stdout
    assert "git status failed (fatal:" in r.stdout, r.stdout
