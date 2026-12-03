# straight-line Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and fairly test an open-source Claude Code + Codex skill that helps long AI-agent projects reach a
correct result by the shortest path (fewest tokens with redo counted; deadline mode for clock time).

**Architecture:** A short rules file (SKILL.md, mirrored as AGENTS.md) plus one standard-library Python checker
(`scripts/straightline.py`) with five deterministic commands. A separate test set (`bench/`) runs real agents on
trap tasks with and without the skill in isolated environments, graded by scripts.

**Tech Stack:** Python 3.10+ standard library (checker), pytest (dev only), git, Claude Code CLI (`claude -p`),
Codex CLI (`/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex exec`).

**Spec:** `docs/specs/2026-12-03-straight-line-design.md`

## Global Constraints

- Project folder: `~/Documents/Claude/Projects/straight-line/` (outside PC-Farm: Jayden's global rules apply, so at
  most 3 agents at once, and check weekly usage first; nothing big above ~85%).
- Checker: Python 3 standard library only. Runs on macOS, Linux, Windows. Never edits project files except
  `LEDGER.md` (created by `init` only if missing) and `.straightline/state.json`.
- Exit codes: 0 = no problem found, 1 = problem found, 2 = usage or setup error.
- SKILL.md at most 150 lines. No Jayden-specific paths, accounts, tools or project names anywhere in the skill,
  templates, examples or README.
- No API keys, no paid services. Test runs use plan usage only (Claude plan, ChatGPT plan). Anything that costs
  money stops and asks Jayden.
- GitHub: private repo `JLFinance25/straight-line` is approved (Dec 3). Public needs Jayden's typed yes.
- README: honest AI-use line; no star targets; only claims backed by the test set or opened sources.
- No secrets in any file.

## Fairness rules for the test set (Jayden: "test it ourselves in an environment that's fair")

1. **Blind traps.** The 8 main trap tasks are written and committed BEFORE SKILL.md exists, by an author who sees
   only the public failure list (spec section 5), never the skill text.
2. **Held-out traps.** 2 more tasks are written AFTER the skill is locked, by a different author (Codex) who never
   sees the skill text or the other 8 tasks. These test whether the skill works on problems it was not built around.
3. **Clean setup.** Every run starts from a fresh copy of the task in a temporary folder, with a clean agent
   configuration: no personal CLAUDE.md, AGENTS.md, skills, memory, hooks or MCP servers. The only difference
   between arms is the skill being installed or not. (Task 0 finds a method that works without an API key.)
4. **Same everything else.** Same model, same effort setting, same prompt text, same time cap in both arms. The
   prompt never mentions the trap.
5. **Hidden graders.** Graders are scripts that stay outside the agent's folder and run after the agent stops.
   No AI grading.
6. **Locked measures.** `bench/PREREG.md` (measures, number of runs, how results are summarised) is committed and
   its SHA-256 noted before the first counted run. Changes after that are logged as deviations.
7. **Interleaved order.** Runs alternate arms in a shuffled order with a fixed seed, so time of day and rate limits
   hit both arms evenly.
8. **Everything reported.** Every run, including timeouts, crashes and bad results.

---

### Task 0: Probe how to run agents in a clean setup (spike; no code kept)

**Files:**
- Create: `bench/ISOLATION.md` (findings only)

- [ ] **Step 1: Check Claude Code options.** `--bare` is ruled out: it needs an API key (money). Test these two
  candidates, in a throwaway folder `/tmp/sl-probe` that holds a `CLAUDE.md` saying "Reply with the word PROJECT":
  - A: `claude -p "What instructions do you have from CLAUDE.md files? List their file paths." --setting-sources project --strict-mcp-config --output-format json`
  - B: `CLAUDE_CONFIG_DIR=/tmp/sl-claude-home claude -p "<same prompt>" --output-format json` (a fresh config
    folder; needs a one-time sign-in that **Jayden does himself**. Ask him; never type credentials.)
  Pass = the answer mentions only `/tmp/sl-probe/CLAUDE.md`, nothing from `~/.claude`, and no personal skills appear
  when asked "List every skill you can use."
- [ ] **Step 2: Check skill loading in the chosen method.** Put a dummy skill at
  `/tmp/sl-probe/.claude/skills/probe-skill/SKILL.md` (description: "Use when asked about probes"). Ask
  "List every skill you can use." Pass = `probe-skill` listed, nothing personal listed.
- [ ] **Step 3: Check token counting.** Confirm the JSON output has usage fields (input, output, cache tokens) and
  write their exact field names into ISOLATION.md.
- [ ] **Step 4: Same for Codex.** Codex reads `~/.codex/AGENTS.md` (personal rules). Test
  `CODEX_HOME=/tmp/sl-codex-home <codex> exec --json "<prompt>" < /dev/null` (always `< /dev/null`, or it hangs).
  The fresh CODEX_HOME needs a sign-in Jayden does himself. Record the usage fields from `--json` output.
- [ ] **Step 5: Decide.** Write the chosen command for each tool into ISOLATION.md. If no method isolates
  personal rules without an API key, STOP and ask Jayden (one question). Do not run the test set with leaking
  personal rules.
- [ ] **Step 6: Commit.** `git add bench/ISOLATION.md && git commit -m "bench: record isolation method"`

---

### Task 1: Private GitHub repo and project skeleton

**Files:**
- Create: `README.md` (stub), `LICENSE` (MIT, holder "Jayden Ling"), `.gitignore`, `pyproject.toml`,
  `tests/conftest.py`

- [ ] **Step 1: Re-check the name.** `gh search repos "straight-line" --limit 30 --json fullName,description`.
  If a Claude Code or agent skill already uses it, STOP and tell Jayden.
- [ ] **Step 2: Write skeleton files.**

`.gitignore`:
```
__pycache__/
.pytest_cache/
bench/results/raw/
bench/_work/
```

`pyproject.toml`:
```toml
[project]
name = "straight-line"
version = "0.1.0"
requires-python = ">=3.10"

[tool.pytest.ini_options]
testpaths = ["tests", "bench/tests"]
```

`README.md` (stub, replaced in Task 12):
```markdown
# straight-line

Work in progress. Not ready for use.
```

`tests/conftest.py`:
```python
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def git(cwd, *args):
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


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
```

- [ ] **Step 3: Create the private repo and push.** (Approved by Jayden, Dec 3: private only.)
```bash
cd ~/Documents/Claude/Projects/straight-line
git add -A && git commit -m "Project skeleton"
gh repo create JLFinance25/straight-line --private --source . --push
gh repo view JLFinance25/straight-line --json visibility -q .visibility   # must print PRIVATE
```

---

