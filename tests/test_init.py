"""0.3.0: one-call setup, local ledger."""
import json
import sys

import anti_sabotage as sl
from conftest import git, run_script

PASS = f"{sys.executable} -c \"print('Ran 3 tests in 0.1s')\""
ZERO = f"{sys.executable} -c \"print('Ran 0 tests in 0.1s')\""


def setup(repo, *extra, run=PASS):
    args = ["init", "--base", "main", "--goal", "Parser handles empty files.",
            "--constraint", '"don\'t touch the public API" (first message)',
            "--done-when", PASS, "--lock", "score.py", "--mode", "sprint"]
    if run:
        args += ["--run", run]
    return run_script(*args, *extra, cwd=repo)


def test_one_call_setup_fills_the_ledger_locks_and_runs(repo):
    r = setup(repo)
    assert r.returncode == 0, r.stdout + r.stderr
    text = (repo / "LEDGER.md").read_text(encoding="utf-8")
    assert "Parser handles empty files." in text
    assert "don't touch the public API" in text
    assert f"- [ ] `{PASS}`" in text
    mode = text.split("## Mode", 1)[1].split("##", 1)[0]
    assert "sprint" in mode
    state = json.loads((repo / ".anti-sabotage/state.json").read_text())
    assert set(state["locked"]) == {"LEDGER.md", "score.py"}
    assert state["test_cmd"] == PASS
    assert state["runs"]["tests"]["tests"] == 3
    assert state["base"]["branch"] == "main"


def test_setup_prints_a_short_cheat_sheet(repo):
    r = setup(repo)
    lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    assert len(lines) <= 10, r.stdout
    out = r.stdout
    assert "check run" in out and "check done" in out and "fetch" in out
    assert "Ran 3 tests" not in out  # the test output itself is not echoed on success


def test_setup_with_a_broken_test_command_is_exit_1_but_set_up(repo):
    r = setup(repo, run=ZERO)
    assert r.returncode == 1
    assert "0 tests ran" in r.stdout
    assert (repo / ".anti-sabotage/state.json").exists()


def test_setup_refuses_a_missing_lock_path_before_writing(repo):
    r = run_script("init", "--goal", "g", "--lock", "nope.py", cwd=repo)
    assert r.returncode == 2
    assert "nope.py" in r.stderr
    assert not (repo / "LEDGER.md").exists()
    assert not (repo / ".anti-sabotage").exists()


def test_ledger_and_state_are_local_by_default(repo):
    setup(repo)
    status = git(repo, "status", "--porcelain", "-uall")
    assert "LEDGER.md" not in status and ".anti-sabotage" not in status, status


def test_shared_keeps_the_ledger_visible_to_git(repo):
    setup(repo, "--shared")
    status = git(repo, "status", "--porcelain", "-uall")
    assert "LEDGER.md" in status


def test_copied_scripts_in_the_state_folder_are_not_hidden(repo):
    setup(repo)
    (repo / ".anti-sabotage" / "scripts").mkdir()
    (repo / ".anti-sabotage" / "scripts" / "x.py").write_text("x\n")
    assert ".anti-sabotage/scripts/x.py" in git(repo, "status", "--porcelain", "-uall")


def test_sweep_include_ledger_still_finds_a_local_ledger(repo):
    setup(repo)
    r = run_script("sweep", "empty files", "--include-ledger", cwd=repo)
    assert "LEDGER.md" in r.stdout


def test_plain_init_still_copies_the_template(repo):
    r = run_script("init", cwd=repo)
    assert r.returncode == 0
    assert (repo / "LEDGER.md").read_bytes() == (sl.LEDGER_TEMPLATE).read_bytes()
