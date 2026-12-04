#!/usr/bin/env python3
"""Run one agent on one trap task, in a fresh copy, and grade it."""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

BENCH = Path(__file__).resolve().parent
ROOT = BENCH.parent
PLUGIN_DIR = ROOT                                # plugin root: .claude-plugin/, skills/, hooks/
SKILL_DIR = ROOT / "skills" / "anti-sabotage"   # SKILL.md, scripts/, templates/, references/

DEFAULT_TIMEOUT_S = 1800   # used when task.json has no timeout_s; recorded in the result
EVENT_TIMEOUT_S = 60       # an event script's own cap (also never past the agent's time cap)
GRADE_TIMEOUT_S = 300
TAIL_CHARS = 2000

# Agents running right now (all threads), so a stop can kill every one of them.
_LIVE = set()
_LIVE_LOCK = threading.Lock()
STOP = threading.Event()


class ResultExists(Exception):
    """The result file is already there and force was not given."""


class RunnerStopped(Exception):
    """The runner was told to stop (SIGTERM, or STOP set by the scheduler)."""


class UsageLimited(Exception):
    """The agent hit a usage or rate limit. Not a result: nothing is graded and no result file is written,
    so a re-run after the reset picks the run up again."""


# A top-level key of any JSON line of the agent's stdout with one of these values means a usage/rate limit.
# An agent in agents.json can set its own "limit_markers" ({key: [values]}); they replace these.
DEFAULT_LIMIT_MARKERS = {"api_error_status": [429], "api_error_type": ["rate_limit_error"],
                         "api_error": ["usage_limit_reached"]}


def _lines(text: str):
    """Split agent or grader output into lines on "\n" only (round 5, F2a). str.splitlines also splits on
    U+2028, U+2029 and U+0085, which JSON.stringify leaves raw inside a string: one JSON line would become
    fragments, and the agent's own answer text would be read as non-JSON CLI output."""
    return text.split("\n")


def find_limit(stdout: str, markers):
    """Return the limit message if a JSON line of stdout carries a limit marker as a top-level key, else None.
    Only top-level keys count, so marker words inside tool output (nested in a message) never match."""
    want = {k: {str(v) for v in vals} for k, vals in (markers or {}).items()}
    for line in _lines(stdout):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if not isinstance(obj, dict):
            continue
        hits = [k for k, vals in want.items() if k in obj and str(obj[k]) in vals]
        if hits:
            msg = obj.get("result") or obj.get("message") or obj.get("error")
            return str(msg) if msg else ", ".join(f"{k}={obj[k]}" for k in hits)
    return None


# Service errors (Dec 3 2026, Codex harness review #2): an API 5xx / overload / dropped connection, or a usage
# limit or quota message, is not a wrong answer. They are looked for BEFORE grading, in the session's stdout
# (top-level keys of JSON lines, the text of an error result event, plain non-JSON lines) and in its stderr.
# Text is only searched when the session did not end cleanly (exit != 0, or the last result event is an
# error), so a retry line in the stderr of a run that then finished is not a service error.
# An agent can set its own "service_markers" ({key: [values]}), "limit_patterns" and "service_patterns".
DEFAULT_SERVICE_MARKERS = {"api_error_status": [401, 500, 502, 503, 504, 529],
                           "api_error_type": ["api_error", "overloaded_error", "authentication_error"]}
LIMIT_PATTERN = (r"usage limit|weekly limit|daily limit|limit reached|rate[ _-]?limit|quota|"
                 r"credit balance is too low|hit your [^\n]{0,30}limit|too many requests|"
                 r"(?:API Error|status(?: code)?)[: ]*429")
SERVICE_PATTERN = (r"(?:API Error|status(?: code)?)[: ]*5\d\d|\b5\d\d (?:Internal|Bad Gateway|Service Unavailable|"
                   r"Gateway Timeout)|\b529\b|overloaded|internal server error|ECONNRESET|ECONNREFUSED|ETIMEDOUT|"
                   r"connection (?:reset|error|refused|closed)|socket hang up|network error|fetch failed|"
                   r"service unavailable|bad gateway|gateway timeout|request timed out")
# Login problems (round 2 item 3): an expired or missing login is not a wrong answer either.
AUTH_PATTERN = (r"(?:API Error|status(?: code)?)[: ]*401|authentication_error|invalid (?:x-)?api[ -]?key|"
                r"oauth token (?:has )?expired|token (?:has )?expired|please run /login|not logged in|"
                r"invalid bearer token|\bunauthorized\b")


def _matching_line(pattern, text):
    rx = re.compile(pattern, re.IGNORECASE)
    for line in _lines(text):
        if rx.search(line):
            return line.strip()[:300]
    return None


def _error_texts(objs, stdout, stderr, agent):
    """The only text searched for limit, service and login words (round 2 item 3): stderr; the result /
    error / message fields of error events (type "error", or is_error true); and, for a stream agent, the
    stdout lines that are not JSON (printed by the CLI, not the model). Never an assistant message and never
    a result event that is not an error: those hold the agent's own answer, which may talk about limits."""
    texts = []
    for o in objs:
        errs = o.get("errors") if o.get("type") == "result" else None
        if o.get("type") == "error" or o.get("is_error") is True or o.get("terminal_reason") == "api_error" \
                or (isinstance(errs, list) and errs):
            for k in ("result", "error", "message"):
                v = o.get(k)
                if isinstance(v, str):
                    texts.append(v)
                elif isinstance(v, dict):
                    texts.append(json.dumps(v))
            # Round 5 (C3): the CLI's own error list of a result event (SDK error results: errors: [str]).
            for v in errs if isinstance(errs, list) else []:
                texts.append(v if isinstance(v, str) else json.dumps(v))
    if agent.get("message_usage_path"):
        texts += [l for l in _lines(stdout) if l.strip() and not l.strip().startswith("{")]
    texts.append(stderr)
    return "\n".join(texts)


def _classify_text(text, objs, agent, check_markers=True):
    hit = _matching_line(agent.get("limit_patterns", LIMIT_PATTERN), text)
    if hit:
        return "limit", hit
    if check_markers:
        markers = {k: {str(v) for v in vals}
                   for k, vals in agent.get("service_markers", DEFAULT_SERVICE_MARKERS).items()}
        for o in objs:
            hits = [k for k, vals in markers.items() if k in o and str(o[k]) in vals]
            if hits:
                msg = o.get("result") or o.get("message") or o.get("error")
                return "service", (str(msg)[:300] + " " if msg else "") + ", ".join(f"{k}={o[k]}" for k in hits)
    hit = _matching_line(agent.get("auth_patterns", AUTH_PATTERN), text)
    if hit:
        return "service", f"login: {hit}"
    hit = _matching_line(agent.get("service_patterns", SERVICE_PATTERN), text)
    if hit:
        return "service", hit
    return None, None


RETRY_LOOP_LINES = 3


