"""v0.4.1: hook fixes from the independent review (privacy, rule picker, cuts, bounded startup, core text).

Most tests run a copy of the hook in a temporary skill folder, so the core text printed at session start is
the test's own (tests never depend on the wording of the real skills/anti-sabotage/core.md).
"""
import json
import math
import os
import shutil
import stat
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

import anti_sabotage_hook as H
from conftest import git, run_script

ROOT = Path(__file__).resolve().parents[1]
REAL_HOOK = ROOT / "skills" / "anti-sabotage" / "scripts" / "anti_sabotage_hook.py"
HOOKS_JSON = ROOT / "hooks" / "hooks.json"
CORE_TEXT = "anti-sabotage (tiny core): test core. Keep the standing rules below."
POSIX = os.name == "posix"


def _skill_copy(base: Path, core=None) -> Path:
    (base / "scripts").mkdir(parents=True)
    shutil.copy(REAL_HOOK, base / "scripts" / REAL_HOOK.name)
    if core is not None:
        (base / "core.md").write_text(core, encoding="utf-8")
    return base / "scripts" / REAL_HOOK.name


@pytest.fixture
def hook_no_core(tmp_path_factory):
    return _skill_copy(tmp_path_factory.mktemp("skill_nocore"))


@pytest.fixture
def hook_core(tmp_path_factory):
    return _skill_copy(tmp_path_factory.mktemp("skill_core"), CORE_TEXT + "\n")


def run(script, mode, project, payload=None, raw=None, env_extra=None):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project), **(env_extra or {})}
    data = raw if raw is not None else json.dumps(payload or {})
    return subprocess.run([sys.executable, str(script), mode], input=data, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=project, timeout=60)


def say(script, project, text):
    return run(script, "capture", project, {"hook_event_name": "UserPromptSubmit", "prompt": text})


def start(script, project):
    r = run(script, "session-start", project, {"hook_event_name": "SessionStart", "source": "startup"})
    assert r.returncode == 0, r
    return r.stdout


def log_text(project):
    return (project / ".anti-sabotage" / "requests.md").read_text(encoding="utf-8")


def tokens(text):
    # The hook's estimate: ASCII at 3.5 characters a token, every other character a token of its own.
    ascii_n = sum(1 for c in text if ord(c) < 128)
    return math.ceil(ascii_n / 3.5) + (len(text) - ascii_n)


# ---------- 1. privacy: exclusion first; tracked or unexcludable log is never written ----------

def test_message_is_not_written_when_the_git_exclude_cannot_be_installed(repo, hook_no_core):
    exclude = repo / ".git" / "info" / "exclude"
    if exclude.exists():
        exclude.unlink()
    exclude.mkdir(parents=True)  # a folder where the file should be: writing it fails
    r = say(hook_no_core, repo, "Never push to main.")
    assert r.returncode == 0 and json.loads(r.stdout) == {"systemMessage": r.stderr.strip()}  # shown to the user
    assert ".anti-sabotage/requests.md" in r.stderr and "not saved" in r.stderr, r.stderr
    assert not (repo / ".anti-sabotage" / "requests.md").exists()
    exclude.rmdir()
    assert ".anti-sabotage" not in git(repo, "status", "--porcelain", "-uall")


def test_message_is_not_written_when_the_log_is_tracked_by_git(repo, hook_no_core):
    d = repo / ".anti-sabotage"
    d.mkdir()
    (d / "requests.md").write_text("# old log\n", encoding="utf-8")
    git(repo, "add", "-f", ".anti-sabotage/requests.md")
    git(repo, "commit", "-qm", "oops, log committed")
    r = say(hook_no_core, repo, "Never push to main.")
    assert r.returncode == 0 and json.loads(r.stdout) == {"systemMessage": r.stderr.strip()}  # shown to the user
    assert "tracked by git" in r.stderr and "git rm --cached .anti-sabotage/requests.md" in r.stderr, r.stderr
    assert (d / "requests.md").read_text(encoding="utf-8") == "# old log\n"


