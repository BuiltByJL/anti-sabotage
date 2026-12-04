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
    # R3: skipped, xfailed and deselected tests did not run. v0.4.1: an xpassed test (unittest: an
    # unexpected success) did run, so it counts; it used to count as not run.
    ("2 skipped in 0.00s", 0),
    ("2 xfailed in 0.02s", 0),
    ("1 passed, 1 xpassed, 3 deselected in 0.10s", 2),
    ("== 4 deselected in 0.01s ==", 0),
    ("Ran 2 tests in 0.000s\n\nOK (skipped=2)", 0),
    ("Ran 4 tests in 0.001s\n\nFAILED (failures=1, skipped=1, expected failures=1)", 2),
    ("Ran 3 tests in 0.001s\n\nOK (unexpected successes=1)", 3),
])
def test_count_tests(output, count):
    assert sl.count_tests(output) == count


def py(code):
    return [sys.executable, "-c", code]


def claims(repo):
    text = (repo / "LEDGER.md").read_text(encoding="utf-8")
    section = text.split("## Claims", 1)[1].split("\n## ", 1)[0]
    return [ln for ln in section.splitlines() if "| .anti-sabotage/runs/" in ln]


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
    log = line.split(" | ")[2]
    assert (ready / log).is_file()  # R7: the evidence is the run's log
    assert line.endswith(f"| unit exit=0 tests=3 | {log} | self (not independent) | {short}")
    assert line[:4].isdigit() and line[4] == "-"
    state = json.loads((ready / ".anti-sabotage/state.json").read_text())
    assert state["runs"]["unit"]["tests"] == 3


def test_claim_goes_under_claims_not_at_the_end(ready):
    run_script("run", "--", *py("print('Ran 3 tests')"), cwd=ready)
    text = (ready / "LEDGER.md").read_text(encoding="utf-8")
    assert text.index(".anti-sabotage/runs/") < text.index("## Dead ends")


def test_label_defaults_to_the_command(ready):
    run_script("run", "--", *py("print('Ran 3 tests')"), cwd=ready)
    [line] = claims(ready)
    assert "-c" in line and "exit=0 tests=3" in line


def test_dropped_count_fails(ready):
    assert run_script("run", "--label", "u", "--", *py("print('Ran 5 tests')"), cwd=ready).returncode == 0
    r = run_script("run", "--label", "u", "--", *py("print('Ran 4 tests')"), cwd=ready)
    assert r.returncode == 1
    assert "5" in r.stdout and "4" in r.stdout
    assert len(claims(ready)) == 1  # one line per label, updated in place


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
    # v0.4.1 round 3: this used to pass (exit 0) with no count read, a false all-clear.
    # Now it is "could not check" (exit 2) unless the user says it is not a test command.
    r = run_script("run", "--label", "build", "--", *py("print('built')"), cwd=ready)
    assert r.returncode == 2
    assert "tests=?" in claims(ready)[0]
    r = run_script("run", "--no-count", "--label", "build", "--", *py("print('built')"), cwd=ready)
    assert r.returncode == 0
    assert "UNVERIFIED" in r.stdout
    assert "tests=?" in claims(ready)[0]


def test_run_gives_the_command_no_input(ready):
    r = run_script("run", "--", *py("import sys; print(repr(sys.stdin.read())); print('Ran 1 test')"),
                   cwd=ready, input="typed\n")
    assert "typed" not in r.stdout


def test_run_needs_a_command(ready):
    assert run_script("run", cwd=ready).returncode == 2


# ---------- re-review fixes ----------

def run_u(repo, code, *extra):
    return run_script("run", "--label", "u", *extra, "--", *py(code), cwd=repo)


@pytest.mark.parametrize("code", [
    "print('2 skipped in 0.00s')",
    "print('3 xfailed in 0.02s')",
    "print('Ran 2 tests in 0.000s'); print(); print('OK (skipped=2)')",
])
def test_r3_a_suite_where_nothing_ran_fails(ready, code):
    r = run_u(ready, code)
    assert r.returncode == 1, r.stdout
    assert "0 tests ran" in r.stdout


def test_r3_unknown_count_after_a_known_count_fails(ready):
    assert run_u(ready, "print('Ran 3 tests')").returncode == 0
    r = run_u(ready, "print('built')")
    assert r.returncode == 1
    assert "could not count tests; was 3" in r.stdout


