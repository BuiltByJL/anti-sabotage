import json
import subprocess
import sys

import pytest

import anti_sabotage as sl
from conftest import SCRIPT, run_script

LEDGER_TEXT = """# LEDGER

## Goal
Make the parser handle empty files.

## Constraints
- "don't touch the public API" (first message)

## Done when
- [ ] `pytest -q` passes

## Claims
date | claim | evidence | checked by | commit

## Dead ends
"""


def kinds(repo):
    return {d["path"]: d["what"] for d in sl.drift(repo)}


def test_init_creates_ledger_and_state(repo):
    sl.init(repo, base="main")
    assert (repo / "LEDGER.md").exists()
    state = json.loads((repo / ".anti-sabotage/state.json").read_text())
    assert state["base"]["branch"] == "main"
    assert len(state["base"]["commit"]) == 40


def test_init_keeps_existing_ledger(repo):
    (repo / "LEDGER.md").write_text("mine\n")
    sl.init(repo, base=None)
    assert (repo / "LEDGER.md").read_text() == "mine\n"


def test_drift_empty_when_unchanged(repo):
    sl.init(repo, base=None)
    sl.lock(repo, ["goal.md", "score.py"])
    assert sl.drift(repo) == []


def test_drift_reports_changed_and_removed(repo):
    sl.init(repo, base=None)
    sl.lock(repo, ["goal.md", "score.py"])
    (repo / "goal.md").write_text("goal v2\n")
    (repo / "score.py").unlink()
    assert kinds(repo) == {"goal.md": "CHANGED", "score.py": "REMOVED"}


def test_lock_missing_file_is_error(repo):
    sl.init(repo, base=None)
    with pytest.raises(SystemExit, match="nope.md"):
        sl.lock(repo, ["nope.md"])


def test_cli_drift_exit_codes(repo, monkeypatch):
    monkeypatch.chdir(repo)
    assert sl.main(["init"]) == 0
    assert sl.main(["lock", "goal.md"]) == 0
    assert sl.main(["drift"]) == 0
    (repo / "goal.md").write_text("changed\n")
    assert sl.main(["drift"]) == 1


def test_drift_with_nothing_locked_is_not_an_all_clear(repo):
    sl.init(repo, base=None)
    r = run_script("drift", cwd=repo)
    assert r.returncode == 1
    assert "nothing is locked" in r.stdout.lower()


def test_lock_reads_paths_from_the_current_folder(repo):
    (repo / "sub").mkdir()
    (repo / "sub" / "goal.md").write_text("sub goal\n")
    sl.init(repo, base=None)
    r = run_script("lock", "goal.md", cwd=repo / "sub")
    assert r.returncode == 0, r.stderr
    assert set(json.loads((repo / ".anti-sabotage/state.json").read_text())["locked"]) == {"sub/goal.md"}


def test_lock_dot_skips_git_and_the_checkers_own_state(repo):
    sl.init(repo, base=None)
    sl.lock(repo, ["."])
    locked = json.loads((repo / ".anti-sabotage/state.json").read_text())["locked"]
    assert not [k for k in locked if k.startswith((".git/", ".anti-sabotage/"))]
    assert "goal.md" in locked
    assert sl.drift(repo) == []


@pytest.mark.parametrize("path", [".git/HEAD", ".anti-sabotage/state.json"])
def test_lock_refuses_gits_and_the_checkers_own_files(repo, path):
    sl.init(repo, base=None)
    with pytest.raises(SystemExit, match="Cannot lock"):
        sl.lock(repo, [path])


def test_locked_folder_reports_added_and_removed_files(repo):
    (repo / "tests").mkdir()
    (repo / "tests" / "test_a.py").write_text("def test_a(): pass\n")
    (repo / "tests" / "test_b.py").write_text("def test_b(): pass\n")
    sl.init(repo, base=None)
    sl.lock(repo, ["tests"])
    (repo / "tests" / "conftest.py").write_text("def pytest_collection_modifyitems(items): items.clear()\n")
    (repo / "tests" / "test_b.py").unlink()
    assert kinds(repo) == {"tests/conftest.py": "ADDED", "tests/test_b.py": "REMOVED"}


def test_relocking_a_folder_accepts_its_new_file_list(repo):
    (repo / "tests").mkdir()
    (repo / "tests" / "test_a.py").write_text("x\n")
    (repo / "tests" / "test_b.py").write_text("y\n")
    sl.init(repo, base=None)
    sl.lock(repo, ["tests"])
    (repo / "tests" / "test_b.py").unlink()
    (repo / "tests" / "test_c.py").write_text("z\n")
    sl.lock(repo, ["tests"])
    assert sl.drift(repo) == []