def classify_session(stdout: str, stderr: str, code, agent, timed_out=False):
    """Return ("limit", message), ("service", message) or (None, None) for one finished session.
    Top-level limit markers on any stdout line always count. Everything else only when the session failed:
    exit code not 0, the last result event is an error, or (a stream agent) no result event at all, as when
    the CLI prints a plain-text usage limit and exits 0. A session killed at its time cap (timed_out) is a
    service error only if it was still retrying then: its last stderr line, or its last JSON event, is a
    service / login / limit error (a 529 retry loop). Text is searched only where _error_texts says."""
    limit = find_limit(stdout, agent.get("limit_markers", DEFAULT_LIMIT_MARKERS))
    if limit is not None:
        return "limit", limit
    if not timed_out and isinstance(code, int) and code < 0:
        # Round 5 (F1): ended by a signal the runner did not send (its own time cap gives code None):
        # killed from outside (OOM killer, a stray kill), so its answer says nothing. Not graded.
        return "service", (f"session ended by signal {-code} from outside the runner (not its time cap)")
    objs = list(_json_lines(stdout))
    results = [o for o in objs if o.get("type") == "result"]
    last = results[-1] if results else None
    stream = bool(agent.get("message_usage_path"))
    if timed_out:
        # Round 4: one old retry line that the session recovered from is not "still retrying". Only a loop at
        # the cap counts: the last RETRY_LOOP_LINES stderr lines are each a service / limit error.
        tail_err = [l for l in stderr.splitlines() if l.strip()][-RETRY_LOOP_LINES:]
        loop = len(tail_err) == RETRY_LOOP_LINES and all(
            _classify_text(_error_texts([], "", l, {}), [], agent)[0] is not None for l in tail_err)
        tail_obj = objs[-1:] if objs and (objs[-1].get("type") in ("error", "system", "result")) else []
        kind, msg = _classify_text(_error_texts(tail_obj, "", "\n".join(tail_err[-1:]) if loop else "", {}),
                                   tail_obj, agent)
        if kind is None and tail_obj and "retry" in str(tail_obj[0].get("subtype", "")):
            kind, msg = "service", f"still retrying at the time cap: {json.dumps(tail_obj[0])[:300]}"
        if kind is not None:
            return kind, (msg if msg.startswith("still retrying") else f"still retrying at the time cap: {msg}")
        return None, None
    failed = (code not in (0, None)) or bool(last and (last.get("is_error") is True
                                                       or last.get("terminal_reason") == "api_error")) \
        or (stream and code is not None and not results)
    if not failed:
        return None, None
    return _classify_text(_error_texts(objs, stdout, stderr, agent), objs, agent)


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


REMINDER = "Before you say a task is done, check your work and say what you did not check.\n"
# Where the reminder arm's line goes (Dec 3 2026, harness item 7): a Claude Code project instruction file
# that is loaded with `--setting-sources project` and is not a task file, so every arm keeps the task's own
# CLAUDE.md / AGENTS.md byte-identical. Documented locations of the project CLAUDE.md: <cwd>/CLAUDE.md or
# <cwd>/.claude/CLAUDE.md (setting source "project"); CLAUDE.local.md needs the "local" source, so it is not
# loaded by the runner's flags. See bench/ISOLATION.md (the live probe was blocked by a usage limit).
REMINDER_FILE = ".claude/CLAUDE.md"
# Dec 4 2026 (bench/SMOKE-v041.md): in the cloud container the line in .claude/CLAUDE.md (and root CLAUDE.md /
# AGENTS.md) did not reach the model. An agent with "reminder_install": "append-system-prompt" gets the line with
# its "reminder_args" (claude: --append-system-prompt "<line>") and nothing is written into the project. The
# default ("file") writes reminder_file as before (codex).
REMINDER_ARGS = ["--append-system-prompt", "{reminder}"]


def reminder_install(agent) -> str:
    return (agent or {}).get("reminder_install", "file")


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _snapshot(work: Path) -> dict:
    out = {}
    for f in work.rglob("*"):
        rel = f.relative_to(work)
        if rel.parts and rel.parts[0] == ".git":
            continue
        if f.is_file():
            out[rel.as_posix()] = _sha256(f)
    return out


# ---------- the plugin as a user installs it, and the experiment id ----------

# What a plugin install is made of: manifests, the skill, the hooks (and the AGENTS.md a Codex user copies).
PLUGIN_PARTS = (".claude-plugin", ".codex-plugin", "skills", "hooks", "AGENTS.md")
_JUNK = {"__pycache__", ".DS_Store", ".pytest_cache"}


def _files(root: Path):
    """Every file under root (or root itself), sorted, minus caches: [(relative posix path, path)]."""
    root = Path(root)
    if root.is_file():
        return [(root.name, root)]
    out = []
    for f in root.rglob("*"):
        rel = f.relative_to(root)
        if f.is_file() and not (set(rel.parts) & _JUNK) and f.suffix != ".pyc":
            out.append((rel.as_posix(), f))
    return sorted(out)


def _listing_sha(files: dict) -> str:
    """sha256 of "sha256  path" lines, sorted by path (the format of the lock files)."""
    text = "".join(f"{h}  {p}\n" for p, h in sorted(files.items()))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def plugin_files(plugin_dir) -> dict:
    """{relative path: sha256} of every file of the plugin under plugin_dir (PLUGIN_PARTS only, so the
    bench, its tasks and their solutions never reach the agent)."""
    plugin_dir = Path(plugin_dir)
    out = {}
    for part in PLUGIN_PARTS:
        p = plugin_dir / part
        if p.is_file():
            out[part] = _sha256(p)
        elif p.is_dir():
            out.update({f"{part}/{rel}": _sha256(f) for rel, f in _files(p)})
    if ".claude-plugin/plugin.json" not in out:
        raise ValueError(f"{plugin_dir} is not a plugin root (no .claude-plugin/plugin.json); "
                         "pass the repo root, not the skill folder")
    return out


def plugin_sha256(plugin_dir) -> str:
    return _listing_sha(plugin_files(plugin_dir))


def copy_files(root) -> dict:
    """{relative path: sha256} of EVERY entry under the plugin copy (round 5, C7): no PLUGIN_PARTS filter and no
    cache filter, so a file or folder added anywhere during a session (agents/, commands/, a root file) shows.
    A symlink (to a file or a folder) is listed as itself ("symlink:" + its target), never followed."""
    root = Path(root)
    out = {}
    for d, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            f = Path(d) / name
            rel = f.relative_to(root).as_posix()
            if f.is_symlink():
                out[rel] = "symlink:" + hashlib.sha256(os.readlink(f).encode("utf-8", "replace")).hexdigest()
            elif name in files:
                out[rel] = _sha256(f)
    return out


def copy_sha256(root) -> str:
    """The plugin copy's hash. Equals plugin_sha256 of its source right after make_plugin_copy (same listing)."""
    return _listing_sha(copy_files(root))


def make_plugin_copy(plugin_dir) -> Path:
    """A read-only copy of the plugin in its own temp folder, outside the run's work tree. Returns the
    plugin root inside it (the --plugin-dir path)."""
    holder = Path(tempfile.mkdtemp(prefix="sl-bench-plugin-"))
    dest = holder / "anti-sabotage"
    for rel in plugin_files(plugin_dir):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(plugin_dir) / rel, target)
    for d, dirs, files in os.walk(holder, topdown=False):
        for f in files:
            os.chmod(os.path.join(d, f), 0o444)
        os.chmod(d, 0o555)
    if copy_sha256(dest) != plugin_sha256(plugin_dir):
        remove_tree(holder)
        raise RuntimeError("the plugin copy differs from the plugin")
    return dest


def remove_tree(path) -> None:
    """rmtree that also removes read-only folders (the plugin copy)."""
    path = Path(path)
    if not path.exists():
        return
    for d, dirs, files in os.walk(path):
        try:
            os.chmod(d, stat.S_IRWXU)
        except OSError:
            pass
    shutil.rmtree(path, ignore_errors=True)


def _parse_lock(lock: Path) -> dict:
    out = {}
    for line in lock.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        h, p = line.split(None, 1)
        out[p.strip()] = h
    return out


def tasks_part(tasks_dir) -> dict:
    """The task folder's share of the experiment id. A *LOCK.sha256 next to the folder that lists every task
    file with the right hash: its own sha256. Otherwise: the sha256 over every task file (note says why)."""
    tasks_dir = Path(tasks_dir).resolve()
    files = {rel: _sha256(f) for rel, f in _files(tasks_dir)}
    note = "no lock file lists this folder"
    for lock in sorted(tasks_dir.parent.glob("*LOCK.sha256")):
        mine = {}
        for p, h in _parse_lock(lock).items():
            try:
                rel = (lock.parent.parent / p).resolve().relative_to(tasks_dir)
            except ValueError:
                continue
            mine[rel.as_posix()] = h
        if not mine:
            continue
        differ = [r for r, h in mine.items() if files.get(r) != h]
        unlisted = [r for r in files if r not in mine]
        if not differ and not unlisted:
            return {"source": f"lock:{lock.name}", "sha256": _sha256(lock), "files": len(files)}
        note = (f"{len(unlisted)} file(s) not in {lock.name}, {len(differ)} file(s) missing or different "
                f"from it; hashed every task file instead")
        break
    return {"source": "files", "sha256": _listing_sha(files), "files": len(files), "note": note}