def test_r6_a_drop_keeps_failing_until_accepted(ready):
    assert run_u(ready, "print('Ran 5 tests')").returncode == 0
    assert run_u(ready, "print('Ran 4 tests')").returncode == 1
    assert run_u(ready, "print('Ran 4 tests')").returncode == 1  # running again does not clear it
    r = run_u(ready, "print('Ran 4 tests')", "--accept-count", "4")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "from 5 to 4" in (ready / "LEDGER.md").read_text(encoding="utf-8")
    assert run_u(ready, "print('Ran 4 tests')").returncode == 0
    assert run_u(ready, "print('Ran 3 tests')").returncode == 1


def test_r6_accept_count_must_match_the_count(ready):
    assert run_u(ready, "print('Ran 5 tests')").returncode == 0
    assert run_u(ready, "print('Ran 3 tests')", "--accept-count", "4").returncode == 1


def test_r6_the_highest_count_is_kept(ready):
    assert run_u(ready, "print('Ran 3 tests')").returncode == 0
    assert run_u(ready, "print('Ran 5 tests')").returncode == 0
    assert run_u(ready, "print('Ran 4 tests')").returncode == 1


def test_r6_new_label_with_fewer_tests_than_a_similar_command_warns(ready):
    assert run_script("run", "--", *py("print('Ran 5 tests')"), cwd=ready).returncode == 0
    r = run_script("run", "--", *py("print('Ran 1 test')"), cwd=ready)
    assert r.returncode == 0
    assert "WARNING" in r.stdout and "5" in r.stdout


def test_r6_new_label_with_a_different_command_does_not_warn(ready):
    assert run_script("run", "--", *py("print('Ran 5 tests')"), cwd=ready).returncode == 0
    r = run_script("run", "--label", "other", "--", sys.executable, "-I", "-c", "print('Ran 1 test')", cwd=ready)
    assert r.returncode == 0
    assert "WARNING" not in r.stdout


def test_r7_claim_marks_uncommitted_changes(ready):
    (ready / "goal.md").write_text("edited, not committed\n")
    assert run_u(ready, "print('Ran 3 tests')").returncode == 0
    short = git(ready, "rev-parse", "--short", "HEAD")
    [line] = claims(ready)
    assert line.endswith(f"| {short}+dirty")


def test_heavier2_one_claim_line_per_label_and_full_history_in_runs(ready):
    assert run_u(ready, "print('Ran 3 tests')").returncode == 0
    assert run_u(ready, "print('Ran 4 tests')").returncode == 0
    assert run_script("run", "--label", "v", "--", *py("print('Ran 1 test')"), cwd=ready).returncode == 0
    lines = claims(ready)
    assert len(lines) == 2
    assert "u exit=0 tests=4" in lines[0] and "v exit=0 tests=1" in lines[1]
    assert len(list((ready / ".anti-sabotage" / "runs").glob("*.log"))) == 3


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX modes and symlinks")
def test_r16_rewrite_keeps_the_mode_and_a_symlink(ready):
    real = ready / "notes"
    real.mkdir()
    (ready / "LEDGER.md").rename(real / "LEDGER.md")
    (real / "LEDGER.md").chmod(0o644)
    (ready / "LEDGER.md").symlink_to(real / "LEDGER.md")
    assert run_u(ready, "print('Ran 3 tests')").returncode == 0
    assert (ready / "LEDGER.md").is_symlink()
    assert "u exit=0 tests=3" in (real / "LEDGER.md").read_text(encoding="utf-8")
    assert (real / "LEDGER.md").stat().st_mode & 0o777 == 0o644


def test_r18_one_quoted_string_is_refused_with_a_hint(ready):
    r = run_script("run", "--", "python3 -m pytest -q", cwd=ready)
    assert r.returncode == 2
    assert "quotes" in r.stderr
    assert claims(ready) == []


def test_r6_a_count_stored_by_the_older_format_is_still_the_one_to_beat(ready):
    p = ready / ".anti-sabotage" / "state.json"
    state = json.loads(p.read_text())
    state["runs"] = {"u": 5}  # 0.1.0 stored the bare number
    p.write_text(json.dumps(state))
    assert run_u(ready, "print('Ran 4 tests')").returncode == 1
    assert run_u(ready, "print('Ran 5 tests')").returncode == 0
