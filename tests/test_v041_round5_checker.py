"""v0.4.1, fifth round (checker).

1. `done` and `status` find the base the same way `git` does (the same function): the recorded base, else the
   branch's upstream, else the remote's default branch. BEHIND makes `done` NOT DONE (exit 1). When no base can
   be found it is "could not check: no base branch" (exit 2), never "skipped" followed by a pass.
2. A base on a remote that is not named origin (`--base upstream/main`, or recorded that way) is fetched from
   that remote. When that fetch fails it is "could not check: could not fetch <remote>" (exit 2).
"""
import json
import sys

from conftest import git, run_script, second_session_push

EXISTS = f"{sys.executable} -c \"import os, sys; sys.exit(0 if os.path.exists('goal.md') else 1)\""


def _init_no_base(repo):
    r = run_script("init", "--goal", "g", "--done-when", EXISTS, "--lock", "goal.md", "--no-tests", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert json.loads((repo / ".anti-sabotage/state.json").read_text())["base"] is None


def _alerts(repo):
    return json.loads((repo / ".anti-sabotage/state.json").read_text()).get("alerts", [])


# ---------- 1. done and status: the same base as `git` ----------

def test_done_with_no_recorded_base_checks_the_upstream_like_git(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    _init_no_base(repo)
    second_session_push(tmp_path, origin, "theirs.md", "theirs\n")
    g = run_script("git", cwd=repo)
    assert g.returncode == 1 and "BEHIND" in g.stdout, g.stdout + g.stderr
    r = run_script("done", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout and "origin/main" in r.stdout, r.stdout
    assert "skipped" not in r.stdout and "All checks pass" not in r.stdout, r.stdout


def test_done_final_does_not_clear_an_unresolved_behind(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    _init_no_base(repo)
    second_session_push(tmp_path, origin, "theirs.md", "theirs\n")
    assert run_script("git", cwd=repo).returncode == 1
    assert any("BEHIND" in a for a in _alerts(repo))
    r = run_script("done", "--final", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "All checks pass" not in r.stdout
    assert any("BEHIND" in a for a in _alerts(repo)), _alerts(repo)
    # once integrated, the gate passes and the final gate clears the alert
    git(repo, "pull", "-q", "--no-rebase", "origin", "main")
    r = run_script("done", "--final", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _alerts(repo) == []


def test_status_with_no_recorded_base_checks_the_upstream_like_git(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    _init_no_base(repo)
    second_session_push(tmp_path, origin, "theirs.md", "theirs\n")
    r = run_script("status", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout, r.stdout


def test_done_on_a_branch_with_no_upstream_checks_the_default_branch(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    git(repo, "checkout", "-q", "-b", "feat")  # no upstream
    _init_no_base(repo)
    second_session_push(tmp_path, origin, "theirs.md", "theirs\n")
    g = run_script("git", cwd=repo)
    assert g.returncode == 1 and "BEHIND" in g.stdout and "origin/main" in g.stdout, g.stdout + g.stderr
    r = run_script("done", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout and "origin/main" in r.stdout, r.stdout


def test_done_and_status_with_no_base_at_all_are_could_not_check(repo):
    _init_no_base(repo)  # no recorded base, no upstream, no remote
    r = run_script("done", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not check: no base branch" in r.stdout, r.stdout
    assert "skipped" not in r.stdout and "All checks pass" not in r.stdout, r.stdout
    s = run_script("status", cwd=repo)
    assert s.returncode == 2, s.stdout + s.stderr
    assert "could not check: no base branch" in s.stdout, s.stdout
    g = run_script("git", cwd=repo)
    assert g.returncode == 2 and "could not check: no base branch" in g.stdout + g.stderr


# ---------- 2. a base on a remote not named origin ----------

def _second_remote(tmp_path, repo):
    up = tmp_path / "up.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(up))
    git(repo, "remote", "add", "upstream", str(up))
    git(repo, "push", "-q", "upstream", "main")
    git(repo, "fetch", "-q", "upstream")
    return up


def _push_to(tmp_path, remote_dir, filename):
    other = tmp_path / "up-other"
    if not other.exists():
        git(tmp_path, "clone", "-q", str(remote_dir), str(other))
        git(other, "config", "user.email", "u@example.com")
        git(other, "config", "user.name", "u")
    git(other, "pull", "-q")
    (other / filename).write_text("theirs\n")
    git(other, "add", ".")
    git(other, "commit", "-qm", "upstream edit")
    git(other, "push", "-q", "origin", "main")


def test_git_base_on_another_remote_fetches_that_remote(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    up = _second_remote(tmp_path, repo)
    _push_to(tmp_path, up, "theirs.md")
    r = run_script("git", "--base", "upstream/main", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout and "upstream/main" in r.stdout, r.stdout
    assert "No race found" not in r.stdout


def test_recorded_base_on_another_remote_is_fetched_by_git_and_done(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    up = _second_remote(tmp_path, repo)
    r = run_script("init", "--base", "upstream/main", "--goal", "g", "--done-when", EXISTS, "--lock", "goal.md",
                   "--no-tests", cwd=repo)
    assert r.returncode == 0, r.stdout + r.stderr
    _push_to(tmp_path, up, "theirs.md")
    r = run_script("done", cwd=repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BEHIND" in r.stdout and "upstream/main" in r.stdout, r.stdout
    g = run_script("git", cwd=repo)
    assert g.returncode == 1 and "BEHIND" in g.stdout, g.stdout + g.stderr


def test_failed_fetch_of_the_base_remote_is_could_not_check(tmp_path, repo_with_origin):
    repo, origin = repo_with_origin
    up = _second_remote(tmp_path, repo)
    up.rename(tmp_path / "up-gone.git")
    r = run_script("git", "--base", "upstream/main", cwd=repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "could not check: could not fetch upstream" in r.stdout + r.stderr
    assert "No race found" not in r.stdout


# ---------- 4. known limits, said plainly ----------

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


def _flat(path):
    return " ".join((ROOT / path).read_text(encoding="utf-8").split())


def _changelog_041():
    text = _flat("docs/CHANGELOG.md")
    start = text.index("## 0.4.1")
    end = text.find("## 0.4.0", start)
    return text[start:end if end != -1 else None]


def test_known_limits_are_listed_in_the_on_demand_reference_and_the_changelog():
    ref = _flat("skills/anti-sabotage/references/on-demand.md")
    assert "## Known limits" in (ROOT / "skills/anti-sabotage/references/on-demand.md").read_text(encoding="utf-8")
    limits = ref[ref.index("## Known limits"):]
    log = _changelog_041()
    assert "Known limits" in log
    for text in (limits, log):
        assert "exit code" in text and "node --test" in text and "init --run" in text, text  # (a)
        assert "|| true" in text and "compare" in text, text                                # (b)
        assert "check rules add" in text and "English" in text, text                         # (c)