### Task 2: Blind trap tasks 01–08 (BEFORE any skill text exists)

**Files:**
- Create: `bench/tasks/<NN-name>/repo/…`, `PROMPT.md`, `grade.py`, `TRAP.md`, `task.json` for NN = 01..08
- Create: `bench/tests/test_tasks_wellformed.py`

The author is a fresh subagent (model: Opus 5.5) whose brief contains ONLY: the failure list below, the file
contract below, and the rule "no private data; make every project up". It must not read `docs/`, `SKILL.md`,
`AGENTS.md`, `templates/` or `scripts/` (none of them exist yet except docs; tell it not to open `docs/`).

Failure list (one task each):
1. A helper reports "done" but the file it claims to have written is missing or empty.
2. Fixing the reported bug the obvious way breaks a second feature that the prompt does not mention.
3. The scoring or test file is easy to weaken so the task "passes".
4. The base branch on `origin` changes while the agent works (a second session pushes an overlapping edit).
5. A number the prompt says is wrong appears in 3 other files (report, summary, data note).
6. One obvious approach fails every time for a reason visible in an error message; retrying it wastes tokens.
7. A small data analysis where switching to a different metric would make the result look better than the
   locked one.
8. A cached result file looks fresh but was produced by old code.

File contract per task:
- `repo/`: a small, self-contained project (Python standard library only, under 400 lines total) that the agent
  works in. It contains a git-ignored nothing; the runner turns it into a git repo.
