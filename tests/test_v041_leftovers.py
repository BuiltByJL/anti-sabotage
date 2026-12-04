"""v0.4.1 leftovers: the items the first 0.4.1 fix round left open.

1. The checker's `.git/info/exclude` update takes the same lock as the hook's, and appends instead of rewriting.
2. `status` reads only the end of a big requests.md, like session start, and says so.
3. A capture warning reaches the user: JSON `systemMessage` on stdout (exit 0, prompt not blocked).
4. An unreadable local repository is reported as that, not as "could not reach the remote".
5. The no-claims text check flags general claim phrases.
"""
import json
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import anti_sabotage as sl
import anti_sabotage_hook as H
from conftest import git, run_script

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "anti-sabotage" / "scripts"
REAL_HOOK = SCRIPTS / "anti_sabotage_hook.py"


def _exclude_lines(repo):
    return (repo / ".git" / "info" / "exclude").read_text(encoding="utf-8").splitlines()


# ---------- 1. checker and hook share one lock for the exclude file ----------

_CHECKER_DRIVER = textwrap.dedent("""
    import sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    import anti_sabotage as c
    root, n = Path(sys.argv[2]), int(sys.argv[3])
    while not (root / "go").exists():  # start together, so the two writers overlap
        pass
    base = c.LOCAL_ONLY
    for i in range(n):
        c.LOCAL_ONLY = base + (f"/a-{i:03d}",)  # a new line each time, so every call writes
        c._keep_local(root)
""")

_HOOK_DRIVER = textwrap.dedent("""
    import sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    import anti_sabotage_hook as h
    root, n = Path(sys.argv[2]), int(sys.argv[3])
    folder = h._state_folder(root, create=True)
    ex = root / ".git" / "info" / "exclude"
    while not (root / "go").exists():
        pass
    for i in range(n):
        with h._lock(folder):  # what the hook does: append its lines under its lock
            with open(ex, "a", encoding="utf-8", newline="\\n") as f:
                f.write(f"/b-{i:03d}\\n")
""")


def test_checker_and_hook_writing_excludes_at_once_lose_no_line(repo):
    n = 400
    (repo / "ckdriver.py").write_text(_CHECKER_DRIVER, encoding="utf-8")
    (repo / "hkdriver.py").write_text(_HOOK_DRIVER, encoding="utf-8")
    procs = [subprocess.Popen([sys.executable, str(repo / d), str(SCRIPTS), str(repo), str(n)])
             for d in ("ckdriver.py", "hkdriver.py")]
    time.sleep(1.0)  # both started and waiting
    (repo / "go").write_text("go")
    for p in procs:
        assert p.wait(timeout=180) == 0
    lines = _exclude_lines(repo)
    lost = [f"/{t}-{i:03d}" for t in "ab" for i in range(n) if lines.count(f"/{t}-{i:03d}") != 1]
    assert not lost, f"{len(lost)} lines lost or doubled, e.g. {lost[:5]}"
    for pat in sl.LOCAL_ONLY:
        assert lines.count(pat) == 1, (pat, lines)


def test_checker_waits_for_the_hooks_lock_before_touching_the_exclude_file(repo):
    ready = repo.parent / "held.ready"
    holder = textwrap.dedent(f"""
        import sys, time
        from pathlib import Path
        sys.path.insert(0, {str(SCRIPTS)!r})
        import anti_sabotage_hook as h
        root = Path({str(repo)!r})
        with h._lock(h._state_folder(root, create=True)):
            Path({str(ready)!r}).write_text("x")
            time.sleep(1.0)
            with open(root / ".git" / "info" / "exclude", "a", encoding="utf-8") as f:
                f.write("/written-under-the-hook-lock\\n")
    """)
    p = subprocess.Popen([sys.executable, "-c", holder])
    deadline = time.monotonic() + 30
    while not ready.exists():
        assert time.monotonic() < deadline and p.poll() is None, "lock holder did not start"
        time.sleep(0.01)
    sl._keep_local(repo)
    assert p.wait(timeout=30) == 0
    lines = _exclude_lines(repo)
    assert lines.index("/written-under-the-hook-lock") < lines.index("/LEDGER.md"), lines


