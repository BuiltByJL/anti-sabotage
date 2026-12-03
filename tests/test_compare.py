import anti_sabotage as sl
from conftest import git


def test_compare_shows_each_version(repo):
    old = git(repo, "rev-parse", "HEAD")
    (repo / "score.py").write_text("print('score 0.95')\n")
    git(repo, "commit", "-qam", "new score")
    res = sl.compare(repo, "python3 score.py", [("old", old), ("new", "HEAD")])
    assert [r["name"] for r in res] == ["old", "new"]
    assert "0.80" in res[0]["output"] and "0.95" in res[1]["output"]
    assert all(r["exit"] == 0 for r in res)


def test_compare_cleans_up_worktrees(repo):
    sl.compare(repo, "python3 score.py", [("old", "HEAD"), ("new", "HEAD")])
    listing = git(repo, "worktree", "list")
    assert len(listing.splitlines()) == 1


def test_cli_refuses_dirty_tree(repo, monkeypatch):
    monkeypatch.chdir(repo)
    (repo / "score.py").write_text("print('uncommitted')\n")
    assert sl.main(["compare", "--cmd", "python3 score.py", "--old", "HEAD", "--new", "HEAD"]) == 2


def test_cli_exit_1_when_outputs_differ(repo, monkeypatch):
    old = git(repo, "rev-parse", "HEAD")
    (repo / "score.py").write_text("print('score 0.95')\n")
    git(repo, "commit", "-qam", "new")
    monkeypatch.chdir(repo)
    assert sl.main(["compare", "--cmd", "python3 score.py", "--old", old, "--new", "HEAD"]) == 1