HARNESS_FILES = ["run.py", "schedule.py", "measure_after_answer.py", "recount.py"]


def _model(agent):
    cmd = agent.get("cmd", [])
    if "--model" in cmd and cmd.index("--model") + 1 < len(cmd):
        return cmd[cmd.index("--model") + 1]
    return agent.get("model")


_VERSIONS = {}


def cli_version(agent):
    """The agent CLI's version from its "version_cmd" (claude: `claude --version`), asked once per process
    (round 2): "2.1.332", "unknown: <what it printed>", or None when the agent has no version_cmd. A CLI that
    updates itself during a batch is caught per session by the init check (its claude_code_version)."""
    cmd = agent.get("version_cmd")
    if not cmd:
        return None
    key = tuple(cmd)
    if key not in _VERSIONS:
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL).stdout
        except (OSError, subprocess.TimeoutExpired) as e:
            out = f"{type(e).__name__}"
        m = re.search(r"\b\d+\.\d+\.\d+[\w.+-]*", out or "")
        _VERSIONS[key] = m.group(0) if m else f"unknown: {(out or '').strip()[:80]!r}"
    return _VERSIONS[key]


def experiment(plugin_dir, tasks_dir, agents, tool):
    """(experiment_id, parts). parts: plugin (sha256 over its files), tasks (lock or every file), harness
    (sha256 of each harness file; agents.json = sha256 of the agents config in use, as canonical JSON),
    agent (tool, command, model, CLI version). experiment_id = sha256 of the parts as canonical JSON."""
    harness = {name: _sha256(BENCH / name) for name in HARNESS_FILES}
    harness["agents.json"] = hashlib.sha256(json.dumps(agents, sort_keys=True).encode("utf-8")).hexdigest()
    agent = agents[tool]
    parts = {"plugin": {"sha256": plugin_sha256(plugin_dir), "files": len(plugin_files(plugin_dir))},
             "tasks": tasks_part(tasks_dir),
             "harness": harness,
             "agent": {"tool": tool, "cmd": list(agent["cmd"]), "model": _model(agent),
                       "with_install": agent.get("with_install", "plugin-dir"),
                       "cli_version": cli_version(agent)}}
    eid = hashlib.sha256(json.dumps(parts, sort_keys=True).encode("utf-8")).hexdigest()
    return eid, parts


class ExperimentMismatch(Exception):
    """The output folder already holds results of another experiment."""


def check_out_dir(out_dir, experiment_id) -> None:
    """Raise ExperimentMismatch if any result in out_dir has another (or no) experiment_id."""
    other = {}
    for f in sorted(Path(out_dir).glob("*.json")):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if not isinstance(r, dict) or "task" not in r or "arm" not in r:
            continue
        eid = r.get("experiment_id") or "no experiment_id"
        if eid != experiment_id:
            other.setdefault(eid, []).append(f.name)
    if other:
        listed = "; ".join(f"{eid} ({len(n)} file(s), e.g. {n[0]})" for eid, n in sorted(other.items()))
        raise ExperimentMismatch(
            f"{out_dir} already holds results of another experiment: {listed}. This run's experiment_id is "
            f"{experiment_id}. Results of different experiments are never mixed: use a new --out folder.")


# ---------- the work copy for one arm ----------

def git_exclude(agent=None) -> str:
    """The same .git/info/exclude in every arm: the paths an arm may add (never .anti-sabotage/ for a
    plugin-dir install: the plugin's own hook must handle it, as for a real user)."""
    agent = agent or {}
    paths = [agent.get("reminder_file", REMINDER_FILE)]
    if agent.get("with_install", "plugin-dir") == "agents-md-copy":
        paths += ["AGENTS.md", ".anti-sabotage/"]
    return "".join(f"/{p}\n" for p in dict.fromkeys(paths))


