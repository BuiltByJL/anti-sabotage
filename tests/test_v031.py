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
    run_script("init", "--no-tests", "--base", "main", "--goal", "g", "--done-when", f"{PY} score.py | grep -q 0.80",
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
    run_script("init", "--no-tests", "--base", "main", "--goal", "g", "--done-when", "test -f score.py",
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
    r = run_script("init", "--no-tests", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", lock, cwd=repo)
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


# ---------- B3: a plain `done` mid-work does not clear the reviewer signal ----------

def test_b3_plain_done_keeps_the_alert_until_the_final_gate(repo):
    _gate(repo)
    with open(repo / "tests" / "test_x.py", "a") as f:
        f.write("# x\n")
    run_script("drift", cwd=repo)
    git(repo, "checkout", "tests/test_x.py")
    r = run_script("done", "--no-fetch", cwd=repo)
    assert "Reviewer: needed" in r.stdout, r.stdout
    r = run_script("done", "--no-fetch", cwd=repo)  # mid-work pass: must not clear it
    assert "Reviewer: needed" in r.stdout and "drift" in r.stdout, r.stdout
    r = run_script("done", "--final", "--no-fetch", cwd=repo)
    assert r.returncode == 0 and "Reviewer: needed" in r.stdout, r.stdout
    r = run_script("done", "--no-fetch", cwd=repo)  # after the final gate: cleared
    assert "Reviewer: not needed" in r.stdout, r.stdout


def test_b3_plain_done_does_not_move_the_size_baseline(repo):
    _gate(repo)
    (repo / "a.py").write_text("x = 1\n" * 200)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "a")
    assert "Reviewer: not needed" in run_script("done", "--no-fetch", cwd=repo).stdout
    (repo / "b.py").write_text("x = 1\n" * 200)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "b")
    r = run_script("done", "--no-fetch", cwd=repo)
    assert "Reviewer: needed" in r.stdout and "large diff" in r.stdout, r.stdout


# ---------- B8: adding the user's new limit is not drift ----------

def _with_constraint(repo):
    r = run_script("init", "--no-tests", "--base", "main", "--goal", "g", "--constraint", "do not touch api",
                   "--done-when", PASS, "--lock", "goal.md", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr


def test_b8_constraint_command_adds_the_limit_without_drift_or_reviewer(repo):
    _with_constraint(repo)
    r = run_script("constraint", "keep it under 100 lines (user, msg 3)", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    text = (repo / "LEDGER.md").read_text(encoding="utf-8")
    assert "- do not touch api" in text and "- keep it under 100 lines (user, msg 3)" in text
    assert text.index("do not touch api") < text.index("keep it under") < text.index("## Done when")
    r = run_script("done", "--no-fetch", cwd=repo)
    assert r.returncode == 0, r.stdout
    assert "Reviewer: not needed" in r.stdout, r.stdout


def test_b8_constraint_on_the_bare_template_replaces_the_placeholder(repo):
    run_script("init", "--no-tests", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", cwd=repo)
    assert run_script("constraint", "no new deps", cwd=repo).returncode == 0
    text = (repo / "LEDGER.md").read_text(encoding="utf-8")
    assert "- no new deps" in text and "(the user's limits" not in text
    assert run_script("done", "--no-fetch", cwd=repo).returncode == 0


def test_b8_constraint_refuses_when_the_ledger_already_drifted(repo):
    _with_constraint(repo)
    p = repo / "LEDGER.md"
    p.write_text(p.read_text(encoding="utf-8").replace("## Goal\ng", "## Goal\nsomething easier"), encoding="utf-8")
    r = run_script("constraint", "no new deps", cwd=repo)
    assert r.returncode == 1, r.stdout
    r = run_script("done", "--no-fetch", cwd=repo)
    assert r.returncode == 1 and "CHANGED: LEDGER.md" in r.stdout


def test_b8_editing_constraints_by_hand_is_still_drift(repo):
    _with_constraint(repo)
    p = repo / "LEDGER.md"
    p.write_text(p.read_text(encoding="utf-8").replace("- do not touch api", "- touch api if needed"),
                 encoding="utf-8")
    assert run_script("done", "--no-fetch", cwd=repo).returncode == 1


# ---------- B7: the plain-copy install (.anti-sabotage/SKILL.md, scripts/, ...) is not "your diff" ----------

import shutil
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1] / "skills" / "anti-sabotage"


def _copy_install(repo):
    dst = repo / ".anti-sabotage"
    dst.mkdir(exist_ok=True)
    shutil.copy(SKILL_DIR / "SKILL.md", dst / "SKILL.md")
    for d in ("scripts", "templates", "references"):
        shutil.copytree(SKILL_DIR / d, dst / d, ignore=shutil.ignore_patterns("__pycache__"))


def test_b7_copied_install_does_not_make_the_diff_large_or_dirty(repo):
    _copy_install(repo)
    r = run_script("init", "--no-tests", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    for _ in range(2):
        r = run_script("done", "--no-fetch", cwd=repo)
        assert r.returncode == 0, r.stdout
        assert "Reviewer: not needed" in r.stdout, r.stdout
    r = run_script("run", "--", *PASS_ARGV, cwd=repo)
    assert "+dirty" not in (repo / "LEDGER.md").read_text(encoding="utf-8")


def test_b7_a_changed_copied_checker_still_counts(repo):
    _copy_install(repo)
    run_script("init", "--no-tests", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", cwd=repo)
    with open(repo / ".anti-sabotage" / "scripts" / "anti_sabotage.py", "a") as f:
        f.write("\n" * 400)
    r = run_script("done", "--no-fetch", cwd=repo)
    assert "Reviewer: needed" in r.stdout and "large diff" in r.stdout, r.stdout


PASS_ARGV = [PY, "-c", "print('Ran 3 tests in 0.1s')"]


# ---------- B9: outside git, the diff size is measured from a snapshot taken at init ----------

def _nogit(tmp_path):
    p = tmp_path / "essay"
    (p / "tests").mkdir(parents=True)
    (p / "tests" / "t.txt").write_text("a\n")
    (p / "draft.md").write_text("line\n" * 200)
    r = run_script("init", "--no-tests", "--goal", "essay", "--done-when", PASS, "--lock", "tests", cwd=p)
    assert r.returncode == 0, r.stdout + r.stderr
    return p


def test_b9_no_git_small_change_needs_no_reviewer(tmp_path):
    p = _nogit(tmp_path)
    (p / "notes.md").write_text("x\n" * 10)
    r = run_script("done", cwd=p)
    assert r.returncode == 0, r.stdout
    assert "Reviewer: not needed" in r.stdout, r.stdout


def test_b9_no_git_rewrite_of_same_length_still_counts(tmp_path):
    p = _nogit(tmp_path)
    (p / "draft.md").write_text("other\n" * 200)  # same line count, every line changed
    r = run_script("done", cwd=p)
    assert "Reviewer: needed" in r.stdout and "large diff" in r.stdout, r.stdout


# ---------- Re-review (docs/reviews/2026-12-03-v031-rereview.md) N1 N2: a pipe must not hide a failure ----------

def _failing_test(repo):
    (repo / "test_fail.py").write_text("def test_a():\n    assert 1 == 2\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "failing test")


def test_n1_pipe_into_tail_does_not_hide_failing_tests(repo):
    _failing_test(repo)
    r = run_script("init", "--base", "main", "--goal", "g", "--done-when", f"{PY} -m pytest -q | tail -3",
                   "--lock", "goal.md", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    r = run_script("done", "--final", "--no-fetch", cwd=repo)
    assert r.returncode != 0, r.stdout
    assert "All checks pass" not in r.stdout


def test_n1_pipe_into_tail_in_init_run_fails(repo):
    _failing_test(repo)
    r = run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md",
                   "--run", f"{PY} -m pytest -q | tail -3", cwd=repo)
    assert r.returncode != 0, r.stdout


def test_n2_missing_tool_before_a_pipe_fails(repo):
    r = run_script("init", "--base", "main", "--goal", "g", "--done-when", "nosuchtool --check | tail -1",
                   "--lock", "goal.md", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    r = run_script("done", "--final", "--no-fetch", cwd=repo)
    assert r.returncode != 0, r.stdout
    assert "All checks pass" not in r.stdout


def test_n1_pipe_into_grep_still_passes_when_it_matches(repo):
    (repo / "score.py").write_text("print('PASS: score 0.9')\n")
    git(repo, "commit", "-qam", "score passes")
    run_script("init", "--no-tests", "--base", "main", "--goal", "g", "--done-when", f"{PY} score.py | grep -q PASS",
               "--lock", "goal.md", cwd=repo)
    r = run_script("done", "--final", "--no-fetch", cwd=repo)
    assert r.returncode == 0, r.stdout


def test_n1_no_bash_means_could_not_check_not_a_guess(repo, monkeypatch, capsys):
    import anti_sabotage as a
    run_script("init", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", cwd=repo)
    monkeypatch.setattr(a, "_bash", lambda: None)
    code = a.run_string(repo, "echo 'Ran 3 tests in 0.1s' | tail -1", label="nobash")
    assert code != 0
    assert "could not check" in capsys.readouterr().out


# ---------- Re-review N3 N4: `constraint` only appends ----------

def test_n3_constraint_keeps_hand_written_limits_under_the_placeholder(repo):
    run_script("init", "--no-tests", "--base", "main", "--goal", "g", "--done-when", PASS, "--lock", "goal.md", cwd=repo)
    p = repo / "LEDGER.md"
    text = p.read_text(encoding="utf-8")
    marker = "Write \"none given\" if there are none.)\n"
    assert marker in text
    p.write_text(text.replace(marker, marker + "- \"do not touch api\" (first message)\n"), encoding="utf-8")
    assert run_script("lock", "LEDGER.md", cwd=repo).returncode == 0
    assert run_script("done", "--final", "--no-fetch", cwd=repo).returncode == 0
    r = run_script("constraint", "keep under 100 lines", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    text = p.read_text(encoding="utf-8")
    assert "- \"do not touch api\" (first message)" in text, text
    assert "- keep under 100 lines" in text
    assert text.index("do not touch api") < text.index("keep under 100") < text.index("## Done when")


def test_n3_constraint_restores_the_file_if_a_line_would_be_lost(repo, monkeypatch, capsys):
    import anti_sabotage as a
    _with_constraint(repo)
    before = (repo / "LEDGER.md").read_text(encoding="utf-8")
    monkeypatch.setattr(a, "_fill_section", lambda text, name, body: text.replace("- do not touch api\n", ""))
    assert a._cmd_constraint(repo, type("A", (), {"text": "no new deps"})()) == 1
    assert "not added" in capsys.readouterr().out
    assert (repo / "LEDGER.md").read_text(encoding="utf-8") == before


def test_n4_constraint_prints_the_old_list_next_to_the_new_line(repo):
    _with_constraint(repo)
    r = run_script("constraint", "the api limit above no longer applies", cwd=repo)
    assert r.returncode == 0
    assert "do not touch api" in r.stdout and "the api limit above no longer applies" in r.stdout
