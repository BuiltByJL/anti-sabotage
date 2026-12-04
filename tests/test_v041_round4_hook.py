"""v0.4.1 round 4: hook fixes from the independent skeptics.

1. Git variables in the hook's environment (GIT_DIR, GIT_WORK_TREE, ...) do not move the project or the
   exclude file: every git command runs on the payload's folder only.
2. Session start always prints the core, and says in one line when the input's cwd is unusable or missing on
   disk, or when core.md is empty.
3. A refused write leaves no empty .anti-sabotage folder; an older folder open to others is made private.
"""
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import anti_sabotage_hook as H
from conftest import git

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "anti-sabotage" / "scripts"
REAL_HOOK = SCRIPTS / "anti_sabotage_hook.py"
REAL_CORE = ROOT / "skills" / "anti-sabotage" / "core.md"
GIT_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CEILING_DIRECTORIES")


def _skill_copy(base: Path, core=None) -> Path:
    (base / "scripts").mkdir(parents=True)
    shutil.copy(REAL_HOOK, base / "scripts" / REAL_HOOK.name)
    shutil.copy(SCRIPTS / "anti_sabotage.py", base / "scripts" / "anti_sabotage.py")
    if core is not None:
        (base / "core.md").write_text(core, encoding="utf-8")
    return base / "scripts" / REAL_HOOK.name


@pytest.fixture
def hook(tmp_path_factory):
    return _skill_copy(tmp_path_factory.mktemp("skill"), core=REAL_CORE.read_text(encoding="utf-8"))


def _clean_env():
    return {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR" and k not in GIT_VARS}


def run(script, mode, payload, project=None, env_extra=None, cwd=None):
    env = _clean_env()
    if project is not None:
        env["CLAUDE_PROJECT_DIR"] = str(project)
    env.update(env_extra or {})
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
    r = subprocess.run([sys.executable, str(script), mode], input=raw, capture_output=True, env=env,
                       cwd=cwd or project or os.getcwd(), timeout=60)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def _status(repo: Path) -> str:
    return subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=repo, env=_clean_env(),
                          capture_output=True, text=True, check=True).stdout


def _other_repo(tmp_path: Path) -> Path:
    other = tmp_path / "other"
    other.mkdir()
    git(other, "init", "-q", "-b", "main")
    return other


def _exclude(repo: Path) -> str:
    p = repo / ".git" / "info" / "exclude"
    return p.read_text(encoding="utf-8") if p.exists() else ""


# ---------- 1. git variables in the environment are ignored ----------

@pytest.mark.parametrize("project_env", [True, False])
def test_git_dir_of_another_valid_repo_is_ignored(repo, tmp_path, hook, project_env):
    other = _other_repo(tmp_path)
    code, out, err = run(hook, "capture", {"prompt": "Never push to main.", "cwd": str(repo)},
                         project=repo if project_env else None, cwd=repo,
                         env_extra={"GIT_DIR": str(other / ".git")})
    assert (code, out, err) == (0, "", "")
    assert "Never push to main." in (repo / ".anti-sabotage" / "requests.md").read_text(encoding="utf-8")
    assert ".anti-sabotage" not in _status(repo)  # the line went into this project's exclude file
    assert "anti-sabotage" in _exclude(repo)
    assert "anti-sabotage" not in _exclude(other)


def test_git_work_tree_elsewhere_does_not_move_the_project(repo, tmp_path, hook):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    code, out, err = run(hook, "capture", {"prompt": "Never push to main.", "cwd": str(repo)}, cwd=repo,
                         env_extra={"GIT_WORK_TREE": str(elsewhere)})
    assert (code, out, err) == (0, "", "")
    assert (repo / ".anti-sabotage" / "requests.md").is_file()
    assert not (elsewhere / ".anti-sabotage").exists()
    assert ".anti-sabotage" not in _status(repo)
    # and a later session (with no git variables) finds the rule
    code, out, err = run(hook, "session-start", {"source": "startup", "cwd": str(repo)}, cwd=repo)
    assert "Never push to main." in out, out


def test_the_exclude_update_ignores_git_variables(repo, tmp_path, monkeypatch):
    other = _other_repo(tmp_path)
    for name in GIT_VARS:
        monkeypatch.setenv(name, str(other / ".git") if name == "GIT_DIR" else str(tmp_path / "nowhere"))
    assert H.add_to_git_exclude(repo, ["/x-round4"], "# test") is True
    assert "/x-round4" in _exclude(repo) and "/x-round4" not in _exclude(other)


