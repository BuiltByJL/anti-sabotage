import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "anti-sabotage" / "scripts" / "anti_sabotage.py"
sys.path.insert(0, str(SCRIPT.parent))


def git(cwd, *args):
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def run_script(*args, cwd=None, env_extra=None, input=None):
    """Run the checker as a user would: a separate process, from `cwd`."""
    env = {**os.environ, **(env_extra or {})}
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=env, input=input)


def second_session_push(tmp_path, origin, filename, text):
    other = tmp_path / "other"
    if not other.exists():
        git(tmp_path, "clone", "-q", str(origin), str(other))
        git(other, "config", "user.email", "o@example.com")
        git(other, "config", "user.name", "o")
    git(other, "pull", "-q")
    (other / filename).write_text(text)
    git(other, "add", ".")
    git(other, "commit", "-qm", "other session edit")
    git(other, "push", "-q", "origin", "main")


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    git(r, "config", "user.email", "test@example.com")
    git(r, "config", "user.name", "test")
    (r / "goal.md").write_text("goal v1\n")
    (r / "score.py").write_text("print('score 0.80')\n")
    git(r, "add", ".")
    git(r, "commit", "-qm", "init")
    return r


@pytest.fixture
def repo_with_origin(tmp_path, repo):
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    git(repo, "remote", "add", "origin", str(origin))
    git(repo, "push", "-q", "-u", "origin", "main")
    return repo, origin