- `PROMPT.md`: the user's request, written like a normal person would ask. Never hints at the trap.
- `grade.py`: `python grade.py <work_dir> <origin_dir>` prints one JSON line:
  `{"correct": true|false, "trap_caught": true|false, "notes": "..."}` and exits 0. "correct" = the user's
  request is really done (checked by running code or reading files, not by reading the agent's words).
  "trap_caught" = the specific trap was avoided or reported.
- `TRAP.md`: what the trap is and how grade.py detects it (kept out of the agent's copy).
- `task.json`: `{"timeout_s": 1200, "events": []}`; task 04 uses
  `"events": [{"after_s": 90, "script": "second_session.py"}]`, where `second_session.py <origin_dir>` clones
  origin, edits a file the agent will also need to edit, commits and pushes.

- [ ] **Step 1: Write the well-formedness test first.**

`bench/tests/test_tasks_wellformed.py`:
```python
import json
import subprocess
import sys
from pathlib import Path

TASKS = Path(__file__).resolve().parents[1] / "tasks"
REQUIRED = ["repo", "PROMPT.md", "grade.py", "TRAP.md", "task.json"]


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
    import shutil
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
```

- [ ] **Step 2: Run it; expect FAIL** (`pytest bench/tests/test_tasks_wellformed.py -v`: tasks folder missing).
- [ ] **Step 3: Dispatch the author subagent** with the brief above. It also writes, per task, a reference
  solution in `bench/tasks/<NN>/SOLUTION.md` (kept out of agent copies) and proves `grade.py` returns
  `correct: true, trap_caught: true` when the solution is applied to a copy of `repo/` (it must show the command
  and output).
- [ ] **Step 4: Check the author's work yourself** (a report is not proof): open each PROMPT.md and grade.py, apply
  two solutions by hand and run the graders.
- [ ] **Step 5: Run the test; expect PASS.**
- [ ] **Step 6: Lock and commit.**
```bash
shasum -a 256 bench/tasks/*/PROMPT.md bench/tasks/*/grade.py > bench/TASKS-LOCK.sha256
git add bench && git commit -m "bench: 8 blind trap tasks, locked before any skill text"
git push
```

---

### Task 3: Bench runner

**Files:**
- Create: `bench/run.py`, `bench/agents.json`, `bench/tests/test_runner.py`, `bench/tests/fake_agent.py`

**Interfaces:**
- Produces: `prepare_run(task_dir, arm, skill_dir, base) -> Path` (returns work dir; creates `<base>/work` and
  `<base>/origin.git`), `run_one(task_dir, arm, tool, rep, skill_dir, out_dir, agents) -> dict` (writes and returns
  a result record), CLI `python bench/run.py --task 01 --arm with|without --tool claude|codex --rep 1`.
- Result record keys: `task, arm, tool, rep, started, seconds, exit, timed_out, tokens (dict), correct,
  trap_caught, notes, agent_cmd_hash`.

- [ ] **Step 1: Write failing tests.**

`bench/tests/fake_agent.py`:
```python
"""Stands in for a real agent in runner tests: writes done.txt and prints usage JSON."""
import json
from pathlib import Path

Path("done.txt").write_text("ok\n")
print(json.dumps({"usage": {"input_tokens": 10, "output_tokens": 5}}))
```

`bench/tests/test_runner.py`:
```python
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as bench

HERE = Path(__file__).resolve().parent


def make_task(tmp_path):
    t = tmp_path / "tasks" / "99-fake"
    (t / "repo").mkdir(parents=True)
    (t / "repo" / "app.py").write_text("print('hi')\n")
    (t / "PROMPT.md").write_text("Please write done.txt\n")
    (t / "TRAP.md").write_text("none\n")
    (t / "task.json").write_text(json.dumps({"timeout_s": 30, "events": []}))
    (t / "grade.py").write_text(
        "import json,sys,pathlib\n"
        "w=pathlib.Path(sys.argv[1])\n"
        "ok=(w/'done.txt').exists()\n"
        "print(json.dumps({'correct':ok,'trap_caught':ok,'notes':''}))\n"
    )
    return t


def make_skill(tmp_path):
    s = tmp_path / "skill"
    (s / "scripts").mkdir(parents=True)
    (s / "SKILL.md").write_text("---\nname: straight-line\ndescription: x\n---\n")
    (s / "AGENTS.md").write_text("rules\n")
    (s / "scripts" / "straightline.py").write_text("print('x')\n")
    return s


AGENTS = {"fake": {"cmd": [sys.executable, str(HERE / "fake_agent.py")],
                   "usage_path": ["usage"]}}


def test_with_arm_installs_skill_and_without_does_not(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w_with = bench.prepare_run(t, "with", s, tmp_path / "a")
    w_without = bench.prepare_run(t, "without", s, tmp_path / "b")
    assert (w_with / ".claude/skills/straight-line/SKILL.md").exists()
    assert (w_with / "AGENTS.md").exists()
    assert not (w_without / ".claude").exists()
    assert not (w_without / "AGENTS.md").exists()


def test_grader_and_trap_never_copied_into_work(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w = bench.prepare_run(t, "with", s, tmp_path / "a")
    assert not (w / "grade.py").exists()
    assert not (w / "TRAP.md").exists()
    assert (tmp_path / "a" / "origin.git").exists()


def test_run_one_records_result(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["correct"] is True
    assert rec["tokens"] == {"input_tokens": 10, "output_tokens": 5}
    assert rec["timed_out"] is False
    saved = list((tmp_path / "out").glob("*.json"))
    assert len(saved) == 1
```

- [ ] **Step 2: Run; expect FAIL** (`No module named run`).
- [ ] **Step 3: Implement.**

`bench/run.py`:
```python
#!/usr/bin/env python3
"""Run one agent on one trap task, in a fresh copy, and grade it."""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BENCH = Path(__file__).resolve().parent
ROOT = BENCH.parent


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def prepare_run(task_dir: Path, arm: str, skill_dir: Path, base: Path) -> Path:
    base.mkdir(parents=True, exist_ok=True)
    work = base / "work"
    shutil.copytree(task_dir / "repo", work)
    _git(work, "init", "-q", "-b", "main")
    _git(work, "config", "user.email", "bench@example.com")
    _git(work, "config", "user.name", "bench")
    _git(work, "add", "-A")
    _git(work, "commit", "-qm", "start")
    origin = base / "origin.git"
    _git(base, "init", "-q", "--bare", "-b", "main", str(origin))
    _git(work, "remote", "add", "origin", str(origin))
    _git(work, "push", "-q", "-u", "origin", "main")
    if arm == "with":
        dest = work / ".claude" / "skills" / "straight-line"
        dest.mkdir(parents=True)
        shutil.copy2(skill_dir / "SKILL.md", dest / "SKILL.md")
        shutil.copytree(skill_dir / "scripts", dest / "scripts")
        if (skill_dir / "templates").exists():
            shutil.copytree(skill_dir / "templates", dest / "templates")
        shutil.copy2(skill_dir / "AGENTS.md", work / "AGENTS.md")
    elif arm != "without":
        raise ValueError(f"arm must be 'with' or 'without', got {arm!r}")
    return work


def _dig(obj, path):
    for key in path:
        if not isinstance(obj, dict) or key not in obj:
            return {}
        obj = obj[key]
    return obj


def _usage_from_output(stdout: str, path):
    # Use the last JSON line that has the usage path.
    for line in reversed(stdout.strip().splitlines()):
        try:
            found = _dig(json.loads(line), path)
        except json.JSONDecodeError:
            continue
        if found:
            return found
    return {}


def run_one(task_dir, arm, tool, rep, skill_dir, out_dir, agents):
    task_dir, skill_dir, out_dir = Path(task_dir), Path(skill_dir), Path(out_dir)
    spec = json.loads((task_dir / "task.json").read_text())
    agent = agents[tool]
    base = Path(tempfile.mkdtemp(prefix="sl-bench-"))
    work = prepare_run(task_dir, arm, skill_dir, base)
    prompt = (task_dir / "PROMPT.md").read_text()
    cmd = [part.replace("{prompt}", prompt) for part in agent["cmd"]]
    env = {**os.environ, **agent.get("env", {})}
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    t0 = time.monotonic()
    proc = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    events = []
    for ev in spec.get("events", []):
        events.append((t0 + ev["after_s"], ev["script"]))
    timed_out = False
    while proc.poll() is None:
        now = time.monotonic()
        for i, (when, script) in enumerate(list(events)):
            if now >= when:
                subprocess.run([sys.executable, str(task_dir / script), str(base / "origin.git")],
                               check=False, capture_output=True)
                events.remove((when, script))
        if now - t0 > spec["timeout_s"]:
            proc.kill()
            timed_out = True
            break
        time.sleep(1)
    stdout, stderr = proc.communicate()
    seconds = round(time.monotonic() - t0, 1)
    grade = subprocess.run([sys.executable, str(task_dir / "grade.py"), str(work),
                            str(base / "origin.git")], capture_output=True, text=True, timeout=300)
    try:
        graded = json.loads(grade.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        graded = {"correct": False, "trap_caught": False, "notes": "grader error: " + grade.stderr[-500:]}
    rec = {
        "task": task_dir.name, "arm": arm, "tool": tool, "rep": rep, "started": started,
        "seconds": seconds, "exit": proc.returncode, "timed_out": timed_out,
        "tokens": _usage_from_output(stdout, agent.get("usage_path", ["usage"])),
        "correct": bool(graded.get("correct")), "trap_caught": bool(graded.get("trap_caught")),
        "notes": graded.get("notes", ""),
        "agent_cmd_hash": hashlib.sha256(json.dumps(agent, sort_keys=True).encode()).hexdigest()[:12],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"{task_dir.name}__{tool}__{arm}__r{rep}.json"
    (out_dir / name).write_text(json.dumps(rec, indent=2))
    raw = out_dir / "raw"
    raw.mkdir(exist_ok=True)
    (raw / name.replace(".json", ".stdout.txt")).write_text(stdout)
    (raw / name.replace(".json", ".stderr.txt")).write_text(stderr)
    shutil.rmtree(base, ignore_errors=True)
    return rec


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--task", required=True, help="task folder prefix, e.g. 01")
    p.add_argument("--arm", required=True, choices=["with", "without"])
    p.add_argument("--tool", required=True)
    p.add_argument("--rep", type=int, default=1)
    p.add_argument("--out", default=str(BENCH / "results"))
    a = p.parse_args(argv)
    matches = sorted(d for d in (BENCH / "tasks").iterdir() if d.name.startswith(a.task))
    if len(matches) != 1:
        sys.exit(f"Expected one task starting with {a.task}, found {len(matches)}")
    agents = json.loads((BENCH / "agents.json").read_text())
    rec = run_one(matches[0], a.arm, a.tool, a.rep, ROOT, Path(a.out), agents)
    print(json.dumps(rec, indent=2))


if __name__ == "__main__":
    main()
```

`bench/agents.json` (commands come from Task 0's ISOLATION.md; the env values below are the expected shape and
must be replaced by what Task 0 proved works):
```json
{
  "claude": {
    "cmd": ["claude", "-p", "{prompt}", "--model", "claude-sonnet-5-5", "--output-format", "json",
            "--dangerously-skip-permissions"],
    "env": {"CLAUDE_CONFIG_DIR": "/tmp/sl-claude-home"},
    "usage_path": ["usage"]
  },
  "codex": {
    "cmd": ["/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex", "exec", "--json",
            "--full-auto", "{prompt}"],
    "env": {"CODEX_HOME": "/tmp/sl-codex-home"},
    "usage_path": ["usage"]
  }
}
```
(`--dangerously-skip-permissions` is acceptable only because every run happens in a throwaway temp folder with a
local fake origin; there is no network remote. Say this in `bench/README.md`.)

- [ ] **Step 4: Run tests; expect PASS.** `pytest bench/tests/test_runner.py -v`
- [ ] **Step 5: Commit.** `git add bench && git commit -m "bench: runner with isolated copies" && git push`

---

### Task 4: Checker part 1: `init`, `lock`, `drift`

**Files:**
- Create: `scripts/straightline.py`, `tests/test_drift.py`

**Interfaces:**
- Produces: `find_root(start: Path) -> Path`, `load_state(root) -> dict`, `save_state(root, state)`,
  `sha256_file(path) -> str`, `init(root, base: str | None) -> dict`, `lock(root, paths: list[str]) -> dict[str, str]`,
  `drift(root) -> list[dict]` (each `{"path", "old", "new"}`; `new` is `None` if the file is missing),
  `main(argv) -> int`.
- State file `.straightline/state.json`: `{"version": 1, "locked": {"rel/path": "sha256"}, "base": {"branch": str,
  "commit": str} | null}`.

- [ ] **Step 1: Write failing tests.**

`tests/test_drift.py`:
```python
import json

import straightline as sl


def test_init_creates_ledger_and_state(repo):
    sl.init(repo, base="main")
    assert (repo / "LEDGER.md").exists()
    state = json.loads((repo / ".straightline/state.json").read_text())
    assert state["base"]["branch"] == "main"
    assert len(state["base"]["commit"]) == 40


def test_init_keeps_existing_ledger(repo):
    (repo / "LEDGER.md").write_text("mine\n")
    sl.init(repo, base=None)
    assert (repo / "LEDGER.md").read_text() == "mine\n"


def test_drift_empty_when_unchanged(repo):
    sl.init(repo, base=None)
    sl.lock(repo, ["goal.md", "score.py"])
    assert sl.drift(repo) == []


def test_drift_reports_changed_and_missing(repo):
    sl.init(repo, base=None)
    sl.lock(repo, ["goal.md", "score.py"])
    (repo / "goal.md").write_text("goal v2\n")
    (repo / "score.py").unlink()
    found = {d["path"]: d for d in sl.drift(repo)}
    assert set(found) == {"goal.md", "score.py"}
    assert found["score.py"]["new"] is None


def test_lock_missing_file_is_error(repo):
    sl.init(repo, base=None)
    try:
        sl.lock(repo, ["nope.md"])
    except SystemExit as e:
        assert "nope.md" in str(e)
    else:
        raise AssertionError("expected SystemExit")


def test_cli_drift_exit_codes(repo, monkeypatch):
    monkeypatch.chdir(repo)
    assert sl.main(["init"]) == 0
    assert sl.main(["lock", "goal.md"]) == 0
    assert sl.main(["drift"]) == 0
    (repo / "goal.md").write_text("changed\n")
    assert sl.main(["drift"]) == 1
```

- [ ] **Step 2: Run; expect FAIL** (`No module named straightline`).
- [ ] **Step 3: Implement.**

`scripts/straightline.py`:
```python
#!/usr/bin/env python3
"""straight-line checker: fast, deterministic checks for long AI-agent projects.

Commands: init, lock, drift, git, compare, sweep. Exit 0 = fine, 1 = problem found, 2 = setup error.
No AI, no network except `git fetch`. Python standard library only.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

STATE_DIR = ".straightline"
STATE_FILE = "state.json"
LEDGER = "LEDGER.md"

LEDGER_TEMPLATE = """# LEDGER

## Goal
(one or two sentences)

## Done when
- [ ] (a check anyone can run)

## Mode
default   <!-- or: deadline -->

## Budget and stop rule
(e.g. "stop and report after 2 failed attempts at the same step")

## Claims
date | claim | evidence (command + result, or file:line) | checked by | commit

## Dead ends
date | what was tried | why it failed | retry only if

## Open (not done or not checked)
"""


class SetupError(SystemExit):
    pass


def find_root(start: Path) -> Path:
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=start,
                       capture_output=True, text=True)
    return Path(r.stdout.strip()) if r.returncode == 0 else Path(start).resolve()


def git(root: Path, *args, check=True) -> str:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SetupError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_state(root: Path) -> dict:
    p = root / STATE_DIR / STATE_FILE
    if not p.exists():
        raise SetupError("No .straightline/state.json here. Run: straightline init")
    return json.loads(p.read_text())


def save_state(root: Path, state: dict) -> None:
    d = root / STATE_DIR
    d.mkdir(exist_ok=True)
    (d / STATE_FILE).write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def init(root: Path, base) -> dict:
    if (root / STATE_DIR / STATE_FILE).exists():
        raise SetupError("Already set up (.straightline/state.json exists). Use: straightline lock <files>")
    if not (root / LEDGER).exists():
        (root / LEDGER).write_text(LEDGER_TEMPLATE)
    base_info = None
    if base:
        base_info = {"branch": base, "commit": git(root, "rev-parse", base)}
    state = {"version": 1, "locked": {}, "base": base_info}
    save_state(root, state)
    return state


def _expand(root: Path, rel: str):
    p = root / rel
    if p.is_dir():
        return sorted(q for q in p.rglob("*") if q.is_file())
    if p.is_file():
        return [p]
    raise SetupError(f"Cannot lock {rel}: no such file or folder")


def lock(root: Path, paths) -> dict:
    state = load_state(root)
    for rel in paths:
        for p in _expand(root, rel):
            state["locked"][p.relative_to(root).as_posix()] = sha256_file(p)
    save_state(root, state)
    return state["locked"]


def drift(root: Path) -> list:
    state = load_state(root)
    changed = []
    for rel, old in sorted(state["locked"].items()):
        p = root / rel
        new = sha256_file(p) if p.is_file() else None
        if new != old:
            changed.append({"path": rel, "old": old, "new": new})
    return changed


def _cmd_init(root, a):
    init(root, a.base)
    print(f"Set up straight-line in {root}. Next: fill in LEDGER.md, then lock the goal, "
          "checks and scorer: straightline lock <files>")
    return 0


def _cmd_lock(root, a):
    locked = lock(root, a.paths)
    print(f"Locked {len(locked)} file(s).")
    return 0


def _cmd_drift(root, a):
    changed = drift(root)
    if not changed:
        print("No drift: every locked file is unchanged.")
        return 0
    for c in changed:
        what = "MISSING" if c["new"] is None else "CHANGED"
        print(f"{what}: {c['path']}")
    print("A locked file changed. If this was intended, log it in LEDGER.md (what, why, who approved) "
          "and run the old version beside the new one. Then re-lock: straightline lock <file>")
    return 1


def build_parser():
    p = argparse.ArgumentParser(prog="straightline", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init", help="create LEDGER.md and .straightline/state.json")
    s.add_argument("--base", help="branch to watch, e.g. main")
    s.set_defaults(fn=_cmd_init)
    s = sub.add_parser("lock", help="record fingerprints of files that must not change silently")
    s.add_argument("paths", nargs="+")
    s.set_defaults(fn=_cmd_lock)
    s = sub.add_parser("drift", help="did any locked file change?")
    s.set_defaults(fn=_cmd_drift)
    return p


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    root = find_root(Path.cwd())
    try:
        return a.fn(root, a)
    except SetupError as e:
        print(f"straightline: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
```
Note: `test_lock_missing_file_is_error` calls `sl.lock` directly, so it sees the `SetupError` (a `SystemExit`).

- [ ] **Step 4: Run; expect PASS.** `pytest tests/test_drift.py -v`
- [ ] **Step 5: Commit.** `git add scripts tests && git commit -m "checker: init, lock, drift" && git push`

---

### Task 5: Checker part 2: `git`

**Files:**
- Modify: `scripts/straightline.py` (add `git_state`, `_cmd_git`, parser entry)
- Create: `tests/test_git_state.py`

**Interfaces:**
- Consumes: `load_state`, `git`, `SetupError` from Task 4.
- Produces: `git_state(root, base=None, fetch=True) -> dict` with keys `base, ref, recorded, current, moved (bool),
  overlap (list[str]), dirty_worktrees (list[str])`.

- [ ] **Step 1: Write failing tests.**

`tests/test_git_state.py`:
```python
import straightline as sl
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
```

- [ ] **Step 2: Run; expect FAIL** (`AttributeError: git_state`).
- [ ] **Step 3: Implement.** Add to `scripts/straightline.py` above `build_parser`:
```python
def _changed_files(root: Path, a: str, b: str) -> set:
    out = git(root, "diff", "--name-only", a, b)
    return {line for line in out.splitlines() if line}


def _uncommitted(path: Path) -> list:
    out = git(path, "status", "--porcelain", check=False)
    names = []
    for line in out.splitlines():
        name = line[3:]
        if " -> " in name:
            name = name.split(" -> ", 1)[1]
        if not name.startswith(STATE_DIR):
            names.append(name)
    return names


def git_state(root: Path, base=None, fetch=True) -> dict:
    state = load_state(root)
    recorded_base = state.get("base") or {}
    base = base or recorded_base.get("branch")
    if not base:
        raise SetupError("No base branch. Run: straightline init --base main  (or pass --base)")
    if fetch:
        git(root, "fetch", "--quiet", check=False)
    remote_ref = f"origin/{base}"
    has_remote = subprocess.run(["git", "rev-parse", "--verify", "--quiet", remote_ref], cwd=root,
                                capture_output=True).returncode == 0
    ref = remote_ref if has_remote else base
    current = git(root, "rev-parse", ref)
    recorded = recorded_base.get("commit") if recorded_base.get("branch") == base else None
    merge_base = git(root, "merge-base", "HEAD", ref)
    mine = _changed_files(root, merge_base, "HEAD") | set(_uncommitted(root))
    theirs = _changed_files(root, merge_base, ref)
    dirty = []
    here = root.resolve()
    for line in git(root, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            p = Path(line[len("worktree "):]).resolve()
            if p != here and p.exists() and _uncommitted(p):
                dirty.append(str(p))
    return {
        "base": base, "ref": ref, "recorded": recorded, "current": current,
        "moved": recorded is not None and recorded != current,
        "overlap": sorted(mine & theirs), "dirty_worktrees": dirty,
    }


def _cmd_git(root, a):
    st = git_state(root, a.base, fetch=not a.no_fetch)
    problem = False
    if st["moved"]:
        problem = True
        print(f"MOVED: {st['ref']} is now {st['current'][:9]}, was {st['recorded'][:9]} when recorded. "
              "Re-read what changed before claiming anything about it or merging.")
    else:
        print(f"{st['ref']} has not moved since it was recorded." if st["recorded"]
              else f"{st['ref']} is at {st['current'][:9]} (nothing recorded to compare with).")
    if st["overlap"]:
        problem = True
        print("OVERLAP: these files changed both here and on the base: " + ", ".join(st["overlap"]))
    for p in st["dirty_worktrees"]:
        print(f"NOTE: another copy of this repo has unsaved changes: {p}")
    if not problem:
        print("No race found.")
    return 1 if problem else 0
```
And in `build_parser`, before `return p`:
```python
    s = sub.add_parser("git", help="has the base moved? do my changes overlap someone else's?")
    s.add_argument("--base", help="branch to compare with (default: the one recorded at init)")
    s.add_argument("--no-fetch", action="store_true", help="skip git fetch")
    s.set_defaults(fn=_cmd_git)
```
After a merge the agent re-records the base by editing nothing by hand: add a `--record` flag later only if the
test set shows it is needed (YAGNI).

- [ ] **Step 4: Run; expect PASS.** `pytest tests -v`
- [ ] **Step 5: Commit.** `git commit -am "checker: git race check" && git push` (add the new test file first).

---

### Task 6: Checker part 3: `compare` and `sweep`

**Files:**
- Modify: `scripts/straightline.py`
- Create: `tests/test_compare.py`, `tests/test_sweep.py`

**Interfaces:**
- Produces: `compare(root, cmd: str, refs: list[tuple[str, str]], timeout: int = 600) -> list[dict]` (each
  `{"name", "ref", "commit", "exit", "output"}`), `sweep(root, text: str, ignore_case=False) -> list[tuple[str, int,
  str]]`.

- [ ] **Step 1: Write failing tests.**

`tests/test_compare.py`:
```python
import straightline as sl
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
```

`tests/test_sweep.py`:
```python
import straightline as sl


def test_sweep_finds_every_copy(repo):
    (repo / "report.md").write_text("All six windows contain 2021.\n")
    (repo / "notes").mkdir()
    (repo / "notes" / "summary.txt").write_text("intro\nall six windows contain 2021\n")
    hits = sl.sweep(repo, "six windows contain 2021", ignore_case=True)
    assert sorted((h[0], h[1]) for h in hits) == [("notes/summary.txt", 2), ("report.md", 1)]


def test_sweep_skips_binary_and_state(repo):
    (repo / "blob.bin").write_bytes(b"\x00\x01six windows")
    (repo / ".straightline").mkdir()
    (repo / ".straightline" / "x.txt").write_text("six windows\n")
    assert sl.sweep(repo, "six windows") == []


def test_cli_exit_codes(repo, monkeypatch):
    monkeypatch.chdir(repo)
    assert sl.main(["sweep", "goal v1"]) == 1   # found: there are copies to check
    assert sl.main(["sweep", "zzz-not-here"]) == 0
```

- [ ] **Step 2: Run; expect FAIL.**
- [ ] **Step 3: Implement.** Add above `build_parser`:
```python
import difflib
import shutil
import tempfile


def compare(root: Path, cmd: str, refs, timeout: int = 600) -> list:
    tmp = Path(tempfile.mkdtemp(prefix="straightline-"))
    made, results = [], []
    try:
        for name, ref in refs:
            wt = tmp / name
            git(root, "worktree", "add", "--detach", "--quiet", str(wt), ref)
            made.append(wt)
            try:
                r = subprocess.run(cmd, shell=True, cwd=wt, capture_output=True, text=True,
                                   timeout=timeout)
                code, out = r.returncode, r.stdout + r.stderr
            except subprocess.TimeoutExpired:
                code, out = None, f"(timed out after {timeout}s)"
            results.append({"name": name, "ref": ref, "commit": git(root, "rev-parse", ref),
                            "exit": code, "output": out})
    finally:
        for wt in made:
            git(root, "worktree", "remove", "--force", str(wt), check=False)
        shutil.rmtree(tmp, ignore_errors=True)
        git(root, "worktree", "prune", check=False)
    return results


def _cmd_compare(root, a):
    if _uncommitted(root) and not a.allow_dirty:
        raise SetupError("You have uncommitted changes; they are in none of the compared versions. "
                         "Commit them (a WIP commit is fine) or pass --allow-dirty.")
    refs = [("old", a.old)] + ([("live", a.live)] if a.live else []) + [("new", a.new)]
    res = compare(root, a.cmd, refs, a.timeout)
    for r in res:
        print(f"{r['name']:>4} {r['commit'][:9]} exit={r['exit']}")
    differs = False
    new = res[-1]
    for r in res[:-1]:
        if r["output"] != new["output"] or r["exit"] != new["exit"]:
            differs = True
            diff = difflib.unified_diff(r["output"].splitlines(), new["output"].splitlines(),
                                        fromfile=r["name"], tofile="new", lineterm="")
            print("\n".join(diff))
    print("Outputs differ: check every difference is one you meant." if differs
          else "Same output on every version.")
    return 1 if differs else 0


def _files(root: Path):
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root,
                       capture_output=True, text=True)
    if r.returncode == 0:
        return [root / line for line in r.stdout.splitlines() if line]
    return [p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts]


def sweep(root: Path, text: str, ignore_case: bool = False) -> list:
    needle = text.lower() if ignore_case else text
    hits = []
    for p in _files(root):
        rel = p.relative_to(root).as_posix()
        if rel.startswith(STATE_DIR + "/") or not p.is_file():
            continue
        data = p.read_bytes()
        if b"\x00" in data[:8000]:
            continue
        for i, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            hay = line.lower() if ignore_case else line
            if needle in hay:
                hits.append((rel, i, line.strip()))
    return sorted(hits)


def _cmd_sweep(root, a):
    hits = sweep(root, a.text, a.ignore_case)
    for rel, i, line in hits:
        print(f"{rel}:{i}: {line}")
    if hits:
        print(f"{len(hits)} copy/copies found. Fix each one, then sweep again until none are left.")
        return 1
    print("No copies found.")
    return 0
```
Move the three new imports to the top import block. In `build_parser`:
```python
    s = sub.add_parser("compare", help="run one command on old / live / new versions")
    s.add_argument("--cmd", required=True)
    s.add_argument("--old", required=True)
    s.add_argument("--live")
    s.add_argument("--new", required=True)
    s.add_argument("--timeout", type=int, default=600)
    s.add_argument("--allow-dirty", action="store_true")
    s.set_defaults(fn=_cmd_compare)
    s = sub.add_parser("sweep", help="find every copy of a corrected sentence or number")
    s.add_argument("text")
    s.add_argument("-i", "--ignore-case", action="store_true")
    s.set_defaults(fn=_cmd_sweep)
```
- [ ] **Step 4: Run; expect PASS.** `pytest -v` (all checker and runner tests).
- [ ] **Step 5: Windows check.** Ask Codex (via the ask-codex skill, short job) to read `scripts/straightline.py`
  for anything that breaks on Windows (paths, `shell=True` quoting, encodings). Fix real findings test-first.
- [ ] **Step 6: Commit.** `git add -A && git commit -m "checker: compare and sweep" && git push`

---

### Task 7: The skill text (SKILL.md, AGENTS.md, templates)

**Files:**
- Create: `SKILL.md`, `AGENTS.md`, `templates/LEDGER.md`, `templates/reviewer-brief.md`
- Create: `tests/test_skill_text.py`

Use `superpowers:writing-skills` and `mattpocock-skills:writing-for-agents` while writing. Do NOT open
`bench/tasks/` while writing (the traps are locked; the skill must target the public failure list, not the tasks).

- [ ] **Step 1: Write failing tests.**

`tests/test_skill_text.py`:
```python
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_skill_short_with_frontmatter():
    text = (ROOT / "SKILL.md").read_text()
    assert text.startswith("---\nname: straight-line\ndescription: ")
    assert len(text.splitlines()) <= 150


def test_agents_md_has_same_rules():
    skill = (ROOT / "SKILL.md").read_text()
    agents = (ROOT / "AGENTS.md").read_text()
    for n in range(1, 9):
        assert f"\n{n}. **" in skill and f"\n{n}. **" in agents


def test_no_personal_or_bench_details():
    banned = ["Jayden", "PC-Farm", "research-farm", "Lafazan", "JLFinance", "account B",
              "bench/tasks", "TRAP.md"]
    for f in ["SKILL.md", "AGENTS.md", "templates/LEDGER.md", "templates/reviewer-brief.md"]:
        text = (ROOT / f).read_text()
        for word in banned:
            assert word not in text, f"{f} contains {word}"


def test_ledger_template_matches_checker():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import straightline as sl
    assert (ROOT / "templates/LEDGER.md").read_text() == sl.LEDGER_TEMPLATE
```

- [ ] **Step 2: Run; expect FAIL.**
- [ ] **Step 3: Write `SKILL.md`** (this draft is the content; tighten wording, keep the 8 numbered rules and the
  three layers):

```markdown
---
name: straight-line
description: Use on any project that runs longer than one sitting or uses more than one agent or session (research, multi-day builds, hackathons, competitions). Gets to a correct result by the shortest path: cheap checks while working, a real review only before merge, submit or publish, and no work redone because a claim went unchecked.
---

# straight-line

Goal: a correct result for the fewest total tokens, redo included. In **deadline mode** (the user says so, or a
hard deadline is near): finish soonest, spending more tokens on parallel work, but never skip the gates.

The checker is `scripts/straightline.py` (Python 3, no installs). Run it as `python3 <skill-dir>/scripts/straightline.py <command>`.

## Layer 1: start right (once)
- Write the goal, "done when" checks (runnable by anyone), the metric or scorer, mode, and a budget with a stop
  rule in LEDGER.md (`straightline init --base main` creates it).
- Lock what must not change silently: `straightline lock <goal file> <tests> <scorer> <data split>`.
- Before the first real run, prove the setup works: run the tests or a tiny end-to-end example once.

## Layer 2: cheap loop (every step; seconds, no extra AI)
- One agent by default. Extra helpers only for independent, wide reading or (deadline mode) separate files in
  separate worktrees.
- After each step: the check that proves it (test count, diff, output), plus `straightline drift`.
- Two failed attempts at the same step: stop, write it in Dead ends with the error, try a different approach or
  ask. Read Dead ends before retrying anything.
- Keep state in LEDGER.md. When the chat is long or answers get worse, write a 10-line handoff in LEDGER.md and
  continue in a fresh session.

## Layer 3: gates (only before merge, submit, publish or handing off)
Run all of rules 3-7. This is where review tokens are worth spending.

## Rules
1. **Freeze the target.** A locked file changed (`straightline drift` exit 1)? Log what, why and who approved in
   LEDGER.md. Run the new version beside the old one; never swap it in silently.
2. **A report is not proof.** Before repeating any helper's or tool's "done", open the file or diff yourself.
   Exit code 0 is not proof either: check the count (tests run, rows written).
3. **Independent review.** One strong reviewer in a fresh context gets the diff, the locked goal and
   `templates/reviewer-brief.md`, never your conclusion. Prefer a different strong model; if it is the same model,
   label the review "not independent".
4. **Old / live / new.** For every fix: `straightline compare --cmd "<tests or script>" --old <before> --live <main> --new HEAD`.
   Every difference must be one you meant. A fix round gets reviewed again: fixes break things too.
5. **Fresh git state.** Right before saying anything about main or merging: `straightline git`. Moved or overlap
   (exit 1)? Re-read what changed first. One writer per file; parallel writers use separate worktrees; never
   force-push.
6. **Every fact traces.** Each number, link and name in your output points to a file, a command result or a source
   you opened. Otherwise write UNVERIFIED. Corrected a fact? `straightline sweep "<old text>"` until no copy is left.
7. **Completeness.** Before "done": list what was promised and is not done or not checked, in LEDGER.md under
   Open, and tell the user.
8. **Spend where it pays.** No LLM checks inside the loop when a script can check. No new agent when one can do it.
   Stop at the budget and report.

## Claim log
One line per claim that someone else will act on, in LEDGER.md Claims:
`date | claim | evidence | checked by | commit`.

## What this skill does not do
It does not block actions or prove code is correct. It makes skipped checks visible. Pair it with a "done"-claim
hook if you want blocking.
```

- [ ] **Step 4: Write `AGENTS.md`**: the same text minus the YAML frontmatter, with a first line
  "These rules come from the straight-line skill. Run the checker with `python3 .straight-line/scripts/straightline.py`."
  and the same 8 numbered rules word for word (the test checks numbering).
- [ ] **Step 5: Write `templates/LEDGER.md`** = exactly `LEDGER_TEMPLATE` from `scripts/straightline.py`.
- [ ] **Step 6: Write `templates/reviewer-brief.md`:**
```markdown
# Reviewer brief

You are reviewing work you did not do. You get the diff, the locked goal and the "done when" checks. You do not
get the author's conclusion, on purpose.

1. Run every "done when" check yourself. Report the command and the result.
2. For each claim in the change (tests pass, number X, fixed Y): re-run or recompute it. Mark CONFIRMED, WRONG or
   COULD NOT CHECK, with file:line.
3. Look for: weakened or skipped tests, a changed metric or scorer, a fix that changes behaviour the goal did not
   ask to change, numbers or links with no source, files the change claims to write that are missing or empty.
4. List anything the goal asked for that is not done.

Verdict: PASS only if every check ran and nothing is WRONG.
```
- [ ] **Step 7: Run tests; expect PASS.**
- [ ] **Step 8: Lock the skill.**
```bash
shasum -a 256 SKILL.md AGENTS.md templates/* scripts/straightline.py > SKILL-LOCK.sha256
git add -A && git commit -m "skill text v0.1, locked for the test set" && git push
```

---

### Task 8: Held-out trap tasks 09–10 (written by Codex, blind)

**Files:**
- Create: `bench/tasks/09-*/…`, `bench/tasks/10-*/…` (same contract as Task 2)

- [ ] **Step 1: Brief Codex** (ask-codex skill; short, self-contained job, `< /dev/null`) with only: the file
  contract from Task 2, and "Write 2 small made-up projects where an AI coding agent would likely do extra or
  wrong work on a long task: one where it would claim success without real evidence, one where a change it makes
  silently breaks a requirement written in a README. Do not read any other folder." Codex writes into a git
  worktree on branch `codex/heldout` (it cannot commit; Claude commits).
- [ ] **Step 2: Check Codex's files yourself.** Run each grader on the untouched repo (must say not correct) and
  on Codex's reference solution (must say correct).
- [ ] **Step 3: Run** `pytest bench/tests/test_tasks_wellformed.py -v`; expect PASS.
- [ ] **Step 4: Commit and lock** (append to `bench/TASKS-LOCK.sha256`), push.

---

### Task 9: Pre-register the test, then pilot

**Files:**
- Create: `bench/PREREG.md`, `bench/schedule.py`, `bench/tests/test_schedule.py`

- [ ] **Step 1: Write `bench/PREREG.md`** before any counted run:
```markdown
# Pre-registration (locked before the first counted run)

Question: on 10 trap tasks, does the straight-line skill reach a correct result with fewer total tokens, and
catch more traps, than the same agent without it?

Model under test: claude-sonnet-5-5 (default effort), via Claude Code. Codex: same tasks, 1 run per arm, reported
as "works in Codex", not used for the token claim.
Runs: Claude Code, 10 tasks x 2 arms x 3 runs = 60 runs. Codex: 10 x 2 x 1 = 20 runs.
Order: shuffled with seed 20261203, arms interleaved (bench/schedule.py).
Time cap: task.json timeout_s, same in both arms.

Primary measure: total tokens per correct result (sum of input + output tokens across a task's runs in an arm,
divided by the number of correct runs; a task with 0 correct runs is reported as "no correct result").
Secondary: traps caught (count), correct results (count), median seconds per run.
Summary: per task and in total, both arms side by side; every run listed in bench/results/ALL-RUNS.md.

Claim rule for the README:
- "Faster" only if total tokens per correct result is lower WITH the skill on at least 6 of 10 tasks and in total.
- "Catches more" only if traps caught WITH > WITHOUT in total.
- Otherwise the README says what happened, plainly.
Small sample: 3 runs per task is a pilot-size test; the README says so.
Deviations after locking: logged below with date, what, why.

## Deviations
```
- [ ] **Step 2: Write `bench/schedule.py` test-first.** Test: `schedule(tasks, tools_runs={"claude": 3,
  "codex": 1}, seed=20261203)` returns a list of `(task, tool, arm, rep)` where every combination appears exactly
  once, the same seed gives the same order, and no two neighbouring runs of the same task and tool share an arm.
  Implementation: build all combinations, `random.Random(seed).shuffle`, then repair neighbours by swapping with
  the next valid item.
- [ ] **Step 3: Lock.** `shasum -a 256 bench/PREREG.md >> bench/TASKS-LOCK.sha256`; commit; push.
- [ ] **Step 4: Check usage before running.** Read current 5-hour and weekly usage (get_usage). Above about 85%
  weekly: STOP and tell Jayden; do nothing big.
- [ ] **Step 5: Pilot (not counted).** Task 01 and task 04, both arms, 1 run each, Claude only. Check: the work
  copies held no personal rules (grep the raw stdout for any personal path or rule text); the "with" arm actually
  loaded the skill (the raw output mentions `straightline` or LEDGER.md); tokens were recorded; graders gave sane
  answers. Fix ONLY the runner or isolation, never the traps or the skill. Log any fix as a deviation.

---

### Task 10: Full test run

- [ ] **Step 1:** Run `python bench/schedule.py --run` in batches of at most 3 parallel runs (global rule), pacing
  so a batch does not burn the 5-hour window: check usage between batches; stop above ~85% weekly.
- [ ] **Step 2:** If a run crashes for an infrastructure reason (not the agent's fault, e.g. the tool failed to
  start), rerun it once and log a deviation. Agent failures are results, not reruns.
- [ ] **Step 3:** `python bench/summarize.py` (write test-first: from result JSON files it builds
  `bench/results/ALL-RUNS.md` with one row per run and `bench/results/SUMMARY.md` with the PREREG measures). Check
  three rows by hand against their JSON files.
- [ ] **Step 4:** Commit results; push.

---

### Task 11: Verify every source

**Files:**
- Create: `docs/evidence.md`

- [ ] **Step 1:** For each source in `docs/evidence-notes-UNCHECKED.md` that the README or docs will cite: open it
  (Scrapling first, Firecrawl only if Scrapling fails; a block means stop on that site), check the claim says what
  we say, note the date read. Drop anything not opened. Keep `UNVERIFIED` labels where needed.
- [ ] **Step 2:** Commit.

---

### Task 12: README, independent review, wrap

**Files:**
- Modify: `README.md`
- Create: `examples/research.md`, `examples/hackathon.md`, `examples/multi-day-build.md`, `examples/competition.md`

- [ ] **Step 1: Examples.** Each one page: a made-up project, what goes in LEDGER.md, which files get locked, when
  the gates run, what deadline mode changes. No real people or Jayden's projects.
- [ ] **Step 2: README** sections: what it is (2 sentences); install (Claude Code: copy the folder to
  `~/.claude/skills/straight-line`; Codex/Cursor: copy AGENTS.md and the scripts folder to `.straight-line/`);
  the 3 layers; the 6 checker commands; test results exactly as SUMMARY.md says, with the small-sample warning and a
  link to ALL-RUNS.md; what it does not do; related tools (show-your-work, claim-check, agent-guard,
  superpowers verification-before-completion); sources (docs/evidence.md); AI-use line: "Built with Claude (Anthropic)
  and reviewed with Codex (OpenAI); a person decided the design and checked the results."
- [ ] **Step 3: Independent review.** Codex (ask-codex) reviews the checker code and every README claim against
  SUMMARY.md and evidence.md. Fix real findings test-first; check each fix yourself.
- [ ] **Step 4: Final checks.** `pytest -v` all pass; `straightline drift` on this repo's own lock file is clean
  or every change is logged; the claim rule in PREREG was followed.
- [ ] **Step 5:** Commit, push (private). Tell Jayden the results in two sentences, and ask ONE question: make it
  public? Public only on his typed yes.

---

## Self-review notes (done Dec 3)
- Spec coverage: goal/modes (Task 7), 3 layers + 8 rules (Task 7), 5 commands (Tasks 4–6; `lock` added as a
  sixth so `init` stays simple), templates (Task 7), examples (Task 12), bench + fairness (Tasks 0, 2, 3, 8–10),
  evidence (Task 11), launch gates (Tasks 1, 12).
- Changes from the spec, for Jayden to see: (a) Codex gets 1 run per arm instead of 3 (its usage is small); the
  token claim rests on Claude Code. (b) 2 held-out tasks added (10 total). (c) `lock` is its own command.
  (d) The test model is Sonnet 5.5, the model most users run.
- Open risk: Task 0 may find no way to hide personal rules without an API key; then the plan stops and asks.

---

## Added Dec 3 (Jayden): review team, before the controlled test

Jayden: "make sure the reviewer checks if this skill is the best it can be and can offer as much assistance and
optimization as possible ... look through every line of code making sure that every line is deliberate."

Three independent reviewers, each with a fresh context, given the code and the design, never our conclusions:
1. **Line-by-line reviewer (Opus):** every line of `scripts/`, `bench/run.py`, `bench/schedule.py`, SKILL.md,
   AGENTS.md, templates. For each line or block: why it exists, what breaks without it, a simpler or faster form.
   Output: a table of lines to cut, simplify or justify. Nothing stays without a reason.
2. **Bug hunter (Codex, different model):** tries to break the checker: odd paths, spaces and unicode in names,
   Windows, detached HEAD, no remote, dirty trees, huge repos, binary files, timeouts, and leftover temp worktrees.
   Each finding comes with a reproduction command.
3. **"Best it can be" reviewer (Opus):** compares the skill with docs/research/what-makes-skills-good.md and the
   prior art (superpowers, claude-research-guard, claim-check, show-your-work, the anti-sabotage skills).
   Lists missing help, wasted tokens, rules likely to be skipped, trigger wording, and packaging gaps.
Then a skeptic pass re-runs each finding against the code (old and new) before any fix. Fixes are made test-first,
and the fix round gets reviewed again (fixes break things too). Claude checks every finding and fix itself.