# ---------- 2. session start: unusable cwd, missing folder, empty core ----------

def _core_first_line() -> str:
    return REAL_CORE.read_text(encoding="utf-8").strip().splitlines()[0]


@pytest.mark.parametrize("cwd", [5, ["a"], {"x": 1}, ""])
def test_session_start_with_an_unusable_cwd_prints_the_core_and_says_so(tmp_path, hook, cwd):
    code, out, err = run(hook, "session-start", {"source": "startup", "cwd": cwd}, cwd=tmp_path)
    assert code == 0
    assert out.splitlines()[0] == _core_first_line(), out
    assert "anti-sabotage: hook input had no usable cwd" in out, out
    assert "could not read saved rules" not in out, out


@pytest.mark.parametrize("cwd", [5, ""])
def test_capture_with_an_unusable_cwd_is_not_saved_and_says_so(tmp_path, hook, cwd):
    code, out, err = run(hook, "capture", {"prompt": "Never push to main.", "cwd": cwd}, cwd=tmp_path)
    assert code == 0
    assert "hook input had no usable cwd" in err and "not saved" in err, err
    assert json.loads(out) == {"systemMessage": err.strip()}
    assert not (tmp_path / ".anti-sabotage").exists()


def test_session_start_in_a_missing_folder_prints_the_core_and_says_so(tmp_path, hook):
    missing = tmp_path / "gone"
    code, out, err = run(hook, "session-start", {"source": "startup", "cwd": str(missing)}, cwd=tmp_path)
    assert code == 0
    assert out.splitlines()[0] == _core_first_line(), out
    assert f"anti-sabotage: folder not found: {missing}" in out, out


def test_capture_in_a_missing_folder_is_not_saved_and_says_so(tmp_path, hook):
    missing = tmp_path / "gone"
    code, out, err = run(hook, "capture", {"prompt": "Never push to main.", "cwd": str(missing)}, cwd=tmp_path)
    assert code == 0
    assert f"folder not found: {missing}" in err and "not saved" in err, err
    assert not missing.exists()


@pytest.mark.parametrize("core", ["", "  \n\n"])
def test_empty_core_is_said(tmp_path_factory, tmp_path, core):
    script = _skill_copy(tmp_path_factory.mktemp("skill_empty"), core=core)
    run(script, "capture", {"prompt": "Never push to main."}, project=tmp_path)
    code, out, err = run(script, "session-start", {"source": "startup"}, project=tmp_path)
    path = script.resolve().parents[1] / "core.md"
    assert code == 0
    assert out.splitlines()[0] == f"anti-sabotage: core text empty ({path})", out
    assert "Never push to main." in out


# ---------- 3. no empty folder after a refusal; an open folder is made private ----------

def _broken_checkout(tmp_path: Path) -> Path:
    project = tmp_path / "broken"
    project.mkdir()
    (project / ".git").write_text("gitdir: /nonexistent/anti-sabotage-test/.git\n", encoding="utf-8")
    return project


def test_a_refused_capture_leaves_no_folder(tmp_path, hook):
    project = _broken_checkout(tmp_path)
    code, out, err = run(hook, "capture", {"prompt": "Never push to main."}, project=project)
    assert code == 0 and "not saved" in err, err
    assert not (project / ".anti-sabotage").exists()


def test_a_refused_rules_add_leaves_no_folder(tmp_path):
    project = _broken_checkout(tmp_path)
    with pytest.raises(H.Unsafe):
        H.add_rule(project, "Never push to main.")
    assert not (project / ".anti-sabotage").exists()


def test_a_refused_capture_keeps_an_existing_folder(tmp_path, hook):
    project = _broken_checkout(tmp_path)
    (project / ".anti-sabotage").mkdir()
    (project / ".anti-sabotage" / "notes.txt").write_text("mine", encoding="utf-8")
    run(hook, "capture", {"prompt": "Never push to main."}, project=project)
    assert (project / ".anti-sabotage" / "notes.txt").read_text(encoding="utf-8") == "mine"


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_an_open_state_folder_is_made_private_on_write(tmp_path, hook):
    folder = tmp_path / ".anti-sabotage"
    folder.mkdir()
    os.chmod(folder, 0o755)
    code, out, err = run(hook, "capture", {"prompt": "Never push to main."}, project=tmp_path)
    assert (code, out, err) == (0, "", "")
    assert stat.S_IMODE(os.stat(folder).st_mode) == 0o700