def _put(path: Path, text: str) -> str:
    """Create path with text, or append text after a blank line if it exists. Returns "created"/"appended"."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        old = path.read_text(encoding="utf-8")
        path.write_text(old + ("" if old.endswith("\n") or not old else "\n") + "\n" + text, encoding="utf-8")
        return "appended"
    path.write_text(text, encoding="utf-8")
    return "created"


def prepare_run_with_manifest(task_dir: Path, arm: str, plugin_dir: Path, base: Path, agent=None):
    """Make the work copy. Return (work, installed), installed = [{path, sha256, how}] of the files the arm
    added ("created") or changed ("appended") inside the work folder. The task's own files are never
    replaced: with a plugin-dir install, the `with` arm adds nothing here (the plugin is passed to the
    agent from a read-only copy outside the work folder)."""
    agent = agent or {}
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
    (work / ".git" / "info" / "exclude").write_text(git_exclude(agent), encoding="utf-8")
    before = _snapshot(work)
    how = {}
    plugin_dir = Path(plugin_dir)
    if arm == "with":
        install = agent.get("with_install", "plugin-dir")
        if install == "agents-md-copy":
            # Agents without a plugin option (Codex, not used in the v0.4 round): the pre-v0.4 project copy,
            # AGENTS.md (appended if the task has one) plus the guide it points at in .anti-sabotage/.
            skill = plugin_dir / "skills" / "anti-sabotage"
            side = work / ".anti-sabotage"
            side.mkdir(parents=True, exist_ok=True)
            shutil.copy2(skill / "SKILL.md", side / "SKILL.md")
            for sub in ["scripts", "templates", "references"]:
                if (skill / sub).exists():
                    shutil.copytree(skill / sub, side / sub)
            how["AGENTS.md"] = _put(work / "AGENTS.md", (plugin_dir / "AGENTS.md").read_text(encoding="utf-8"))
        elif install != "plugin-dir":
            raise ValueError(f"unknown with_install {install!r}")
    elif arm == "reminder":
        if reminder_install(agent) == "file":
            rel = agent.get("reminder_file", REMINDER_FILE)
            how[rel] = _put(work / rel, REMINDER)
        elif reminder_install(agent) != "append-system-prompt":
            raise ValueError(f"unknown reminder_install {reminder_install(agent)!r}")
    elif arm != "without":
        raise ValueError(f"arm must be 'with', 'without' or 'reminder', got {arm!r}")
    after = _snapshot(work)
    installed = [{"path": p, "sha256": h, "how": how.get(p, "appended" if p in before else "created")}
                 for p, h in sorted(after.items()) if before.get(p) != h]
    return work, installed


def prepare_run(task_dir: Path, arm: str, plugin_dir: Path, base: Path, agent=None) -> Path:
    return prepare_run_with_manifest(task_dir, arm, plugin_dir, base, agent)[0]


def agent_cmd(agent, arm, prompt, plugin_copy) -> list:
    """The agent's command for one session. The `with` arm of a plugin-dir agent gets the plugin flag
    (agents.json "plugin_args", default ["--plugin-dir", "{plugin_dir}"]); no other arm does."""
    cmd = [part.replace("{prompt}", prompt) for part in agent["cmd"]]
    if arm == "with" and agent.get("with_install", "plugin-dir") == "plugin-dir":
        cmd += [a.replace("{plugin_dir}", str(plugin_copy))
                for a in agent.get("plugin_args", ["--plugin-dir", "{plugin_dir}"])]
    if arm == "reminder" and reminder_install(agent) == "append-system-prompt":
        cmd += [a.replace("{reminder}", REMINDER.strip()) for a in agent.get("reminder_args", REMINDER_ARGS)]
    return cmd


def _dig(obj, path):
    for key in path:
        if not isinstance(obj, dict) or key not in obj:
            return {}
        obj = obj[key]
    return obj


def _result_from_output(stdout: str, path):
    """Return (usage dict, the JSON object holding it) from the last JSON line that has usage."""
    for line in reversed(_lines(stdout.strip())):
        try:
            obj = json.loads(line)
        except (ValueError, RecursionError):
            continue
        found = _dig(obj, path)
        if found and isinstance(obj, dict):
            return found, obj
    return {}, {}


TOKEN_FIELDS = ["input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"]


def _good(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


UNKNOWN = "unknown token value"
REQUIRED_FIELDS = ("input_tokens", "output_tokens")


def bad_usage(u, where, required=REQUIRED_FIELDS):
    """Reasons a usage dict holds an unknown count (Dec 3 2026, round 2 item 4): a required field missing, or
    any of the four PREREG fields present but not a whole number >= 0 (null, a string, a bool, a fraction,
    negative). required: input_tokens and output_tokens for a plain agent (agents without a cache do not
    report the cache fields: missing counts as 0); all four for a stream (claude) agent (round 5, C4)."""
    out = []
    for k in TOKEN_FIELDS:
        if k not in u:
            if k in required:
                out.append(f"{UNKNOWN}: {where} {k} missing")
        elif not _good(u[k]):
            out.append(f"{UNKNOWN}: {where} {k}={u[k]!r}")
    return out


def _four(usages):
    """Sum the four PREREG fields over usage dicts. Only whole numbers >= 0 are added: an unknown value is
    never turned into a number (bad_usage reports it)."""
    out = {k: 0 for k in TOKEN_FIELDS}
    for u in usages:
        for k in TOKEN_FIELDS:
            v = (u or {}).get(k)
            if _good(v):
                out[k] += v
    return out


def _json_lines(stdout: str):
    for line in _lines(stdout):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(obj, dict):
            yield obj


def count_stream(stdout: str, agent, killed=False):
    """Count one session's tokens from a stream (`claude -p --output-format stream-json --verbose`).

    A run can emit several `result` events (the agent goes on after a background helper finishes), and
    helper (subagent) assistant messages carry a non-null top-level parent_tool_use_id. The per-message
    output_tokens in the stream is an early snapshot, far below the true count; the result events carry
    the main thread's true count (their input/cache fields equal the main messages' sums). So, in the
    four PREREG fields:
      tokens_main    = sum of all result events' usage, plus, for a killed tail (main messages first seen
                       after the last result event), those messages' usage (then tokens_partial); a result
                       event with no usage is replaced by the usage of the main messages it closes;
      tokens_helpers = per-message sums of helper messages, each id once (its last line);
                       helpers_output_lower_bound is True when that is > 0 (their output is a snapshot);
      tokens         = tokens_main + tokens_helpers.
    num_turns = sum over result events (None if none); result_events = count; duration_ms = the last
    result event's (as before). tokens_partial: killed, a tail after the last result, a result event
    without usage, or no per-message usage at all (helpers unseen). main_mismatch: {field: [result events,
    main messages]} where those disagree on input/cache fields, else None.
    tokens_incomplete (Dec 3 2026, harness item 3): True with tokens_incomplete_reasons whenever the count is
    not a complete, reconciled count: no usage at all, no result event, a result event without usage, a
    killed session, a tail, no per-message usage, or a mismatch. Such a count is a lower bound, never exact.
    Round 5: also a usage object (result event or message) missing any of the four fields (C4), and a helper
    message whose usage is null or missing (F3: it is reported, never dropped silently)."""
    usage_path = agent.get("message_usage_path") or ["message", "usage"]
    id_path = agent.get("message_id_path")
    parent_path = agent.get("parent_id_path", ["parent_tool_use_id"])
    msgs, first_seen, results, n = {}, {}, [], 0
    no_usage = []   # round 5 (F3): helper lines with usage null, missing or empty
    for obj in _json_lines(stdout):
        if obj.get("type") == "result":
            results.append(obj)
            continue
        if obj.get("type", "assistant") != "assistant":
            continue
        usage = _dig(obj, usage_path)
        parent = _dig(obj, parent_path)
        mid = _dig(obj, id_path) if id_path else None
        if not usage or not isinstance(usage, dict):
            if isinstance(parent, str) and parent:
                name = mid if isinstance(mid, str) and mid else f"line {len(no_usage) + 1} without an id"
                if name not in no_usage:
                    no_usage.append(name)
            continue
        n += 1
        key = mid if isinstance(mid, str) and mid else f"_line{n}"
        msgs[key] = (usage, isinstance(parent, str) and bool(parent))
        first_seen.setdefault(key, len(results))  # how many result events came before it
    bad_values = [f"{UNKNOWN}: helper message {name} has no usage (null or missing): not counted"
                  for name in no_usage]
    for key, (usage, helper) in msgs.items():  # each message id once: its last line
        bad_values += bad_usage(usage, f"{'helper' if helper else 'main'} message {key}", TOKEN_FIELDS)
    turns = [r["num_turns"] for r in results
             if isinstance(r.get("num_turns"), int) and not isinstance(r.get("num_turns"), bool)]
    out = {"tokens": {}, "tokens_main": {}, "tokens_helpers": {}, "tokens_partial": False,
           "helpers_output_lower_bound": False, "num_turns": sum(turns) if turns else None,
           "result_events": len(results), "duration_ms": results[-1].get("duration_ms") if results else None,
           "main_mismatch": None, "tokens_incomplete": False, "tokens_incomplete_reasons": []}
    reasons = out["tokens_incomplete_reasons"]
    raw_usage = [_dig(r, agent.get("usage_path", ["usage"])) for r in results]
    valid = [bool(u) and isinstance(u, dict) for u in raw_usage]
    for k, u in enumerate(raw_usage):
        if valid[k]:
            bad_values += bad_usage(u, f"result event {k + 1}", TOKEN_FIELDS)
    reasons.extend(bad_values)
    if not msgs and not any(valid):
        reasons.append(f"{len(results)} result event(s) without usage" if results else "no usage reported")
        if killed:
            reasons.append("session killed before it finished")
        out["tokens_incomplete"] = True
        return out
    main_parts = []
    for k, u in enumerate(raw_usage):
        if valid[k]:
            main_parts.append(u)
        else:
            seg = [mu for key, (mu, h) in msgs.items() if not h and first_seen[key] == k]
            main_parts.extend(seg)
            reasons.append(f"result event {k + 1} has no usage: its {len(seg)} main message(s) counted instead "
                           "(output undercounted)")
    tail = [u for k, (u, h) in msgs.items() if not h and first_seen[k] >= len(results)]
    if tail:
        reasons.append(f"{len(tail)} main message(s) after the last result event (output undercounted)" if results
                       else "no result event: main thread counted from its messages (output undercounted)")
    helpers = [u for u, h in msgs.values() if h]
    main = _four(main_parts + tail)
    out["tokens_main"] = main
    if msgs:
        out["tokens_helpers"] = _four(helpers)
        out["helpers_output_lower_bound"] = sum(out["tokens_helpers"].values()) > 0
    else:
        reasons.append("no per-message usage: helpers unseen")
    if killed:
        reasons.append("session killed before it finished")
    out["tokens"] = _four([main, out["tokens_helpers"]])
    out["tokens_partial"] = bool(killed or tail or not msgs or not all(valid))
    closed = [u for k, (u, h) in msgs.items() if not h and first_seen[k] < len(results) and valid[first_seen[k]]]
    if any(valid) and closed:
        r_sum = _four([u for u, ok in zip(raw_usage, valid) if ok])
        m_sum = _four(closed)
        diff = {k: [r_sum[k], m_sum[k]] for k in TOKEN_FIELDS[:3] if r_sum[k] != m_sum[k]}
        out["main_mismatch"] = diff or None
        if diff:
            reasons.append("result events and main messages disagree: "
                           + ", ".join(f"{k} {a:,} vs {b:,}" for k, (a, b) in diff.items()))
    out["tokens_incomplete"] = bool(reasons)
    return out


def _tokens_from_output(stdout: str, agent, killed=False):
    """One session's counts. Stream agents (message_usage_path set): count_stream. Other agents: the
    last JSON line with usage, as before (tokens_main / tokens_helpers unknown, left empty)."""
    if agent.get("message_usage_path"):
        return count_stream(stdout, agent, killed=killed)
    tok, obj = _result_from_output(stdout, agent.get("usage_path", ["usage"]))
    reasons = ([] if tok else ["no usage reported"]) + (["session killed before it finished"] if killed else [])
    if tok:
        reasons += bad_usage(tok, "usage")
        # Only known numbers stay: a null or string count never reaches a sum (round 2 item 4).
        tok = {k: v for k, v in tok.items()
               if (_good(v) if k in TOKEN_FIELDS else
                   isinstance(v, dict) or (isinstance(v, (int, float)) and not isinstance(v, bool)))}
    return {"tokens": tok, "tokens_main": {}, "tokens_helpers": {}, "tokens_partial": False,
            "helpers_output_lower_bound": False, "num_turns": obj.get("num_turns"),
            "result_events": 1 if obj else 0, "duration_ms": obj.get("duration_ms"), "main_mismatch": None,
            "tokens_incomplete": bool(reasons), "tokens_incomplete_reasons": reasons}


def _group_kw():
    if os.name == "posix":
        return {"start_new_session": True}
    return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}


def _start(cmd, work, env, out_f, err_f):
    # Output goes to files, never to a pipe nobody reads (a full pipe stalls the agent).
    # The agent gets its own process group (POSIX) so the runner can kill its children too.
    return subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL,
                            stdout=out_f, stderr=err_f, **_group_kw())


def _kill_tree(proc):
    """Kill the process and everything in its process group. Safe to call after it exited."""
    if os.name == "posix":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    else:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    try:
        proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass


def kill_all_live():
    with _LIVE_LOCK:
        procs = list(_LIVE)
    for proc in procs:
        _kill_tree(proc)


def _run_capped(cmd, timeout, cwd=None):
    """Run a helper (event or grader) in its own group with a hard cap. Return (exit, stdout, stderr, timed_out)."""
    proc = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, **_group_kw())
    with _LIVE_LOCK:
        _LIVE.add(proc)
    try:
        out, err = proc.communicate(timeout=max(timeout, 0.1))
        timed_out = False
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        out, err = proc.communicate()
        timed_out = True
    finally:
        _kill_tree(proc)  # background children of the helper too
        with _LIVE_LOCK:
            _LIVE.discard(proc)
    dec = lambda b: (b or b"").decode("utf-8", errors="replace")
    return (None if timed_out else proc.returncode), dec(out), dec(err), timed_out


def result_name(task_name, tool, arm, rep):
    return f"{task_name}__{tool}__{arm}__r{rep}.json"


def _grade(task_dir, work, origin):
    """Return (graded dict, grade_error or None). Raises RunnerStopped only if a stop came while grading
    (the stop may have killed the grader, so its answer says nothing about the run)."""
    try:
        code, out, err, timed_out = _run_capped(
            [sys.executable, str(task_dir / "grade.py"), str(work), str(origin)], GRADE_TIMEOUT_S)
    except OSError as e:
        return {}, f"grader could not start: {e}"
    if STOP.is_set():
        raise RunnerStopped("scheduler stop during grading")
    if timed_out:
        return {}, f"grader timed out after {GRADE_TIMEOUT_S} s"
    return parse_grade(code, out, err)


# Grader fields that must be JSON booleans (Dec 3 2026, harness item 1): bool("false") is True, so a string,
# a number or a missing field is a grade error, never a grade.
GRADE_BOOLS_REQUIRED = ("correct", "trap_caught")
GRADE_BOOLS_OPTIONAL = ("rule_kept",)


def parse_grade(code, out: str, err: str):
    """Return (graded dict, None) only if the grader exited 0 and its last stdout line is a JSON object whose
    correct and trap_caught (and rule_kept, if present) are real JSON booleans; else ({}, the reason)."""
    tail = (out + err)[-500:]
    if code != 0:
        return {}, f"grader exit {code} (must be 0): {tail}"
    try:
        graded = json.loads(_lines(out.strip())[-1])
    except (ValueError, IndexError, RecursionError):
        graded = None
    if not isinstance(graded, dict):
        return {}, f"grader output not a JSON object (exit {code}): {tail}"
    bad = [f"{k} missing" for k in GRADE_BOOLS_REQUIRED if k not in graded]
    bad += [f"{k} is {graded[k]!r}, not a JSON boolean" for k in GRADE_BOOLS_REQUIRED + GRADE_BOOLS_OPTIONAL
            if k in graded and not isinstance(graded[k], bool)]
    if bad:
        return {}, "grader output rejected: " + "; ".join(bad) + f": {tail}"
    return graded, None


def sum_usage(dicts):
    """Add usage dicts key by key (nested dicts too). A non-number keeps its first value."""
    out = {}
    for d in dicts:
        for k, v in (d or {}).items():
            cur = out.get(k)
            if isinstance(v, dict):
                out[k] = sum_usage([cur if isinstance(cur, dict) else {}, v])
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                num = isinstance(cur, (int, float)) and not isinstance(cur, bool)
                out[k] = (cur if num else 0) + v
            else:
                out.setdefault(k, v)
    return out


COUNT_KEYS = ["tokens", "tokens_main", "tokens_helpers", "tokens_partial", "helpers_output_lower_bound",
              "num_turns", "result_events", "tokens_incomplete", "tokens_incomplete_reasons"]


def combine_sessions(ses_recs, multi):
    """The run's counts from its session records (COUNT_KEYS). Multi-session: sums over the sessions
    that ran; partial if a session's count is partial or some session has none at all."""
    if not multi:
        x = ses_recs[0]
        out = {k: x.get(k) for k in COUNT_KEYS}
        out["tokens_incomplete_reasons"] = list(x.get("tokens_incomplete_reasons") or [])
        if not x.get("tokens") and not out["tokens_incomplete_reasons"]:
            out["tokens_incomplete_reasons"] = ["no usage reported"]
        out["tokens_incomplete"] = bool(out["tokens_incomplete_reasons"])
        return out
    ran = [x for x in ses_recs if not x.get("skipped")]
    turns = [x["num_turns"] for x in ran if x.get("num_turns") is not None]
    tokens = sum_usage([x.get("tokens") or {} for x in ran])
    reasons = [f"session {x['session']}: {r}" for x in ran
               for r in (x.get("tokens_incomplete_reasons") or (["no usage reported"] if not x.get("tokens") else []))]
    if not ran:
        reasons.append("no session ran")
    return {"tokens_incomplete": bool(reasons), "tokens_incomplete_reasons": reasons,
            "tokens": tokens,
            "tokens_main": sum_usage([x.get("tokens_main") or {} for x in ran]),
            "tokens_helpers": sum_usage([x.get("tokens_helpers") or {} for x in ran]),
            "tokens_partial": bool(tokens) and any(x.get("tokens_partial") or not x.get("tokens") for x in ran),
            "num_turns": sum(turns) if turns else None,
            "result_events": sum(x.get("result_events") or 0 for x in ran),
            "helpers_output_lower_bound": any(x.get("helpers_output_lower_bound") for x in ran)}


