"""v0.4.1 round 3: hook fixes from the independent skeptics.

1. When the git exclusion cannot be confirmed but a .git folder or file is there, nothing is written (warned).
2. Session start says when its input could not be read, and which folder's rules it shows instead.
3. A missing or unreadable core.md is said in one line; the rules are still printed.
4. {check} in core.md becomes the exact command that runs this plugin's checker.
5. The rule picker catches direct standing rules without always/never/must, and skips reports, complaints,
   reassurance and speculation.
6. The picker is English only; `rules add` keeps a rule in any language.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import anti_sabotage_hook as H
from conftest import git, run_script

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "anti-sabotage" / "scripts"
REAL_HOOK = SCRIPTS / "anti_sabotage_hook.py"
REAL_CHECKER = SCRIPTS / "anti_sabotage.py"


def _skill_copy(base: Path, core=None, checker=True) -> Path:
    (base / "scripts").mkdir(parents=True)
    shutil.copy(REAL_HOOK, base / "scripts" / REAL_HOOK.name)
    if checker:
        shutil.copy(REAL_CHECKER, base / "scripts" / REAL_CHECKER.name)
    if core is not None:
        (base / "core.md").write_text(core, encoding="utf-8")
    return base / "scripts" / REAL_HOOK.name


def run(script, mode, project, data, env_extra=None, project_env=True, cwd=None):
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    if project_env:
        env["CLAUDE_PROJECT_DIR"] = str(project)
    env.update(env_extra or {})
    raw = data if isinstance(data, bytes) else data.encode("utf-8")
    r = subprocess.run([sys.executable, str(script), mode], input=raw, capture_output=True, env=env,
                       cwd=cwd or project, timeout=60)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def say(script, project, text, **kw):
    return run(script, "capture", project, json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": text}), **kw)


def start(script, project, data=None, **kw):
    return run(script, "session-start", project, data if data is not None else json.dumps({"source": "startup"}),
               **kw)


@pytest.fixture
def hook_no_core(tmp_path_factory):
    return _skill_copy(tmp_path_factory.mktemp("skill_nocore"))


# ---------- 1. a .git is there but git cannot confirm the exclusion: do not write ----------

def _assert_not_saved(code, out, err, project):
    assert code == 0
    assert json.loads(out) == {"systemMessage": err.strip()}, (out, err)  # shown to the user
    assert "not saved" in err
    assert not (project / ".anti-sabotage" / "requests.md").exists()


def test_bad_git_dir_in_the_environment_is_ignored(repo, hook_no_core):
    # Round 4: the hook removes GIT_DIR and the other git variables; the project's own .git decides.
    code, out, err = say(hook_no_core, repo, "Never push to main.", env_extra={"GIT_DIR": "/nonexistent/.git"})
    assert (code, out, err) == (0, "", "")
    assert (repo / ".anti-sabotage" / "requests.md").is_file()
    assert git(repo, "status", "--porcelain", "-uall") == ""


def test_a_git_file_that_points_nowhere_is_not_written(tmp_path, hook_no_core):
    project = tmp_path / "broken"
    project.mkdir()
    (project / ".git").write_text("gitdir: /nonexistent/.git\n", encoding="utf-8")
    code, out, err = say(hook_no_core, project, "Never push to main.")
    _assert_not_saved(code, out, err, project)


def test_worktree_with_a_moved_admin_folder_is_not_written(repo, hook_no_core, tmp_path):
    wt = tmp_path / "wt"
    git(repo, "worktree", "add", "-q", str(wt))
    admin = repo / ".git" / "worktrees" / "wt"
    admin.rename(admin.with_name("wt-moved"))  # the worktree's .git file now points nowhere
    code, out, err = say(hook_no_core, wt, "Never push to main.")
    _assert_not_saved(code, out, err, wt)


def test_checker_exclude_update_refuses_a_git_folder_git_cannot_read(tmp_path):
    project = tmp_path / "broken"
    project.mkdir()
    (project / ".git").write_text("gitdir: /nonexistent/.git\n", encoding="utf-8")  # a .git git cannot read
    with pytest.raises(H.Unsafe):
        H.add_to_git_exclude(project, ["/x"], "# test")


def test_a_folder_with_no_git_anywhere_is_still_written(tmp_path, hook_no_core):
    if any((p / ".git").exists() for p in tmp_path.parents):
        pytest.skip("the temp folder is inside a git checkout")
    code, out, err = say(hook_no_core, tmp_path, "Never push to main.")
    assert (code, out, err) == (0, "", "")
    assert "Never push to main." in (tmp_path / ".anti-sabotage" / "requests.md").read_text(encoding="utf-8")


# ---------- 2. malformed session-start input is said, with the folder used ----------

@pytest.mark.parametrize("data", ["{not json", "[1,2]", b"\xff\xfe\x00raw bytes\x81"])
def test_session_start_says_when_its_input_could_not_be_read(tmp_path, hook_no_core, data):
    project = tmp_path / "proj"
    project.mkdir()
    say(hook_no_core, project, "Never push to main.")
    code, out, err = start(hook_no_core, project, data, project_env=False)
    assert code == 0
    lines = [ln for ln in out.splitlines() if ln.startswith("anti-sabotage: hook input could not be read (")]
    assert len(lines) == 1, out
    assert lines[0].endswith(f"rules shown for {project.resolve()}") or \
        lines[0].endswith(f"rules shown for {project}"), lines[0]
    assert "Never push to main." in out


def test_good_session_start_input_adds_no_input_line(tmp_path, hook_no_core):
    say(hook_no_core, tmp_path, "Never push to main.")
    code, out, err = start(hook_no_core, tmp_path)
    assert code == 0 and "could not be read" not in out and "Never push to main." in out


# ---------- 3. a missing or unreadable core is said in one line ----------

def test_missing_core_is_said_and_rules_still_print(tmp_path, hook_no_core):
    say(hook_no_core, tmp_path, "Never push to main.")
    code, out, err = start(hook_no_core, tmp_path)
    core = hook_no_core.resolve().parents[1] / "core.md"
    assert code == 0
    assert out.splitlines()[0] == f"anti-sabotage: core text missing ({core})", out
    assert "Never push to main." in out


def test_unreadable_core_is_said_and_rules_still_print(tmp_path_factory, tmp_path):
    skill = tmp_path_factory.mktemp("skill_dircore")
    script = _skill_copy(skill)
    (skill / "core.md").mkdir()  # a folder where the file should be: reading it fails on every system
    say(script, tmp_path, "Never push to main.")
    code, out, err = start(script, tmp_path)
    assert code == 0
    assert [ln for ln in out.splitlines() if ln.startswith("anti-sabotage: core text missing (")], out
    assert "Never push to main." in out


# ---------- 4. {check} becomes the command that runs this plugin's checker ----------

def test_check_placeholder_is_replaced_with_the_checker_command(tmp_path_factory, tmp_path):
    skill = tmp_path_factory.mktemp("skill_check")
    script = _skill_copy(skill, "Core. Run `{check} run -- pytest`, then `{check} done`.\n")
    code, out, err = start(script, tmp_path)
    assert code == 0 and "{check}" not in out
    checker = (skill / "scripts" / "anti_sabotage.py").resolve()
    want = f'"{sys.executable}" "{checker}"' if os.name == "nt" else f'python3 "{checker}"'
    assert out.count(want) == 2, out
    assert f"`{want} run -- pytest`" in out


@pytest.mark.parametrize("windows", [False, True])
def test_checker_command_quotes_the_path(windows):
    cmd = H.checker_command(windows=windows)
    path = str(Path(H.__file__).resolve().parent / "anti_sabotage.py")
    if windows:
        assert cmd == f'"{sys.executable}" "{path}"'
    else:
        assert cmd == f'python3 "{path}"'


def test_check_placeholder_core_still_fits_the_token_cap(tmp_path_factory, tmp_path):
    skill = tmp_path_factory.mktemp("skill_check_cap")
    core = ("anti-sabotage (tiny core):\n1. Re-read the rules below before any step that cannot be undone.\n"
            "2. Run `{check} run -- <tests>` before saying done; exit 2 means could not check.\n"
            "3. Stop when answered; `{check} done` is the gate.\n")
    script = _skill_copy(skill, core)
    for i in range(40):
        say(script, tmp_path, f"Never touch file_{i:02d}.py, it is generated and owned by team {i}.")
    code, out, err = start(script, tmp_path)
    assert H.est_tokens(out) <= H.MAX_TOKENS, H.est_tokens(out)
    assert "file_39.py" in out and "{check}" not in out


def test_missing_checker_is_said(tmp_path_factory, tmp_path):
    skill = tmp_path_factory.mktemp("skill_nochecker")
    script = _skill_copy(skill, "Run `{check} done`.\n", checker=False)
    code, out, err = start(script, tmp_path)
    assert code == 0 and "{check}" not in out
    assert "anti-sabotage: checker missing (" in out, out


# ---------- 5. rule picker: direct standing rules, and the non-rules that look like them ----------

RULES = [
    # the skeptics' examples
    "Please keep answers short.",
    "Please use British spelling in all docs.",
    "Dates should be ISO 8601.",
    "No emojis in the UI copy.",
    "Ask me before deleting anything.",
    "Tabs, not spaces.",
    "I want every function to have a docstring.",
    "Prices are always shown in USD with two decimals.",
    # more phrasings of the same kinds
    "Use pnpm, not npm.",
    "Indent with two spaces.",
    "Sort imports alphabetically.",
    "No force pushes to main.",
    "Logs need to go to stderr.",
    "I need all output in JSON.",
    "Could you use metric units in all reports?",
    "Let's use snake_case for file names.",
    "Talk to me before changing the schema.",
    "Headings should be sentence case.",
    "Be brief.",
    "Reply in French.",
    "Capitalize all headings.",
    "We follow PEP 8.",
    "Name test files after the module they test.",
    "Main is always protected.",
    "Only British spelling.",
    "I'd rather you used plain words.",
]

NOT_RULES = [
    # the skeptics' examples
    "I never said that.",
    "We always get this error after upgrading.",
    "You never finish the task.",
    "It must have been the cache.",
    "Don't worry about it, it is fine.",
    # more of the same kinds: reports, complaints, reassurance, speculation, one-off requests
    "It must be the network.",
    "You should have told me earlier.",
    "That should work now.",
    "No problem.",
    "No, the other file.",
    "We always hit this bug on Windows.",
    "I never touched that file.",
    "You always forget the edge cases.",
    "Please fix the typo in line 3.",
    "Can you add a test for the parser?",
    "I want to see the diff.",
    "Use of global state caused this.",
    "Any idea why?",
    "All good.",
    "Everything must have broken at once.",
    "The build is always broken.",
    "Don't panic, it is only a warning.",
    "I never said you should do that.",
]


@pytest.mark.parametrize("text", RULES)
def test_direct_standing_rules_are_shown(text):
    assert H.rule_sentences("Ok. " + text) == [text]


@pytest.mark.parametrize("text", NOT_RULES)
def test_reports_complaints_reassurance_and_speculation_are_not_shown(text):
    assert H.rule_sentences(text) == []


def test_a_sentence_with_a_rule_and_a_report_is_shown():
    # Lean to show: the report part does not hide the rule part.
    s = "We got burned last time, so always run the tests first."
    assert H.rule_sentences(s) == [s]


def test_rules_and_non_rules_together_in_one_message():
    msg = "I never said that. Tabs, not spaces. It must have been the cache. Dates should be ISO 8601."
    assert H.rule_sentences(msg) == ["Tabs, not spaces.", "Dates should be ISO 8601."]


def test_session_start_block_with_many_new_style_rules_stays_in_the_cap(tmp_path_factory, tmp_path):
    skill = tmp_path_factory.mktemp("skill_cap5")
    script = _skill_copy(skill, "Core text. Run `{check} done`.\n")
    for i, r in enumerate(RULES * 3):
        say(script, tmp_path, f"{r} (note {i})")
    code, out, err = start(script, tmp_path)
    assert H.est_tokens(out) <= H.MAX_TOKENS, H.est_tokens(out)


# ---------- 6. the picker is English only; `rules add` works in any language ----------

@pytest.mark.parametrize("rule", ["永远不要直接推送到 main 分支。", "Siempre usa pnpm, nunca npm.",
                                  "Никогда не удаляй папку data."])
def test_rules_add_keeps_a_rule_in_any_language(tmp_path, rule):
    r = run_script("rules", "add", rule, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    r = run_script("rules", cwd=tmp_path)
    assert r.returncode == 0 and f"1. [" in r.stdout and rule in r.stdout, r.stdout
    out = H.session_text(tmp_path)
    assert rule in out


def test_picker_docstring_says_it_reads_english_only():
    assert "English" in (H.rule_sentences.__doc__ or "")