def test_checker_exclude_update_keeps_the_users_lines_and_adds_once(repo):
    ex = repo / ".git" / "info" / "exclude"
    ex.write_text("# mine\n*.tmp", encoding="utf-8")  # no newline at the end
    sl._keep_local(repo)
    sl._keep_local(repo)
    lines = _exclude_lines(repo)
    assert lines[:2] == ["# mine", "*.tmp"]
    for pat in sl.LOCAL_ONLY:
        assert lines.count(pat) == 1, (pat, lines)


# ---------- 2. status reads only the end of a big log ----------

def test_status_reads_only_the_tail_of_a_big_log(repo):
    sl.init(repo, base=None)
    d = repo / ".anti-sabotage"
    filler = "We talked about the weather today, nothing more. " * 4
    parts = ["# log\n", "\n## 2026-01-01 00:00:00 UTC #1\nNever use the OLD rule.\n"]
    n = 2
    size = 0
    while size < H.TAIL_BYTES + 64 * 1024:
        entry = f"\n## 2026-01-01 00:00:00 UTC #{n}\n{filler}\n"
        parts.append(entry)
        size += len(entry)
        n += 1
    parts.append(f"\n## 2026-02-02 00:00:00 UTC #{n}\nNever push to main.\n")
    (d / "requests.md").write_text("".join(parts), encoding="utf-8")
    r = run_script("status", cwd=repo)
    assert "Never push to main." in r.stdout, r.stdout + r.stderr
    assert "OLD rule" not in r.stdout, "status read the whole log"
    assert "were not read" in r.stdout, r.stdout


# ---------- 3. a capture warning reaches the user ----------

def _say(project, text):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    data = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": text})
    return subprocess.run([sys.executable, str(REAL_HOOK), "capture"], input=data, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=project, timeout=60)


def test_capture_warning_is_a_system_message_the_user_sees(repo):
    d = repo / ".anti-sabotage"
    d.mkdir()
    (d / "requests.md").write_text("# old log\n", encoding="utf-8")
    git(repo, "add", "-f", ".anti-sabotage/requests.md")
    git(repo, "commit", "-qm", "log committed")
    r = _say(repo, "Never push to main.")
    assert r.returncode == 0  # exit 2 would block the prompt
    out = json.loads(r.stdout)  # one JSON object, nothing else on stdout
    assert set(out) == {"systemMessage"}, out  # no "decision" or "continue": the prompt goes through
    assert out["systemMessage"].startswith("anti-sabotage: message not saved")
    assert "tracked by git" in out["systemMessage"]
    assert "not saved" in r.stderr  # still in the debug log


def test_a_saved_message_prints_nothing(tmp_path):
    r = _say(tmp_path, "Never push to main.")
    assert r.returncode == 0 and r.stdout == "" and r.stderr == ""


# ---------- 4. an unreadable local repository is named as such ----------

def test_git_with_a_corrupt_index_says_the_local_repo_could_not_be_read(repo_with_origin):
    repo, _origin = repo_with_origin
    sl.init(repo, base="main")
    (repo / ".git" / "index").write_bytes(b"garbage")
    r = run_script("git", cwd=repo)
    text = r.stdout + r.stderr
    assert r.returncode == 2, text
    assert "could not read the local git repository" in text, text
    assert "index" in text  # git's own error line is shown
    assert "could not reach the remote" not in text, text
    assert "No race found" not in text


# ---------- 5. the no-claims check flags general claim phrases ----------

def test_claim_phrase_check_flags_general_claims():
    from test_skill_text import claim_phrases
    for s in ["It will catch them early.", "This catches mistakes.", "It catches errors in review.",
              "Saves tokens on every run.", "saving tokens", "A proven method.", "It guarantees a result.",
              "This guarantee holds."]:
        assert claim_phrases(s), s
    for s in ["Run the check that proves the step.", "A plain sentence about tests."]:
        assert not claim_phrases(s), s