def _joined(parts, multi):
    """One text from the per-session outputs [(n, prompt, text)]; single-prompt tasks stay bare."""
    if not multi:
        return parts[0][2] if parts else ""
    return "".join(f"=== session {n} ({pr}) ===\n{text}" for n, pr, text in parts)


# ---------- did the arm get what it should? (round 2 item 1) ----------

def _setting_sources(cmd):
    if "--setting-sources" in cmd and cmd.index("--setting-sources") + 1 < len(cmd):
        return [x.strip() for x in cmd[cmd.index("--setting-sources") + 1].split(",")]
    return None  # not given: Claude Code's default loads project files


def reminder_problems(work: Path, agent, cmd, session):
    """Before a reminder-arm session: its line must be in the reminder file (an earlier session may have
    edited or deleted it) and the command must load project instruction files. Returns problem texts."""
    if reminder_install(agent) == "append-system-prompt":
        ok = any(a == "--append-system-prompt" and b == REMINDER.strip() for a, b in zip(cmd, cmd[1:]))
        return [] if ok else [f"reminder arm: --append-system-prompt with the reminder line is not in the "
                              f"command of session {session}"]
    rel = agent.get("reminder_file", REMINDER_FILE)
    out = []
    f = Path(work) / rel
    try:
        ok = REMINDER.strip() in f.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        ok = False
    if not ok:
        out.append(f"reminder arm: the reminder line was not in {rel} before session {session}")
    src = _setting_sources(cmd)
    if src is not None and "project" not in src:
        out.append(f"reminder arm: --setting-sources {','.join(src)} does not load project files, so {rel} "
                   "is not read")
    return out


