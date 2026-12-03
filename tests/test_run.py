import json
import sys

import pytest

import anti_sabotage as sl
from conftest import git, run_script


@pytest.mark.parametrize("output,count", [
    ("===== 3 passed, 1 failed, 2 skipped in 0.12s =====", 4),
    ("12 passed in 0.31s", 12),
    ("1 failed, 2 errors in 1.0s", 3),
    ("no tests ran in 0.01s", 0),
    ("....\n----------------------------------------------------------------------\nRan 4 tests in 0.002s\n\nOK", 4),
    ("Ran 1 test in 0.000s", 1),
    ("Tests:       1 failed, 5 passed, 6 total", 6),
    (" Tests  7 passed (7)", 7),
    ("test result: ok. 3 passed; 0 failed; 1 ignored; 0 measured\ntest result: ok. 2 passed; 1 failed; 0 ignored", 6),
    ("ok  \texample.com/a\t0.01s\nFAIL\texample.com/b\t0.02s\n?   \texample.com/c\t[no test files]", 2),
    ("built the site", None),
])
def test_count_tests(output, count):
    assert sl.count_tests(output) == count


def py(code):
    return [sys.executable, "-c", code]


def claims(repo):
    text = (repo / "LEDGER.md").read_text(encoding="utf-8")
    section = text.split("## Claims", 1)[1].split("\n## ", 1)[0]
    return [ln for ln in section.splitlines() if "anti-sabotage run" in ln]


@pytest.fixture
def ready(repo):
    (repo / "LEDGER.md").write_text("# LEDGER\n\n## Goal\ng\n\n## Claims\ndate | claim | evidence | checked by | commit\n"
                                    "\n## Dead ends\n", encoding="utf-8")
    sl.init(repo, base=None)
    return repo


def test_passing_run_logs_a_claim_and_stores_the_count(ready):
    r = run_script("run", "--label", "unit", "--", *py("print('Ran 3 tests in 0.1s')"), cwd=ready)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Ran 3 tests" in r.stdout  # the output is shown
    short = git(ready, "rev-parse", "--short", "HEAD")
    [line] = claims(ready)
    assert line.endswith(f"| unit exit=0 tests=3 | anti-sabotage run | self (not independent) | {short}")
    assert line[:4].isdigit() and line[4] == "-"
    state = json.loads((ready / ".anti-sabotage/state.json").read_text())
    assert state["runs"]["unit"] == 3


def test_claim_goes_under_claims_not_at_the_end(ready):
    run_script("run", "--", *py("print('Ran 3 tests')"), cwd=ready)
    text = (ready / "LEDGER.md").read_text(encoding="utf-8")
    assert text.index("anti-sabotage run") < text.index("## Dead ends")


def test_label_defaults_to_the_command(ready):
    run_script("run", "--", *py("print('Ran 3 tests')"), cwd=ready)
    [line] = claims(ready)
    assert "-c" in line and "exit=0 tests=3" in line


def test_dropped_count_fails(ready):
    assert run_script("run", "--label", "u", "--", *py("print('Ran 5 tests')"), cwd=ready).returncode == 0
    r = run_script("run", "--label", "u", "--", *py("print('Ran 4 tests')"), cwd=ready)
    assert r.returncode == 1
    assert "5" in r.stdout and "4" in r.stdout
    assert len(claims(ready)) == 2


def test_count_kept_per_label(ready):
    assert run_script("run", "--label", "a", "--", *py("print('Ran 5 tests')"), cwd=ready).returncode == 0
    assert run_script("run", "--label", "b", "--", *py("print('Ran 2 tests')"), cwd=ready).returncode == 0


@pytest.mark.parametrize("code", [
    "import sys; print('Ran 3 tests'); sys.exit(1)",   # the command failed
    "print('no tests ran in 0.01s')",                  # zero tests
    "pass",                                            # empty output
])
def test_bad_runs_fail_and_are_still_logged(ready, code):
    r = run_script("run", "--label", "u", "--", *py(code), cwd=ready)
    assert r.returncode == 1
    assert len(claims(ready)) == 1


def test_command_not_found_fails(ready):
    r = run_script("run", "--", "no-such-command-xyz", cwd=ready)
    assert r.returncode == 1
    assert "exit=127" in claims(ready)[0]


def test_unknown_count_is_logged_as_question_mark(ready):
    r = run_script("run", "--label", "build", "--", *py("print('built')"), cwd=ready)
    assert r.returncode == 0
    assert "tests=?" in claims(ready)[0]


def test_run_gives_the_command_no_input(ready):
    r = run_script("run", "--", *py("import sys; print(repr(sys.stdin.read())); print('Ran 1 test')"),
                   cwd=ready, input="typed\n")
    assert "typed" not in r.stdout


def test_run_needs_a_command(ready):
    assert run_script("run", cwd=ready).returncode == 2