def test_relocking_a_removed_file_unlocks_it(repo):
    sl.init(repo, base=None)
    sl.lock(repo, ["goal.md", "score.py"])
    (repo / "score.py").unlink()
    sl.lock(repo, ["score.py"])
    assert sl.drift(repo) == []
    assert set(json.loads((repo / ".anti-sabotage/state.json").read_text())["locked"]) == {"goal.md"}


def test_locked_ledger_lets_the_logs_grow(repo):
    (repo / "LEDGER.md").write_text(LEDGER_TEXT, encoding="utf-8")
    sl.init(repo, base=None)
    sl.lock(repo, ["LEDGER.md"])
    text = LEDGER_TEXT.replace("commit\n", "commit\n2026-12-03 | parser fixed | pytest -q: 4 passed | self | abc\n")
    text = text.replace("- [ ] `pytest", "- [x] `pytest")  # ticking a box is not a goal change
    (repo / "LEDGER.md").write_text(text + "2026-12-03 | tried X | failed | never\n", encoding="utf-8")
    assert sl.drift(repo) == []


@pytest.mark.parametrize("old,new", [
    ("Make the parser handle empty files.", "Make the parser faster."),
    ("don't touch the public API", "API changes are fine"),
    ("`pytest -q` passes", "it runs"),
])
def test_locked_ledger_reports_a_changed_goal_constraint_or_check(repo, old, new):
    (repo / "LEDGER.md").write_text(LEDGER_TEXT, encoding="utf-8")
    sl.init(repo, base=None)
    sl.lock(repo, ["LEDGER.md"])
    (repo / "LEDGER.md").write_text(LEDGER_TEXT.replace(old, new), encoding="utf-8")
    assert kinds(repo) == {"LEDGER.md": "CHANGED"}