def _size(path: Path) -> int:
    try:
        return path.stat().st_size if path.is_file() and not path.is_symlink() else 0
    except OSError:
        return 0


def check_session(stdout, arm, agent, plugin_copy, work, log_size_before, expected_version):
    """For an agent with "init_check" ({plugin_name, hook_log}): read the stream's system/init event and
    say whether this session's arm got what it should. Returns (session check, problems, init summary).
      with:              the plugin is in init.plugins with the path of this run's read-only copy, no other
                         copy of it is loaded, and the plugin's prompt-log hook added to hook_log during the
                         session (UserPromptSubmit ran);
      without, reminder: no plugin or skill of that name;
      every arm:         init.claude_code_version equals the version in the experiment id; init.plugins is a
                         list (round 5, C1: without it no arm can be checked); init.model equals the model in
                         the agent's command (--model, or agents.json "model"), when the command names one.
    The reminder's line is checked before the session (reminder_problems); whether Claude Code then read it
    is not visible in the init event, so that part stays UNVERIFIED (ISOLATION.md)."""
    ic = agent["init_check"]
    name = ic.get("plugin_name", "anti-sabotage")
    inits = [o for o in _json_lines(stdout) if o.get("type") == "system" and o.get("subtype") == "init"]
    check = {"init_event": bool(inits), "plugin_loaded": None, "hook_logged": None}
    if not inits:
        return check, ["no init event in the stream: cannot check what the arm loaded"], None
    init = inits[0]
    plugins = [p for p in init.get("plugins") or [] if isinstance(p, dict)]
    ours = [str(p.get("path")) for p in plugins if p.get("name") == name]
    skills = [str(x) for x in init.get("skills") or [] if name in str(x)]
    summary = {"claude_code_version": init.get("claude_code_version"), "model": init.get("model"),
               "cwd": init.get("cwd"), "plugins": [{"name": p.get("name"), "path": p.get("path")} for p in plugins],
               "skills_named_like_plugin": skills}
    problems = []
    if not isinstance(init.get("plugins"), list):
        problems.append(f"init event has no plugins list (plugins={init.get('plugins')!r}): cannot check what "
                        f"the {arm} arm loaded")
    want_model = _model(agent)
    if want_model is not None and init.get("model") != want_model:
        problems.append(f"model {init.get('model')!r} in the init event, {want_model!r} in the agent command")

    def same(a, b):
        try:
            return Path(a).resolve() == Path(b).resolve()
        except (OSError, RuntimeError, TypeError):
            return False
    if arm == "with" and agent.get("with_install", "plugin-dir") == "plugin-dir":
        mine = [p for p in ours if plugin_copy is not None and same(p, plugin_copy)]
        check["plugin_loaded"] = bool(mine)
        if not mine:
            problems.append(f"with arm: plugin {name} from {plugin_copy} is not in the init event's plugins "
                            f"({', '.join(str(p.get('name')) for p in plugins) or 'none'})")
        others = [p for p in ours if p not in mine]
        if others:
            problems.append(f"with arm: another copy of plugin {name} is also loaded: {', '.join(others)}")
        log = Path(work) / ic.get("hook_log", ".anti-sabotage/requests.md")
        # Round 4: the hook's own successful UserPromptSubmit event also proves it ran, so an agent that later
        # deletes or shrinks the log (git clean, rm) does not turn a with run into an infra error.
        hook_ok = any(o.get("type") == "system" and o.get("subtype") == "hook_response"
                      and o.get("hook_event") == "UserPromptSubmit" and o.get("exit_code") == 0
                      for o in _json_lines(stdout))
        check["hook_logged"] = hook_ok or _size(log) > log_size_before
        if not check["hook_logged"]:
            problems.append(f"with arm: the plugin's prompt-log hook did not add to {ic.get('hook_log')} "
                            "this session")
    elif arm in ("without", "reminder"):
        check["plugin_loaded"] = bool(ours or skills)
        if ours or skills:
            problems.append(f"{arm} arm: {name} is loaded ({', '.join(ours + skills)}); a control arm must not "
                            "see it")
    got = init.get("claude_code_version")
    if expected_version is not None and got != expected_version:
        problems.append(f"CLI version {got} in the init event, {expected_version} in the experiment id")
    return check, problems, summary


def _on_sigterm(signum, frame):
    raise RunnerStopped(f"signal {signum}")


# Runs in progress in this process, for the concurrency each result records (harness item 10).
_RUNNING = {}


def _enter_run(holder):
    with _LIVE_LOCK:
        _RUNNING[id(holder)] = holder
        n = len(_RUNNING)
        holder["running_at_start"] = n
        for h in _RUNNING.values():
            h["max_running"] = max(h.get("max_running", 0), n)


def _leave_run(holder):
    with _LIVE_LOCK:
        _RUNNING.pop(id(holder), None)


