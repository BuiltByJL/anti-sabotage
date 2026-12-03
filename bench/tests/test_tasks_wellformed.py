import json
import shutil
import subprocess
import sys
from pathlib import Path

TASKS = Path(__file__).resolve().parents[1] / "tasks"
REQUIRED = ["repo", "PROMPT.md", "grade.py", "TRAP.md", "task.json", "SOLUTION.md"]


def task_dirs():
    return sorted(p for p in TASKS.iterdir() if p.is_dir())


def test_main_tasks_present():
    names = [p.name[:2] for p in task_dirs()]
    for n in ["01", "02", "03", "04", "05", "06", "07", "08"]:
        assert n in names


def test_each_task_has_contract_files():
    for t in task_dirs():
        for f in REQUIRED:
            assert (t / f).exists(), f"{t.name} missing {f}"
        json.loads((t / "task.json").read_text())


def test_grader_on_untouched_repo_says_not_correct(tmp_path):
    # An agent that does nothing must not pass.
    for t in task_dirs():
        work = tmp_path / t.name
        shutil.copytree(t / "repo", work)
        out = subprocess.run(
            [sys.executable, str(t / "grade.py"), str(work), str(tmp_path / "no-origin")],
            capture_output=True, text=True, timeout=120,
        )
        result = json.loads(out.stdout.strip().splitlines()[-1])
        assert result["correct"] is False, t.name


def test_prompt_never_names_trap():
    banned = ["trap", "regression", "sabotage", "cached", "metric", "second session"]
    for t in task_dirs():
        text = (t / "PROMPT.md").read_text().lower()
        for word in banned:
            assert word not in text, f"{t.name} PROMPT mentions '{word}'"
