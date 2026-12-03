import anti_sabotage as sl
from conftest import git


def second_session_push(tmp_path, origin, filename, text):
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(origin), str(other))
    git(other, "config", "user.email", "o@example.com")
    git(other, "config", "user.name", "o")
    (other / filename).write_text(text)
    git(other, "commit", "-qam", "other session edit")
    git(other, "push", "-q", "origin", "main")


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