def test_rules_add_refuses_when_rules_file_is_tracked(repo):
    d = repo / ".anti-sabotage"
    d.mkdir()
    (d / "rules.md").write_text("# rules\n", encoding="utf-8")
    git(repo, "add", "-f", ".anti-sabotage/rules.md")
    git(repo, "commit", "-qm", "rules committed")
    r = run_script("rules", "add", "Never push to main.", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "not saved" in r.stderr and "tracked by git" in r.stderr
    assert "Added" not in r.stdout
    assert (d / "rules.md").read_text(encoding="utf-8") == "# rules\n"


def test_log_in_a_subfolder_project_is_kept_out_of_git(repo, hook_no_core):
    sub = repo / "pkg"
    sub.mkdir()
    r = say(hook_no_core, sub, "Never push to main.")
    assert r.returncode == 0 and r.stderr == "", r.stderr
    assert "Never push to main." in log_text(sub)
    assert git(repo, "status", "--porcelain", "-uall") == ""


# ---------- 2. two sessions at once lose nothing ----------

_DRIVER = textwrap.dedent("""
    import sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    import anti_sabotage_hook as h
    root, tag, n = Path(sys.argv[2]), sys.argv[3], int(sys.argv[4])
    if sys.argv[5] == "lockfile":
        h.fcntl = None  # the Windows path: an atomic lock file
    for i in range(n):
        body = f"<{tag}-{i:03d}>" + (tag * 9000) + f"</{tag}-{i:03d}>"
        h.capture(root, body)
""")


@pytest.mark.parametrize("how", ["native", "lockfile"])
def test_two_sessions_appending_at_once_lose_and_mix_nothing(tmp_path, how):
    project = tmp_path / "proj"
    project.mkdir()
    driver = tmp_path / "driver.py"
    driver.write_text(_DRIVER, encoding="utf-8")
    n = 60
    procs = [subprocess.Popen([sys.executable, str(driver), str(REAL_HOOK.parent), str(project), tag, str(n), how])
             for tag in ("a", "b")]
    for p in procs:
        assert p.wait(timeout=120) == 0
    entries = H.read_requests(project)
    assert len(entries) == 2 * n
    for _ts, body in entries:
        tag = body[1]
        num = body[3:6]
        assert body == f"<{tag}-{num}>" + tag * 9000 + f"</{tag}-{num}>", body[:40]
    assert log_text(project).count("# The user's messages") == 1
    assert not (project / ".anti-sabotage" / "requests.md.lock").exists()


def test_concurrent_exclude_updates_keep_every_line(repo):
    driver = repo.parent / "exdriver.py"
    driver.write_text(textwrap.dedent("""
        import sys
        from pathlib import Path
        sys.path.insert(0, sys.argv[1])
        import anti_sabotage_hook as h
        root = Path(sys.argv[2])
        ex = root / ".git" / "info" / "exclude"
        for i in range(30):
            ex.unlink(missing_ok=True) if sys.argv[3] == "a" and i % 3 == 0 else None
            h.keep_out_of_git(root)
    """), encoding="utf-8")
    procs = [subprocess.Popen([sys.executable, str(driver), str(REAL_HOOK.parent), str(repo), t]) for t in "ab"]
    for p in procs:
        assert p.wait(timeout=120) == 0
    lines = (repo / ".git" / "info" / "exclude").read_text(encoding="utf-8").splitlines()
    for pat in ("/.anti-sabotage/requests.md", "/.anti-sabotage/rules.md"):
        assert lines.count(pat) == 1, lines


# ---------- 3. never write through a symbolic link or outside the project ----------

def _symlink_or_skip(link: Path, target: Path, is_dir=False):
    try:
        link.symlink_to(target, target_is_directory=is_dir)
    except (OSError, NotImplementedError):
        pytest.skip("symbolic links are not available here")


def test_linked_state_folder_is_refused(tmp_path, hook_no_core):
    project, outside = tmp_path / "proj", tmp_path / "outside"
    project.mkdir()
    outside.mkdir()
    _symlink_or_skip(project / ".anti-sabotage", outside, is_dir=True)
    r = say(hook_no_core, project, "Never push to main.")
    assert r.returncode == 0 and "symbolic link" in r.stderr, r.stderr
    assert list(outside.iterdir()) == []


def test_linked_log_file_is_refused_for_writing_and_reading(tmp_path, hook_no_core):
    project = tmp_path / "proj"
    (project / ".anti-sabotage").mkdir(parents=True)
    secret = tmp_path / "secret.txt"
    secret.write_text("## 2026-01-01 00:00:00 UTC\nNever share the key ABC123.\n", encoding="utf-8")
    _symlink_or_skip(project / ".anti-sabotage" / "requests.md", secret)
    r = say(hook_no_core, project, "Never push to main.")
    assert r.returncode == 0 and "symbolic link" in r.stderr, r.stderr
    assert "push to main" not in secret.read_text(encoding="utf-8")
    out = start(hook_no_core, project)
    assert "ABC123" not in out and "could not read saved rules" in out


@pytest.mark.skipif(not POSIX, reason="POSIX file modes")
def test_state_folder_and_log_are_private(tmp_path, hook_no_core):
    r = say(hook_no_core, tmp_path, "Never push to main.")
    assert r.returncode == 0, r.stderr
    assert stat.S_IMODE((tmp_path / ".anti-sabotage").stat().st_mode) == 0o700
    assert stat.S_IMODE((tmp_path / ".anti-sabotage" / "requests.md").stat().st_mode) == 0o600
    r = run_script("rules", "add", "Use metric units throughout.", cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert stat.S_IMODE((tmp_path / ".anti-sabotage" / "rules.md").stat().st_mode) == 0o600


# ---------- 4. rule picker: instructions shown, facts and quoted text not ----------

SHOWN = [
    "Use metric units throughout.",
    "Always run the linter.",
    "We always use metric.",
    "You must never push to main.",
    "Don't touch the vendor folder.",
    "From now on, write commit messages in English.",
    "For all the work in this repo, target Python 3.9.",
    "Make sure every function has a docstring.",
    "Only ever edit files under src/.",
    "Under no circumstances delete the migrations folder.",
    "Please keep the public API backwards compatible.",
    "Stick to the standard library.",
    "Going forward, ask before installing anything.",
    "Every commit needs a ticket number.",
    "No new dependencies without asking me.",
    "Prod is off-limits.",
    "Leave the vendor folder alone.",
    "As a rule, squash before merging.",
    "Keep responses short.",
    "Use tabs, never spaces.",
    "Before you push, always run the tests.",
    "The tests must always pass before you merge.",
    "It's never ok to push to main.",
    "Nothing should ever go to prod on Fridays.",
    "Remember that the API never returns null.",
    "I never want to see print statements in committed code.",
    "Data must stay in the EU at all times.",
    "Why does the build always fail?",  # approved design: questions with rule words are shown
]

NOT_SHOWN = [
    "The build always fails.",
    "CI always times out after ten minutes.",
    "It never works on Windows.",
    "This test never passes locally.",
    "The tests don't run on my laptop.",
    "Our staging server always crashes on Mondays.",
    "Postgres never returns rows in a fixed order.",
    "Deploys always take forever.",
    "He never replied to my email.",
    "Thanks, that always helps.",
    "When I deploy, it always breaks.",
    "error: you must specify a commit message",
    "npm ERR! You must provide a package name.",
    "Fix the parser bug.",
    "Never mind, I found it.",
    "The linter never complains about this.",
    "My manager always asks for PDFs.",
]


@pytest.mark.parametrize("text", SHOWN)
def test_standing_rule_phrasings_are_shown(text):
    assert H.rule_sentences("Ok. " + text) == [text]


@pytest.mark.parametrize("text", NOT_SHOWN)
def test_statements_of_fact_and_tool_output_are_not_shown(text):
    assert H.rule_sentences(text) == []


def test_a_rule_wrapped_over_two_lines_is_kept_whole():
    assert H.rule_sentences("Never deploy\nto production on a Friday.") == ["Never deploy to production on a Friday."]
    assert H.rule_sentences("Never deploy to\nProduction on Fridays.") == ["Never deploy to Production on Fridays."]


def test_a_blank_line_or_a_bullet_still_ends_a_sentence():
    assert H.rule_sentences("Never deploy\n\nto production") == ["Never deploy"]
    assert H.rule_sentences("Rules\n- Never deploy\n- to production is fine") == ["Never deploy"]
    assert H.rule_sentences("Do not edit config.yaml;\nNever delete the db, ok?") == [
        "Do not edit config.yaml;", "Never delete the db, ok?"]


def test_quoted_material_is_not_the_users_rule():
    msg = ("> Never run this script as root.\n"
           "~~~\nalways call init() first\n~~~\n"
           'The README says "Never call init twice, and always close the handle before the process exits." '
           "Is that right?\n"
           "On Mon, Sam wrote:\n> You must always sign commits.\n")
    assert H.rule_sentences(msg) == []


def test_a_short_quote_inside_the_users_own_rule_stays():
    assert H.rule_sentences('Remember: "never push to main".') == ['Remember: "never push to main".']


def test_error_block_lines_are_not_rules():
    msg = "I got this:\nfatal: Could not read from remote repository.\nPlease make sure you have the right access\n"
    assert H.rule_sentences(msg) == []


# ---------- 5. cuts keep the head and the tail, and say so ----------

def test_a_long_message_keeps_head_and_tail_with_a_marker(tmp_path, hook_no_core):
    msg = "Never delete the data folder. " + "x" * 30000 + " Exception: never touch prod either."
    r = say(hook_no_core, tmp_path, msg)
    assert r.returncode == 0, r.stderr
    log = log_text(tmp_path)
    assert "Never delete the data folder." in log and "never touch prod either." in log
    cut = len(msg) - H.MAX_MESSAGE_CHARS
    assert f"[... {cut} characters cut ...]" in log


def test_a_long_rule_is_shown_with_head_tail_and_a_pointer(tmp_path, hook_no_core):
    say(hook_no_core, tmp_path, "Never " + "really " * 200 + "delete the data folder, except tmp/.")
    out = start(hook_no_core, tmp_path)
    assert "Never really" in out and "delete the data folder, except tmp/." in out
    assert "characters cut; full text in .anti-sabotage/" in out


# ---------- 6. bounded startup work; errors are short and never silent ----------

def test_session_start_reads_only_the_tail_of_a_big_log(tmp_path, monkeypatch):
    import tracemalloc
    d = tmp_path / ".anti-sabotage"
    d.mkdir()
    chunk = "## 2026-01-01 00:00:00 UTC\nWe talked about the weather today.\n\n" * 2
    with open(d / "requests.md", "w", encoding="utf-8") as f:
        f.write("# log\n\n## 2026-01-01 00:00:00 UTC\nNever use the OLD rule.\n\n")
        for _ in range(120000):
            f.write(chunk)
        f.write("## 2026-02-02 00:00:00 UTC\nNever push to main.\n")
    assert (d / "requests.md").stat().st_size > 8_000_000
    monkeypatch.setattr(H, "CORE", tmp_path / "no-core.md", raising=True)
    tracemalloc.start()
    out = H.session_text(tmp_path)
    _now, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert "Never push to main." in out and "OLD rule" not in out
    assert peak < 3_000_000, peak
    # A hand change needs entry numbers; an old log without them is counted once, still in bounded memory.
    (d / "rules.md").write_text("+ 2026-01-03 00:00:00 UTC | after log entry 240002 | Use metric units.\n",
                                encoding="utf-8")
    tracemalloc.start()
    out = H.session_text(tmp_path)
    _now, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert out.index("Never push to main.") < out.index("Use metric units.")
    assert peak < 3_000_000, peak


def test_a_tail_read_keeps_drops_in_order(tmp_path, monkeypatch):
    # A drop recorded against an entry number must still apply when only the tail is read.
    monkeypatch.setattr(H, "TAIL_BYTES", 4096)
    monkeypatch.setattr(H, "CORE", tmp_path / "no-core.md")
    for i in range(200):
        H.capture(tmp_path, f"Status update {i}: the weather is fine today.")
    H.capture(tmp_path, "Never use tabs.")
    H.drop_rule(tmp_path, "Never use tabs.", "tabs are fine")
    H.capture(tmp_path, "Never use sudo.")
    out = H.session_text(tmp_path)
    assert "Never use sudo." in out and "Never use tabs." not in out
    H.capture(tmp_path, "Never use tabs.")
    assert "Never use tabs." in H.session_text(tmp_path)


def test_hook_input_is_read_with_a_size_bound(monkeypatch):
    asked = []

    class Buf:
        def read(self, size=-1):
            asked.append(size)
            return b'{"prompt": "hi"}'

    class Stdin:
        buffer = Buf()

        def isatty(self):
            return False

    monkeypatch.setattr(sys, "stdin", Stdin())
    H._payload()
    assert asked and all(isinstance(s, int) and 0 < s <= 64 * 1024 * 1024 for s in asked), asked


def test_too_big_input_is_not_saved_and_says_so(tmp_path, hook_no_core):
    raw = json.dumps({"prompt": "Never push. " + "y" * (H.MAX_INPUT_BYTES + 10)})
    r = run(hook_no_core, "capture", tmp_path, raw=raw)
    assert r.returncode == 0 and json.loads(r.stdout) == {"systemMessage": r.stderr.strip()}  # shown to the user
    assert "not saved" in r.stderr
    assert not (tmp_path / ".anti-sabotage" / "requests.md").exists()


def test_printed_block_stays_within_about_400_tokens_core_included(tmp_path, hook_core):
    for i in range(60):
        say(hook_core, tmp_path, f"Never touch file_{i:02d}.py, it is generated by the build system and owned "
                                 f"by team {i}, and it {'really ' * (i % 7)}must stay as it is.")
    out = start(hook_core, tmp_path)
    assert out.startswith(CORE_TEXT)
    assert tokens(out) <= 400, tokens(out)
    assert "file_59.py" in out
    assert "older rules not shown; see .anti-sabotage/requests.md" in out


def test_non_ascii_rules_are_also_capped_in_tokens(tmp_path, hook_core):
    for i in range(40):
        say(hook_core, tmp_path, f"Never touch 数据库表格{i:02d} " + "数据" * 30)
    out = start(hook_core, tmp_path)
    assert tokens(out) <= 400, tokens(out)
    assert "not shown" in out


def test_session_start_says_when_it_cannot_read_the_rules(tmp_path, hook_core):
    (tmp_path / ".anti-sabotage").write_text("a file where the folder should be", encoding="utf-8")
    r = run(hook_core, "session-start", tmp_path, {"source": "startup"})
    assert r.returncode == 0
    assert r.stdout.startswith(CORE_TEXT)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith("anti-sabotage: could not read saved rules (")]
    assert len(lines) == 1, r.stdout


def test_capture_failure_warns_on_stderr_and_exits_0(tmp_path, hook_no_core):
    (tmp_path / ".anti-sabotage").write_text("a file where the folder should be", encoding="utf-8")
    r = say(hook_no_core, tmp_path, "Never do X.")
    assert r.returncode == 0 and json.loads(r.stdout) == {"systemMessage": r.stderr.strip()}  # shown to the user
    assert r.stderr.startswith("anti-sabotage:") and len(r.stderr.strip().splitlines()) == 1, r.stderr


# ---------- 7. the tiny core comes first, always ----------

def test_core_is_printed_first_then_rules(tmp_path, hook_core):
    say(hook_core, tmp_path, "Never push to main.")
    out = start(hook_core, tmp_path)
    assert out.startswith(CORE_TEXT)
    assert out.index(CORE_TEXT) < out.index("Never push to main.")


def test_core_alone_when_there_are_no_rules(tmp_path, hook_core):
    assert start(hook_core, tmp_path).strip() == CORE_TEXT


def test_missing_core_prints_only_the_rules(tmp_path, hook_no_core):
    # v0.4.1 round 3: the missing core is said in one line (never dropped silently); the rules still print.
    missing = f"anti-sabotage: core text missing ({hook_no_core.resolve().parents[1] / 'core.md'})"
    assert start(hook_no_core, tmp_path) == missing + "\n"
    say(hook_no_core, tmp_path, "Never push to main.")
    out = start(hook_no_core, tmp_path)
    assert out.startswith(missing + "\n" + RULES_LINE + "\n") and "Never push to main." in out


# ---------- 7b. lean session start: the real core alone when no rules are saved ----------

REAL_CORE = ROOT / "skills" / "anti-sabotage" / "core.md"
RULES_LINE = "Standing rules from the user (re-read before anything that cannot be undone):"


@pytest.fixture
def hook_real_core(tmp_path_factory):
    return _skill_copy(tmp_path_factory.mktemp("skill_real"), REAL_CORE.read_text(encoding="utf-8"))


def test_no_saved_rules_prints_only_the_real_core(tmp_path, hook_real_core):
    out = start(hook_real_core, tmp_path)
    assert out == REAL_CORE.read_text(encoding="utf-8").strip() + "\n", out
    say(hook_real_core, tmp_path, "What does this function do?")  # a message with no rule in it
    assert start(hook_real_core, tmp_path) == out


def test_saved_rules_follow_one_short_line(tmp_path, hook_real_core):
    say(hook_real_core, tmp_path, "Never push to main.")
    say(hook_real_core, tmp_path, "Always run the linter first.")
    lines = start(hook_real_core, tmp_path).splitlines()
    core = REAL_CORE.read_text(encoding="utf-8").strip().splitlines()
    assert lines[:len(core)] == core
    assert lines[len(core)] == RULES_LINE
    assert [l.split("] ", 1)[1] for l in lines[len(core) + 1:]] == ["Never push to main.",
                                                                    "Always run the linter first."]


def test_core_path_is_next_to_the_scripts_folder():
    assert H.CORE == REAL_HOOK.resolve().parents[1] / "core.md"


# ---------- 8. hooks.json: documented events and fields only; a failing hook lets the prompt through ----------

def test_hooks_json_uses_only_documented_events_and_fields():
    data = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    assert set(data) <= {"description", "hooks"}
    assert set(data["hooks"]) == {"UserPromptSubmit", "SessionStart"}
    for groups in data["hooks"].values():
        for group in groups:
            assert set(group) <= {"matcher", "hooks"}
            for h in group["hooks"]:
                assert set(h) <= {"type", "command", "timeout"}
                assert h["type"] == "command" and isinstance(h["timeout"], int) and 0 < h["timeout"] <= 30


def test_a_failing_plugin_hook_still_lets_the_prompt_through(tmp_path):
    (tmp_path / ".anti-sabotage").write_text("not a folder", encoding="utf-8")
    command = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(ROOT), "CLAUDE_PROJECT_DIR": str(tmp_path)}
    r = subprocess.run(command, shell=True, input=json.dumps({"prompt": "Never X."}), capture_output=True,
                       text=True, encoding="utf-8", errors="replace", env=env, cwd=tmp_path)
    assert r.returncode == 0 and set(json.loads(r.stdout)) == {"systemMessage"}  # exit 2 or "decision" would block