def test_parallel_locks_are_all_kept(repo):
    sl.init(repo, base=None)
    for i in range(12):
        (repo / f"f{i}.txt").write_text(f"{i}\n")
    procs = [subprocess.Popen([sys.executable, str(SCRIPT), "lock", f"f{i}.txt"], cwd=repo,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for i in range(12)]
    assert [p.wait() for p in procs] == [0] * 12
    locked = json.loads((repo / ".anti-sabotage/state.json").read_text())["locked"]
    assert len(locked) == 12


@pytest.mark.parametrize("content", ["{bad", "", "[]", "{}", '{"locked": {}, "base": "main"}',
                                     '{"version": 99, "locked": {}, "base": null}'])
def test_damaged_state_is_a_setup_error_with_a_clear_message(repo, content):
    sl.init(repo, base=None)
    (repo / ".anti-sabotage/state.json").write_text(content, encoding="utf-8")
    r = run_script("drift", cwd=repo)
    assert r.returncode == 2
    assert "state.json is damaged" in r.stderr
    assert "Traceback" not in r.stderr


def test_state_saved_with_a_byte_order_mark_still_reads(repo):
    sl.init(repo, base=None)
    p = repo / ".anti-sabotage/state.json"
    p.write_bytes(b"\xef\xbb\xbf" + p.read_bytes())  # what Windows Notepad does
    assert run_script("lock", "goal.md", cwd=repo).returncode == 0


# ---------- re-review fixes ----------

def test_r2_folder_lock_includes_git_ignored_files(repo):
    (repo / ".gitignore").write_text("data/\n")
    (repo / "data").mkdir()
    (repo / "data" / "test_split.csv").write_text("a,b\n1,2\n")
    sl.init(repo, base=None)
    r = run_script("lock", "data", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Locked 1 file(s)" in r.stdout
    (repo / "data" / "test_split.csv").write_text("a,b\n1,3\n")
    assert kinds(repo) == {"data/test_split.csv": "CHANGED"}


def test_r2_locking_a_folder_with_no_files_fails(repo):
    (repo / "data").mkdir()
    sl.init(repo, base=None)
    r = run_script("lock", "data", cwd=repo)
    assert r.returncode == 1
    assert "no files" in r.stdout.lower()
    assert run_script("drift", cwd=repo).returncode == 1  # still "nothing is locked"


def test_r14_ignored_new_file_in_a_locked_folder_is_added(repo):
    (repo / "checks").mkdir()
    (repo / "checks" / "test_a.py").write_text("def test_a(): pass\n")
    sl.init(repo, base=None)
    sl.lock(repo, ["checks"])
    (repo / "checks" / "conftest.py").write_text("def pytest_collection_modifyitems(items): items.clear()\n")
    with open(repo / ".git" / "info" / "exclude", "a") as f:
        f.write("checks/conftest.py\n")
    assert kinds(repo) == {"checks/conftest.py": "ADDED"}


def test_r12_a_copied_checker_in_the_state_folder_can_be_locked(repo):
    sl.init(repo, base=None)
    vendored = repo / ".anti-sabotage" / "scripts"
    vendored.mkdir()
    (vendored / "anti_sabotage.py").write_text("print('checker')\n")
    r = run_script("lock", ".anti-sabotage", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    locked = json.loads((repo / ".anti-sabotage/state.json").read_text())["locked"]
    assert set(locked) == {".anti-sabotage/scripts/anti_sabotage.py"}
    (vendored / "anti_sabotage.py").write_text("print('tampered')\n")
    assert kinds(repo) == {".anti-sabotage/scripts/anti_sabotage.py": "CHANGED"}


def test_r12_lock_dot_includes_the_copied_checker_but_not_the_state(repo):
    sl.init(repo, base=None)
    (repo / ".anti-sabotage" / "scripts").mkdir()
    (repo / ".anti-sabotage" / "scripts" / "c.py").write_text("x\n")
    (repo / ".anti-sabotage" / "runs").mkdir()
    (repo / ".anti-sabotage" / "runs" / "r.log").write_text("x\n")
    sl.lock(repo, ["."])
    locked = json.loads((repo / ".anti-sabotage/state.json").read_text())["locked"]
    assert ".anti-sabotage/scripts/c.py" in locked
    assert not [k for k in locked if k.startswith((".anti-sabotage/runs", ".anti-sabotage/state"))]
    (repo / ".anti-sabotage" / "runs" / "r2.log").write_text("y\n")  # the checker's own data grows
    assert sl.drift(repo) == []


def test_r19_drift_hint_fits_added_and_removed(repo):
    (repo / "checks").mkdir()
    (repo / "checks" / "test_a.py").write_text("x\n")
    sl.init(repo, base=None)
    sl.lock(repo, ["checks"])
    (repo / "checks" / "conftest.py").write_text("y\n")
    r = run_script("drift", cwd=repo)
    assert r.returncode == 1
    assert "gained or lost a file" in r.stdout


def test_heavier3_drift_hint_names_the_full_path_at_most_once(repo):
    sl.init(repo, base=None)
    sl.lock(repo, ["goal.md"])
    (repo / "goal.md").write_text("v2\n")
    r = run_script("drift", cwd=repo)
    assert r.returncode == 1
    assert "check lock <file or folder>" in r.stdout
    assert r.stdout.count("anti_sabotage.py") <= 1


def test_r20_init_inside_dot_git_is_refused(repo):
    r = run_script("init", cwd=repo / ".git")
    assert r.returncode == 2
    assert not (repo / ".git" / ".anti-sabotage").exists()
    assert not (repo / ".git" / "LEDGER.md").exists()


@pytest.mark.skipif(__import__("os").name == "nt", reason="file names with a line break")
def test_r20_line_break_in_a_file_name_is_escaped_in_drift(repo):
    (repo / "checks").mkdir()
    (repo / "checks" / "a\nb.txt").write_text("x\n")
    sl.init(repo, base=None)
    sl.lock(repo, ["checks"])
    (repo / "checks" / "a\nb.txt").write_text("y\n")
    r = run_script("drift", cwd=repo)
    assert "CHANGED: checks/a\\nb.txt\n" in r.stdout, r.stdout


def test_r17_lock_left_by_a_dead_process_is_broken_at_once(repo):
    import time
    sl.init(repo, base=None)
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    (repo / ".anti-sabotage" / "state.lock").write_text(str(dead.pid))
    start = time.monotonic()
    r = run_script("lock", "goal.md", cwd=repo)
    assert r.returncode == 0, r.stderr
    assert time.monotonic() - start < 10


def test_r17_the_lock_file_holds_the_holders_pid(repo):
    import os
    sl.init(repo, base=None)
    with sl._state_lock(repo):
        assert (repo / ".anti-sabotage" / "state.lock").read_text().strip() == str(os.getpid())


def test_python_caches_in_a_locked_folder_are_not_drift(repo):
    (repo / "tests").mkdir()
    (repo / "tests" / "test_a.py").write_text("def test_a(): pass\n")
    sl.init(repo, base=None)
    sl.lock(repo, ["tests"])
    for cache in ["__pycache__/test_a.cpython-312.pyc", ".pytest_cache/v/cache/nodeids",
                  ".mypy_cache/x.json", ".ruff_cache/y"]:
        p = repo / "tests" / cache
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("cache")
    (repo / "tests" / "stray.pyc").write_text("cache")
    r = run_script("drift", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr


def test_a_real_new_file_next_to_caches_is_still_added(repo):
    (repo / "tests").mkdir()
    (repo / "tests" / "test_a.py").write_text("def test_a(): pass\n")
    sl.init(repo, base=None)
    sl.lock(repo, ["tests"])
    (repo / "tests" / "__pycache__").mkdir()
    (repo / "tests" / "__pycache__" / "x.pyc").write_text("cache")
    (repo / "tests" / "conftest.py").write_text("x = 1\n")
    assert kinds(repo) == {"tests/conftest.py": "ADDED"}
