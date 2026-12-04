import os
import signal
import subprocess
import sys
import time

import pytest

import anti_sabotage as sl
from conftest import SCRIPT, git, run_script

PY = f'"{sys.executable}"'
posix_only = pytest.mark.skipif(os.name == "nt", reason="process groups and signals are POSIX")


def test_compare_shows_each_version(repo):
    old = git(repo, "rev-parse", "HEAD")
    (repo / "score.py").write_text("print('score 0.95')\n")
    git(repo, "commit", "-qam", "new score")
    res = sl.compare(repo, f"{PY} score.py", [("old", old), ("new", "HEAD")])
    assert [r["name"] for r in res] == ["old", "new"]
    assert "0.80" in res[0]["output"] and "0.95" in res[1]["output"]
    assert all(r["exit"] == 0 for r in res)


def test_compare_cleans_up_worktrees(repo):
    sl.compare(repo, f"{PY} score.py", [("old", "HEAD"), ("new", "HEAD")])
    listing = git(repo, "worktree", "list")
    assert len(listing.splitlines()) == 1


def test_cli_refuses_dirty_tree_and_names_the_files(repo):
    (repo / "score.py").write_text("print('uncommitted')\n")
    r = run_script("compare", "--cmd", f"{PY} score.py", "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 2
    assert "score.py" in r.stderr


def test_cli_exit_1_when_outputs_differ(repo, monkeypatch):
    old = git(repo, "rev-parse", "HEAD")
    (repo / "score.py").write_text("print('score 0.95')\n")
    git(repo, "commit", "-qam", "new")
    monkeypatch.chdir(repo)
    assert sl.main(["compare", "--cmd", f"{PY} score.py", "--old", old, "--new", "HEAD"]) == 1


def test_worktree_path_in_the_output_is_not_a_difference(repo):
    cmd = f'{PY} -c "import os; print(os.getcwd())"'
    r = run_script("compare", "--cmd", cmd, "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 0, r.stdout


def test_test_timings_are_not_a_difference(repo):
    cmd = f'{PY} -c "import random; print(f\'3 passed in {{random.random():.3f}}s\')"'
    r = run_script("compare", "--cmd", cmd, "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 0, r.stdout


def test_command_gets_no_input_from_the_checker(repo):
    cmd = f'{PY} -c "import sys; print(repr(sys.stdin.read()))"'
    r = run_script("compare", "--cmd", cmd, "--old", "HEAD", "--new", "HEAD", cwd=repo,
                   input="typed once\n")
    assert r.returncode == 0, r.stdout
    assert "typed once" not in r.stdout


def test_timeout_is_could_not_compare(repo):
    cmd = f'{PY} -c "import time; time.sleep(30)"'
    r = run_script("compare", "--cmd", cmd, "--old", "HEAD", "--new", "HEAD", "--timeout", "1", cwd=repo)
    assert r.returncode == 2
    assert "could not compare" in r.stdout + r.stderr
    assert "Same output" not in r.stdout


@pytest.mark.parametrize("cmd", ["no-such-command-xyz --version", "exit 127"])
def test_command_not_found_is_could_not_compare(repo, cmd):
    r = run_script("compare", "--cmd", cmd, "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 2
    assert "could not compare" in r.stdout + r.stderr


@posix_only
def test_timeout_kills_the_commands_children(repo, tmp_path):
    marker = tmp_path / "child-still-alive"
    cmd = f'(sleep 2; touch "{marker}") & sleep 30'
    sl.compare(repo, cmd, [("old", "HEAD"), ("new", "HEAD")], timeout=1)
    time.sleep(3)
    assert not marker.exists()


def test_compare_leaves_other_worktree_records_alone(repo, tmp_path):
    ext = tmp_path / "ext"
    git(repo, "worktree", "add", "-q", "--detach", str(ext), "HEAD")
    ext.rename(tmp_path / "ext-unplugged")  # e.g. a copy on a drive that is not attached
    sl.compare(repo, "echo hi", [("old", "HEAD"), ("new", "HEAD")])
    (tmp_path / "ext-unplugged").rename(ext)
    git(ext, "status")  # raises if compare pruned its record


@posix_only
def test_sigterm_cleans_up_the_worktrees(repo, tmp_path):
    # Round 5: wait for a readiness signal (the command has started in its worktree), not for the worktree to
    # be listed: `git worktree list` can fail while `git worktree add` is still writing the record.
    started = tmp_path / "started"
    command = f"{PY} -c \"import time; open(r'{started}', 'w').close(); time.sleep(30)\""
    p = subprocess.Popen([sys.executable, str(SCRIPT), "compare", "--cmd", command, "--old", "HEAD",
                          "--new", "HEAD"], cwd=repo, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + 10
    while not started.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert started.exists(), "compare never started the command"
    p.send_signal(signal.SIGTERM)
    p.wait(timeout=10)
    assert len(git(repo, "worktree", "list").splitlines()) == 1


@posix_only
def test_sigterm_during_worktree_add_leaves_no_worktree_behind(repo, tmp_path):
    """Round 5: the flaky SIGTERM test above. `git worktree add` writes the worktree's record before it
    returns; a SIGTERM in that window used to leave the record behind (compare had not noted the worktree
    yet), and `git worktree list` showed it as prunable. A slow `git worktree add` makes the window wide."""
    import shutil
    real = shutil.which("git")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    added = tmp_path / "added"
    wrapper = bindir / "git"
    wrapper.write_text(f'#!/bin/sh\nif [ "$1" != worktree ] || [ "$2" != add ]; then exec "{real}" "$@"; fi\n'
                       f'"{real}" "$@"; code=$?\ntouch "{added}"\nsleep 5\nexit $code\n')
    wrapper.chmod(0o755)
    env = {**os.environ, "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"}
    p = subprocess.Popen([sys.executable, str(SCRIPT), "compare", "--cmd", "sleep 30", "--old", "HEAD",
                          "--new", "HEAD"], cwd=repo, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + 10
    while not added.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert added.exists()
    p.send_signal(signal.SIGTERM)  # git worktree add has written the record but has not returned
    p.wait(timeout=15)
    assert len(git(repo, "worktree", "list").splitlines()) == 1, git(repo, "worktree", "list")


def test_only_an_exit_code_difference_is_named(repo):
    old = git(repo, "rev-parse", "HEAD")
    (repo / "score.py").write_text("import sys\nprint('score 0.80')\nsys.exit(3)\n")
    git(repo, "commit", "-qam", "exit 3")
    r = run_script("compare", "--cmd", f"{PY} score.py", "--old", old, "--new", "HEAD", cwd=repo)
    assert r.returncode == 1
    assert "EXIT CODE: old 0, new 3" in r.stdout


def test_bad_ref_is_found_before_anything_runs(repo, tmp_path):
    marker = tmp_path / "ran"
    cmd = f'{PY} -c "open(r\'{marker}\', \'w\')"'
    r = run_script("compare", "--cmd", cmd, "--old", "HEAD", "--new", "nosuch", cwd=repo)
    assert r.returncode == 2
    assert "nosuch" in r.stderr
    assert not marker.exists()


# ---------- re-review fixes ----------

def _two_versions(repo, name, old_text, new_text):
    (repo / name).write_text(old_text)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "old")
    old = git(repo, "rev-parse", "HEAD")
    (repo / name).write_text(new_text)
    git(repo, "commit", "-qam", "new")
    return old


@pytest.mark.parametrize("old_out,new_out", [
    ("bench done in 0.05s", "bench done in 48.20s"),
    ("p95 latency (12ms)", "p95 latency (950ms)"),
    ("retry in 5s", "retry in 300s"),
])
def test_r1_timing_outside_a_runner_summary_is_a_difference(repo, old_out, new_out):
    old = _two_versions(repo, "b.py", f"print({old_out!r})\n", f"print({new_out!r})\n")
    r = run_script("compare", "--cmd", f"{PY} b.py", "--old", old, "--new", "HEAD", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "Outputs differ" in r.stdout


@pytest.mark.parametrize("template", [
    "===== 3 passed, 1 skipped in {t}s =====",
    "Ran 3 tests in {t}s",
    "Time:        {t} s",
    "ok  \texample.com/a\t{t}s",
])
def test_r1_runner_summary_timings_are_not_a_difference(repo, template):
    code = f"import random; t = f'{{random.random():.3f}}'; print({template!r}.format(t=t))"
    (repo / "t.py").write_text(code + "\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "t")
    r = run_script("compare", "--cmd", f"{PY} t.py", "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr


def test_r5_hang_in_new_only_is_a_difference_not_a_setup_error(repo):
    old = _two_versions(repo, "prog.py", "print('ok')\n", "import time\ntime.sleep(30)\n")
    r = run_script("compare", "--cmd", f"{PY} prog.py", "--old", old, "--new", "HEAD", "--timeout", "2",
                   cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "TIMED OUT: new" in r.stdout
    assert "could not compare" not in r.stderr


@posix_only
def test_r5_script_missing_in_old_only_is_a_difference(repo):
    old = git(repo, "rev-parse", "HEAD")
    (repo / "run_tests.sh").write_text("#!/bin/sh\necho ok\n")
    (repo / "run_tests.sh").chmod(0o755)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "add script")
    r = run_script("compare", "--cmd", "./run_tests.sh", "--old", old, "--new", "HEAD", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "NOT FOUND: old" in r.stdout


def test_r8_uncommitted_ledger_does_not_block_compare(repo):
    (repo / "LEDGER.md").write_text("# LEDGER\n\n## Claims\nnew line\n")
    r = run_script("compare", "--cmd", f"{PY} score.py", "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr


def test_r12_dirty_check_sees_a_changed_copy_in_the_state_folder(repo):
    sl.init(repo, base=None)
    (repo / ".anti-sabotage" / "scripts").mkdir()
    (repo / ".anti-sabotage" / "scripts" / "x.py").write_text("v1\n")
    git(repo, "add", ".anti-sabotage/scripts/x.py")
    git(repo, "commit", "-qm", "vendor")
    (repo / ".anti-sabotage" / "scripts" / "x.py").write_text("v2\n")
    r = run_script("compare", "--cmd", f"{PY} score.py", "--old", "HEAD", "--new", "HEAD", cwd=repo)
    assert r.returncode == 2
    assert ".anti-sabotage/scripts/x.py" in r.stderr


def test_r21_version_lines_come_before_the_error(repo):
    cmd = f'{PY} -c "import time; time.sleep(30)"'
    r = subprocess.run([sys.executable, str(SCRIPT), "compare", "--cmd", cmd, "--old", "HEAD", "--new", "HEAD",
                        "--timeout", "1"], cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding="utf-8")
    assert r.returncode == 2
    assert r.stdout.index("exit=") < r.stdout.index("could not compare"), r.stdout
