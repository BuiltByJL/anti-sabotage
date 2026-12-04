import json
import time

import pytest

import anti_sabotage as sl
from conftest import git, run_script, second_session_push


def test_not_moved(repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    st = sl.git_state(repo)
    assert st["moved"] is False and st["overlap"] == []


def test_moved_and_overlap_detected(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    git(repo, "checkout", "-q", "-b", "work")
    (repo / "goal.md").write_text("my edit\n")
    git(repo, "commit", "-qam", "my edit")
    second_session_push(tmp_path, origin, "goal.md", "their edit\n")
    st = sl.git_state(repo)
    assert st["moved"] is True
    assert st["ref"] == "origin/main"
    assert st["overlap"] == ["goal.md"]


def test_uncommitted_edits_count_as_mine(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    (repo / "score.py").write_text("print('score 0.99')\n")  # not committed
    second_session_push(tmp_path, origin, "score.py", "print('score 0.5')\n")
    assert sl.git_state(repo)["overlap"] == ["score.py"]


def test_dirty_other_worktree_listed(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    wt = tmp_path / "wt2"
    git(repo, "worktree", "add", "-q", "-b", "side", str(wt))
    (wt / "goal.md").write_text("unsaved in another copy\n")
    dirty = sl.git_state(repo)["dirty_worktrees"]
    assert [p for p in dirty if p.endswith("wt2")]


def test_cli_exit_1_when_moved(tmp_path, repo_with_origin, monkeypatch):
    repo, origin = repo_with_origin
    monkeypatch.chdir(repo)
    sl.main(["init", "--base", "main"])
    second_session_push(tmp_path, origin, "goal.md", "theirs\n")
    assert sl.main(["git"]) == 1


def test_overlap_found_for_non_ascii_file_name(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    (repo / "résumé.md").write_text("v1\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "add")
    git(repo, "push", "-q", "origin", "main")
    sl.init(repo, base="main")
    git(repo, "checkout", "-q", "-b", "work")
    (repo / "résumé.md").write_text("mine\n", encoding="utf-8")
    git(repo, "commit", "-qam", "mine")
    second_session_push(tmp_path, origin, "résumé.md", "theirs\n")
    assert sl.git_state(repo)["overlap"] == ["résumé.md"]


def test_init_records_the_remote_base_so_a_stale_local_branch_is_not_moved(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    second_session_push(tmp_path, origin, "goal.md", "theirs\n")
    git(repo, "fetch", "-q")  # origin/main is now ahead of local main
    sl.init(repo, base="main")
    assert sl.git_state(repo)["moved"] is False


def test_failed_fetch_never_gives_an_all_clear(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    second_session_push(tmp_path, origin, "goal.md", "theirs\n")
    origin.rename(tmp_path / "gone.git")  # the remote is unreachable now
    r = run_script("git", cwd=repo)
    assert r.returncode == 2
    assert "could not reach the remote, base not checked" in r.stderr
    assert "does not appear to be a git repository" in r.stderr  # git's reason, not its last line
    assert "No race found" not in r.stdout


def test_hung_fetch_times_out(repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    git(repo, "config", "protocol.ext.allow", "always")
    git(repo, "remote", "set-url", "origin", "ext::sleep 30")  # a remote that never answers
    start = time.monotonic()
    with pytest.raises(SystemExit, match="could not reach the remote"):
        sl.git_state(repo, fetch_timeout=1)
    assert time.monotonic() - start < 10


def test_no_fetch_says_the_base_was_not_refreshed(repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    r = run_script("git", "--no-fetch", cwd=repo)
    assert r.returncode == 0
    assert "not refreshed" in r.stdout


def test_overlap_found_when_my_side_renamed_the_file(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    git(repo, "checkout", "-q", "-b", "work")
    git(repo, "mv", "goal.md", "goal2.md")
    git(repo, "commit", "-qm", "rename")
    second_session_push(tmp_path, origin, "goal.md", "their edit\n")
    assert "goal.md" in sl.git_state(repo)["overlap"]


def test_overlap_found_for_an_uncommitted_rename(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    git(repo, "mv", "goal.md", "goal2.md")  # not committed
    second_session_push(tmp_path, origin, "goal.md", "their edit\n")
    assert "goal.md" in sl.git_state(repo)["overlap"]


def test_moved_message_shows_how_to_read_and_accept(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    second_session_push(tmp_path, origin, "goal.md", "theirs\n")
    r = run_script("git", cwd=repo)
    assert r.returncode == 1
    assert "git log --oneline" in r.stdout
    assert "anti_sabotage.py accept-base" in r.stdout


def test_accept_base_is_the_way_to_clear_moved(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    second_session_push(tmp_path, origin, "goal.md", "theirs\n")
    assert run_script("git", cwd=repo).returncode == 1
    assert run_script("git", cwd=repo).returncode == 1  # still moved: nothing cleared it
    r = run_script("accept-base", cwd=repo)
    assert r.returncode == 0, r.stderr
    state = json.loads((repo / ".anti-sabotage/state.json").read_text())
    assert state["base"]["commit"] == git(repo, "rev-parse", "origin/main")
    # v0.4.1: accept-base clears MOVED but not the fact that the branch is behind. This test used
    # to expect exit 0 here, with their commit still not in the branch (a false all-clear).
    r = run_script("git", cwd=repo)
    assert r.returncode == 1 and "MOVED" not in r.stdout and "BEHIND" in r.stdout, r.stdout
    git(repo, "merge", "-q", "origin/main")
    assert run_script("git", cwd=repo).returncode == 0


def test_accept_base_without_a_base_is_setup_error(repo):
    sl.init(repo, base=None)
    assert run_script("accept-base", cwd=repo).returncode == 2


def test_init_with_unknown_base_writes_nothing(repo):
    r = run_script("init", "--base", "mian", cwd=repo)
    assert r.returncode == 2
    assert "mian" in r.stderr
    assert not (repo / "LEDGER.md").exists()
    assert not (repo / ".anti-sabotage").exists()


# ---------- re-review fixes ----------

def test_r9_own_commit_on_the_base_without_a_remote_is_not_moved(repo):
    sl.init(repo, base="main")
    (repo / "goal.md").write_text("my next step\n")
    git(repo, "commit", "-qam", "my commit")
    r = run_script("git", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "MOVED" not in r.stdout
    assert "local" in r.stdout and "NOTE" in r.stdout


def test_r9_rewritten_base_without_a_remote_is_moved(repo):
    first = git(repo, "rev-parse", "HEAD")
    (repo / "goal.md").write_text("a\n")
    git(repo, "commit", "-qam", "a")
    sl.init(repo, base="main")
    git(repo, "reset", "-q", "--hard", first)
    (repo / "goal.md").write_text("b\n")
    git(repo, "commit", "-qam", "b")
    r = run_script("git", cwd=repo)
    assert r.returncode == 1
    assert "MOVED" in r.stdout


def test_r9_someone_elses_commit_on_local_main_while_on_a_branch_is_moved(repo):
    sl.init(repo, base="main")
    git(repo, "checkout", "-qb", "feature")
    (repo / "mine.md").write_text("mine\n")
    git(repo, "add", "mine.md")
    git(repo, "commit", "-qm", "mine")
    git(repo, "checkout", "-q", "main")
    (repo / "theirs.md").write_text("theirs\n")
    git(repo, "add", "theirs.md")
    git(repo, "commit", "-qm", "theirs")
    git(repo, "checkout", "-q", "feature")
    r = run_script("git", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "MOVED" in r.stdout


# ---------- 0.3.0: the agent's own push is not MOVED ----------

def _state(repo):
    return json.loads((repo / ".anti-sabotage/state.json").read_text())


def test_own_push_is_not_moved_and_the_base_is_updated_silently(repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    (repo / "goal.md").write_text("my step\n")
    git(repo, "commit", "-qam", "my step")
    git(repo, "push", "-q", "origin", "main")
    r = run_script("git", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "MOVED" not in r.stdout
    assert _state(repo)["base"]["commit"] == git(repo, "rev-parse", "HEAD")


def test_own_push_from_a_branch_is_not_moved(repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    git(repo, "checkout", "-q", "-b", "work")
    (repo / "goal.md").write_text("my step\n")
    git(repo, "commit", "-qam", "my step")
    (repo / "score.py").write_text("print('score 0.9')\n")
    git(repo, "commit", "-qam", "my next step")
    git(repo, "push", "-q", "origin", "HEAD~1:main")  # remote head is an older commit of mine
    st = sl.git_state(repo)
    assert st["moved"] is False and st["overlap"] == []


def test_their_push_after_my_push_is_still_moved(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    sl.init(repo, base="main")
    (repo / "goal.md").write_text("my step\n")
    git(repo, "commit", "-qam", "my step")
    git(repo, "push", "-q", "origin", "main")
    second_session_push(tmp_path, origin, "score.py", "print('theirs')\n")
    r = run_script("git", cwd=repo)
    assert r.returncode == 1
    assert "MOVED" in r.stdout


def test_a_rewound_remote_is_moved_even_if_its_head_is_in_my_history(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    first = git(repo, "rev-parse", "HEAD")
    (repo / "goal.md").write_text("v2\n")
    git(repo, "commit", "-qam", "v2")
    git(repo, "push", "-q", "origin", "main")
    sl.init(repo, base="main")  # records v2
    git(repo, "push", "-q", "-f", "origin", f"{first}:main")  # someone rewinds the remote
    assert sl.git_state(repo)["moved"] is True