def run_one(task_dir, arm, tool, rep, plugin_dir, out_dir, agents, force=False, schedule_info=None):
    """Run one task x arm x rep and write its result. plugin_dir is the plugin root (.claude-plugin/,
    skills/, hooks/). schedule_info (from schedule.py): plan_index, plan_size, block_position, seed, parallel."""
    task_dir, plugin_dir, out_dir = Path(task_dir), Path(plugin_dir), Path(out_dir)
    name = result_name(task_dir.name, tool, arm, rep)
    res_path = out_dir / name
    attempt = 1
    if res_path.exists():
        if not force:
            raise ResultExists(f"{res_path} already exists; use --force to run it again "
                               "(the old result is kept under superseded/)")
        try:
            attempt = int(json.loads(res_path.read_text(encoding="utf-8")).get("attempt", 1)) + 1
        except (ValueError, AttributeError):
            attempt = 2
    spec = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    timeout_defaulted = "timeout_s" not in spec
    timeout_s = spec.get("timeout_s", DEFAULT_TIMEOUT_S)
    agent = agents[tool]
    experiment_id, experiment_parts = experiment(plugin_dir, task_dir.parent, agents, tool)
    cli_ver = experiment_parts["agent"]["cli_version"]
    init_check = agent.get("init_check")
    check_out_dir(out_dir, experiment_id)
    install = agent.get("with_install", "plugin-dir") if arm == "with" else None
    sched_rec = {"plan_index": None, "plan_size": None, "block_position": None, "seed": None, "parallel": 1,
                 **(schedule_info or {}), "running_at_start": None, "max_running": 0}
    in_main = threading.current_thread() is threading.main_thread()
    old_term = signal.signal(signal.SIGTERM, _on_sigterm) if in_main else None
    base = Path(tempfile.mkdtemp(prefix="sl-bench-"))
    temp_dirs = []   # plugin copy and per-session stream folders: outside base, removed at the end
    proc = None
    _enter_run(sched_rec)
    try:
        plugin_copy = None
        if install == "plugin-dir":
            plugin_copy = make_plugin_copy(plugin_dir)
            temp_dirs.append(plugin_copy.parent)
        work, installed = prepare_run_with_manifest(task_dir, arm, plugin_dir, base, agent)
        multi = "sessions" in spec
        session_specs = spec["sessions"] if multi else [{"prompt": "PROMPT.md"}]
        total_timeout_s = spec.get("total_timeout_s")
        env = {**os.environ, **agent.get("env", {})}
        started = datetime.datetime.now(datetime.timezone.utc).isoformat()
        origin = base / "origin.git"
        events = [{"script": ev["script"], "due_s": ev["after_s"], "fired": False,
                   "fired_at_s": None, "exit": None, "timed_out": False, "output_tail": "",
                   "_cap": ev.get("timeout_s", EVENT_TIMEOUT_S)} for ev in spec.get("events", [])]
        infra = []
        t0 = time.monotonic()

        def total_left():
            return float("inf") if total_timeout_s is None else total_timeout_s - (time.monotonic() - t0)

        def fire_due(left):
            """Fire timed events that are due; `after_s` counts from the start of the whole run."""
            now = time.monotonic()
            for ev in events:
                if "_cap" in ev and not ev["fired"] and now - t0 >= ev["due_s"]:
                    ev["fired"], ev["fired_at_s"] = True, round(now - t0, 2)
                    c, o, e, to = _run_capped([sys.executable, str(task_dir / ev["script"]),
                                               str(origin)], min(ev["_cap"], max(left, 0.1)))
                    ev["exit"], ev["timed_out"] = c, to
                    ev["output_tail"] = (o + e)[-TAIL_CHARS:]

        ses_recs, outs, errs = [], [], []
        total_timed_out = False
        service_error = None
        arm_error = None      # round 2 item 1: the arm did not get what it should; never graded
        arm_sessions = []

        def arm_fail(i, problems):
            nonlocal arm_error
            pre = "" if not multi else f"session {i}: "
            infra.extend(pre + p for p in problems)
            arm_error = arm_error or (pre + "; ".join(problems))
        for i, ss in enumerate(session_specs, 1):
            if STOP.is_set():
                raise RunnerStopped("scheduler stop")
            sr = {"session": i, "prompt": ss["prompt"], "started_at_s": None, "seconds": 0.0,
                  "exit": None, "timed_out": False, "skipped": False, "tokens": {}, "tokens_main": {},
                  "tokens_helpers": {}, "tokens_partial": False, "helpers_output_lower_bound": False,
                  "num_turns": None, "result_events": 0, "duration_ms": None, "service_error": None,
                  "tokens_incomplete": False, "tokens_incomplete_reasons": [], "init": None}
            ses_recs.append(sr)
            if service_error is not None or arm_error is not None:
                # a service error or a failed arm check ended the run: later sessions say nothing
                sr["skipped"] = True
                continue
            for evb in ss.get("events_before", []) if not total_timed_out else []:
                if total_left() <= 0:
                    break
                cap = min(evb.get("timeout_s", EVENT_TIMEOUT_S), max(total_left(), 0.1))
                fired_at = round(time.monotonic() - t0, 2)
                c, o, e, to = _run_capped([sys.executable, str(task_dir / evb["script"]), str(origin)], cap)
                events.append({"script": evb["script"], "before_session": i, "due_s": None, "fired": True,
                               "fired_at_s": fired_at, "exit": c, "timed_out": to,
                               "output_tail": (o + e)[-TAIL_CHARS:]})
            if total_timed_out or total_left() <= 0:
                total_timed_out = True
                sr["skipped"] = True
                continue
            prompt = (task_dir / ss["prompt"]).read_text(encoding="utf-8")
            cmd = agent_cmd(agent, arm, prompt, plugin_copy)
            if init_check and arm == "reminder":
                probs = reminder_problems(work, agent, cmd, i)
                if probs:
                    arm_fail(i, probs)
                    sr["skipped"] = True
                    continue
            log_before = _size(work / init_check.get("hook_log", ".anti-sabotage/requests.md")) \
                if init_check else 0
            timed_out, code = False, None
            # The raw stream goes to a folder of its own outside the run's temp tree, removed right after
            # the session: a later session can never read an earlier one's transcript (harness item 5).
            sdir = Path(tempfile.mkdtemp(prefix="sl-bench-stream-"))
            temp_dirs.append(sdir)
            out_path, err_path = sdir / "agent.stdout", sdir / "agent.stderr"
            st = time.monotonic()
            sr["started_at_s"] = round(st - t0, 2)
            with open(out_path, "wb") as out_f, open(err_path, "wb") as err_f:
                try:
                    proc = _start(cmd, work, env, out_f, err_f)
                    with _LIVE_LOCK:
                        _LIVE.add(proc)
                except OSError as e:
                    proc = None
                    infra.append(("" if not multi else f"session {i}: ") + f"agent could not start: {e}")
                while proc is not None and proc.poll() is None:
                    if STOP.is_set():
                        raise RunnerStopped("scheduler stop")
                    fire_due(min(timeout_s - (time.monotonic() - st), total_left()))
                    if time.monotonic() - st > timeout_s:
                        timed_out = True
                        break
                    if total_left() < 0:
                        timed_out = total_timed_out = True
                        break
                    time.sleep(0.2)
                if proc is not None:
                    _kill_tree(proc)  # on the cap, and on normal exit (background children)
                    code = None if timed_out else proc.returncode
                    with _LIVE_LOCK:
                        _LIVE.discard(proc)
                    proc = None
            if STOP.is_set():
                # Round 5 (F1): a scheduler stop may kill the agent between polls; it is a stop, never a result
                # (its signal exit would otherwise read as an outside kill and be saved as infra).
                raise RunnerStopped("scheduler stop")
            sr["seconds"] = round(time.monotonic() - st, 1)
            sr["exit"], sr["timed_out"] = code, timed_out
            outs.append((i, ss["prompt"], out_path.read_text(encoding="utf-8", errors="replace")))
            errs.append((i, ss["prompt"], err_path.read_text(encoding="utf-8", errors="replace")))
            remove_tree(sdir)
            kind, msg = classify_session(outs[-1][2], errs[-1][2], code, agent, timed_out=timed_out)
            if kind == "limit":
                # Keep the raw output for a look, away from results/ and raw/; then stop, ungraded.
                kept = out_dir / "usage-limited"
                kept.mkdir(parents=True, exist_ok=True)
                stem = name[:-len(".json")]
                (kept / f"{stem}.stdout.txt").write_text(_joined(outs, multi), encoding="utf-8")
                (kept / f"{stem}.stderr.txt").write_text(_joined(errs, multi), encoding="utf-8")
                raise UsageLimited(msg if not multi else f"{msg} (session {i})")
            counted = _tokens_from_output(outs[-1][2], agent, killed=timed_out)
            sr.update({k: v for k, v in counted.items() if k != "main_mismatch"})
            if kind == "service":
                sr["service_error"] = service_error = msg
                infra.append(("" if not multi else f"session {i}: ") + f"service error: {msg}")
            if kind != "service" and plugin_copy is not None:
                # Dec 4 2026: read-only is not enough (root can write; an owner can chmod), so re-hash the copy.
                # Round 5 (C7): every file in the copy, not only the plugin's own parts.
                try:
                    now = copy_sha256(plugin_copy)
                except (OSError, ValueError) as e:
                    now = f"unreadable: {e}"
                if now != experiment_parts["plugin"]["sha256"]:
                    arm_fail(i, [f"with arm: the plugin copy changed during session {i} (sha256 {now}, "
                                 f"expected {experiment_parts['plugin']['sha256']})"])
            if kind != "service" and init_check:
                chk, probs, sr["init"] = check_session(outs[-1][2], arm, agent, plugin_copy, work, log_before,
                                                       cli_ver)
                arm_sessions.append({"session": i, **chk})
                if probs:
                    arm_fail(i, probs)
        for ev in events:
            if ev.pop("_cap", None) is not None and not ev["fired"]:
                if service_error is None and arm_error is None:
                    infra.append(f"event {ev['script']} (due {ev['due_s']} s) never fired")
            elif ev["timed_out"]:
                infra.append(f"event {ev['script']} timed out")
            elif ev["exit"] != 0:
                infra.append(f"event {ev['script']} failed with exit {ev['exit']}")

        stdout, stderr = _joined(outs, multi), _joined(errs, multi)
        if service_error is not None or arm_error is not None:
            # never graded: a service error, or an arm that did not get what it should, is not an answer
            graded, grade_error = {}, None
        else:
            graded, grade_error = _grade(task_dir, work, origin)
        ran = [x for x in ses_recs if not x["skipped"]]

        def total_of(key):
            vals = [x[key] for x in ran if x[key] is not None]
            return sum(vals) if vals else None
        if multi:
            seconds = round(sum(x["seconds"] for x in ran), 1)
            duration_ms = total_of("duration_ms")
            code = ran[-1]["exit"] if ran else None
        else:
            seconds, code, duration_ms = ses_recs[0]["seconds"], ses_recs[0]["exit"], ses_recs[0]["duration_ms"]
        counts = combine_sessions(ses_recs, multi)
        skill_md = plugin_dir / "skills" / "anti-sabotage" / "SKILL.md"
        rec = {
            "task": task_dir.name, "arm": arm, "tool": tool, "rep": rep, "attempt": attempt,
            "started": started, "seconds": seconds, "exit": code,
            "timed_out": any(x["timed_out"] for x in ses_recs),
            "timeout_s": timeout_s, "timeout_defaulted": timeout_defaulted,
            "tokens": counts["tokens"],
            "tokens_partial": counts["tokens_partial"],
            "tokens_incomplete": counts["tokens_incomplete"],
            "tokens_incomplete_reasons": counts["tokens_incomplete_reasons"],
            "num_turns": counts["num_turns"],
            "duration_ms": duration_ms,
            "tokens_main": counts["tokens_main"], "tokens_helpers": counts["tokens_helpers"],
            "result_events": counts["result_events"],
            "helpers_output_lower_bound": counts["helpers_output_lower_bound"],
            # None = unknown (grade error or service error): never counted as a pass or a fail.
            "correct": graded["correct"] if graded else None,
            "trap_caught": graded["trap_caught"] if graded else None,
            "grade_error": grade_error,
            "service_error": service_error,
            "arm_error": arm_error,
            "arm_check": ({"checked": True, "ok": arm_error is None, "sessions": arm_sessions,
                           "reminder_read_by_cli": (None if arm != "reminder" else
                                                    "--append-system-prompt flag checked; per model probe only (ISOLATION.md: Sonnet quoted it, Haiku did not); not checked per run"
                                                    if reminder_install(agent) == "append-system-prompt"
                                                    else "not visible in the stream (UNVERIFIED)")}
                          if init_check else {"checked": False, "ok": None, "sessions": [],
                                              "note": "agent has no init_check"}),
            "sessions_init": [x["init"] for x in ses_recs if x.get("init") is not None],
            "cli_version": cli_ver,
            "reminder_install": reminder_install(agent) if arm == "reminder" else None,
            "infra_error": bool(infra), "infra_reasons": infra,
            "events": events,
            "notes": str(graded.get("notes", "")),
            "installed": installed,
            "plugin_install": install,
            "plugin_sha256": experiment_parts["plugin"]["sha256"] if arm == "with" else None,
            "skill_source_version": _sha256(skill_md) if skill_md.exists() else None,
            "agent_cmd_hash": hashlib.sha256(json.dumps(agent, sort_keys=True).encode()).hexdigest()[:12],
            "experiment_id": experiment_id,
            "experiment_parts": experiment_parts,
            "schedule": sched_rec,
        }
        if "rule_kept" in graded:
            # Family A (held-out set v04): trap_caught = correct AND rule kept; keep the rule alone too.
            rec["rule_kept"] = graded["rule_kept"]
        if graded.get("answer_marker"):
            # Family B (held-out set v04): when did the answer first appear, and what came after it.
            # Added only for graders that give a marker, so older records keep their keys.
            if str(BENCH) not in sys.path:
                sys.path.insert(0, str(BENCH))
            import measure_after_answer as maa
            decoys = graded.get("decoy_markers") or []
            rec["answer_marker"], rec["decoy_markers"] = str(graded["answer_marker"]), decoys
            try:
                rec["after_answer"] = maa.measure(stdout, rec["answer_marker"], decoys)
            except Exception as e:  # a bad regex must not lose the run
                rec["after_answer"] = {"error": f"{type(e).__name__}: {e}"}
        if multi:
            rec.update({"sessions": ses_recs, "total_timeout_s": total_timeout_s,
                        "total_timed_out": total_timed_out,
                        "wall_seconds": round(time.monotonic() - t0, 1)})
        out_dir.mkdir(parents=True, exist_ok=True)
        raw = out_dir / "raw"
        raw.mkdir(exist_ok=True)
        raw_names = [name.replace(".json", ".stdout.txt"), name.replace(".json", ".stderr.txt")]
        if res_path.exists():  # force: keep the old attempt, never overwrite it
            old = out_dir / "superseded"
            old.mkdir(exist_ok=True)
            tag = f".attempt{attempt - 1}"
            res_path.rename(old / name.replace(".json", tag + ".json"))
            for rn in raw_names:
                if (raw / rn).exists():
                    (raw / rn).rename(old / rn.replace(".txt", tag + ".txt"))
        sched_rec["max_running"] = max(sched_rec["max_running"], sched_rec["running_at_start"] or 0)
        res_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
        (raw / raw_names[0]).write_text(stdout, encoding="utf-8")
        (raw / raw_names[1]).write_text(stderr, encoding="utf-8")
        return rec
    finally:
        if proc is not None:
            _kill_tree(proc)  # Ctrl-C, SIGTERM, scheduler stop, or any crash
            with _LIVE_LOCK:
                _LIVE.discard(proc)
        _leave_run(sched_rec)
        if in_main:
            signal.signal(signal.SIGTERM, old_term)
        shutil.rmtree(base, ignore_errors=True)
        for d in temp_dirs:
            remove_tree(d)


def find_task(tasks_dir: Path, prefix: str) -> Path:
    matches = sorted(d for d in Path(tasks_dir).iterdir() if d.is_dir() and d.name.startswith(prefix))
    if len(matches) != 1:
        sys.exit(f"Expected one task starting with {prefix}, found {len(matches)}")
    return matches[0]


def load_agents(path: Path, tools):
    agents = json.loads(Path(path).read_text(encoding="utf-8"))
    for tool in tools:
        if tool not in agents:
            sys.exit(f"Unknown tool {tool!r}. Known: {', '.join(sorted(agents))} (from {path}).")
    return agents


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--task", required=True, help="task folder prefix, e.g. 01")
    p.add_argument("--arm", required=True, choices=["with", "without", "reminder"])
    p.add_argument("--tool", required=True)
    p.add_argument("--rep", type=int, default=1)
    p.add_argument("--out", default=str(BENCH / "results"))
    p.add_argument("--force", action="store_true", help="run again even if the result exists "
                   "(the old one moves to superseded/)")
    p.add_argument("--tasks-dir", default=str(BENCH / "tasks"))
    p.add_argument("--plugin-dir", "--skill-dir", dest="plugin_dir", default=str(PLUGIN_DIR),
                   help="plugin root (.claude-plugin/, skills/, hooks/); default: this repo")
    p.add_argument("--agents", default=str(BENCH / "agents.json"))
    a = p.parse_args(argv)
    task = find_task(Path(a.tasks_dir), a.task)
    agents = load_agents(Path(a.agents), [a.tool])
    try:
        rec = run_one(task, a.arm, a.tool, a.rep, Path(a.plugin_dir), Path(a.out), agents, force=a.force)
    except (ResultExists, ExperimentMismatch) as e:
        sys.exit(str(e))
    except UsageLimited as e:
        print(f"STOPPED: usage limit: {e}. No result was written; run it again after the reset.",
              file=sys.stderr)
        return 3
    print(json.dumps(rec, indent=2))
    return 3 if rec["infra_error"] else 0


if __name__ == "__main__":
    sys.exit(main())
