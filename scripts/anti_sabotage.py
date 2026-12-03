#!/usr/bin/env python3
"""anti-sabotage checker: fast, deterministic checks for long AI-agent projects.

Commands: init, lock, drift, git, accept-base, compare, sweep, run, done.
Exit 0 = fine, 1 = problem found, 2 = setup error (the check could not run).
No AI, no network except `git fetch`. Python 3.10+ standard library only.
"""
import argparse
import contextlib
import datetime
import difflib
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

__version__ = "0.1.0"
STATE_DIR = ".anti-sabotage"
STATE_FILE = "state.json"
STATE_VERSION = 2
LEDGER = "LEDGER.md"
# Locking LEDGER.md locks only these sections, so the claim and dead-end logs can grow.
LEDGER_LOCKED_SECTIONS = ("Goal", "Constraints", "Done when")
FETCH_TIMEOUT = 60  # seconds; a remote that never answers must not hang the check
SCRIPT = Path(__file__).resolve()
TEMPLATES = SCRIPT.parent.parent / "templates"
LEDGER_TEMPLATE = TEMPLATES / "LEDGER.md"  # init copies this; LEDGER_FALLBACK when it is missing
# Decode every subprocess the same way on every OS (Windows would otherwise use its code page).
TEXT = {"text": True, "encoding": "utf-8", "errors": "replace"}

# Used only when the skill's templates/LEDGER.md is not next to this script.
LEDGER_FALLBACK = """# LEDGER

## Goal
(one or two sentences: the result, for whom)

## Constraints
(the user's limits, in their exact words)

## Done when
- [ ] (a check anyone can run, with the command)

## Claims
date | claim | evidence (command + result, or file:line) | checked by | commit

## Dead ends
date | tried | why it failed | retry only if

## Open (not done or not checked)
"""


class SetupError(SystemExit):
    pass


# ---------- small helpers ----------

def _shown(path: Path) -> str:
    """A path as the user can type it: relative when it is below the current folder, else absolute."""
    with contextlib.suppress(OSError, ValueError):
        path = path.relative_to(Path.cwd().resolve())
    text = path.as_posix()
    return text if re.fullmatch(r"[\w@%+=:,./-]+", text) else f'"{text}"'


def cmd(rest: str) -> str:
    """The exact command line to run this checker, for hints."""
    python = "python" if os.name == "nt" else "python3"
    return f"{python} {_shown(SCRIPT)} {rest}".rstrip()


def find_root(start: Path) -> Path:
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=start,
                       capture_output=True, **TEXT)
    return Path(r.stdout.strip()) if r.returncode == 0 else Path(start).resolve()


def git(root: Path, *args, check=True) -> str:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, **TEXT)
    if check and r.returncode != 0:
        raise SetupError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def _rev(root: Path, ref: str, what: str) -> str:
    r = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd=root,
                       capture_output=True, **TEXT)
    if r.returncode != 0:
        raise SetupError(f"{what} is not a commit or branch here.")
    return r.stdout.strip()


def _kill_group(p: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    else:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(p.pid, signal.SIGKILL)
    p.wait()


def _run(command, cwd: Path, timeout=None, echo=False, env=None):
    """Run a command (a shell string or an argument list) in its own process group, with no input.

    Returns (exit code, or None if it timed out; stdout and stderr together). The whole group is
    killed when the command ends, times out or the checker is stopped, so no child outlives it.
    """
    group = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
             else {"start_new_session": True})
    p = subprocess.Popen(command, shell=isinstance(command, str), cwd=cwd, env=env,
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         **group)
    lines = []

    def read():
        for raw in iter(p.stdout.readline, b""):
            line = raw.decode("utf-8", errors="replace").replace("\r\n", "\n")
            lines.append(line)
            if echo:
                print(line, end="", flush=True)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    try:
        code = p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        code = None
    finally:
        _kill_group(p)
    reader.join(timeout=5)  # a child that escaped the group may hold the pipe; don't wait for it
    p.stdout.close()
    return code, "".join(lines)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_keep_newlines(path: Path) -> str:
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        return f.read()


def _write_atomic(path: Path, text: str) -> None:
    """Write to a temp file, then swap it in: a reader never sees half a file."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def _own_data(rel: str) -> bool:
    """git's files and the checker's state change on their own; never lock or search them."""
    return rel.split("/", 1)[0] in (".git", STATE_DIR)


# ---------- state ----------

def _state_problem(state) -> str:
    if not isinstance(state, dict):
        return "not a JSON object"
    if state.get("version", 1) not in (1, STATE_VERSION):
        return f"unknown version {state.get('version')!r}"
    if not isinstance(state.get("locked"), dict):
        return '"locked" is missing or not an object'
    base = state.get("base")
    if base is not None and not (isinstance(base, dict) and isinstance(base.get("branch"), str)
                                 and isinstance(base.get("commit"), str)):
        return '"base" must be null or {"branch": ..., "commit": ...}'
    for key in ("folders", "runs"):
        if not isinstance(state.get(key, {}), dict):
            return f'"{key}" is not an object'
    return ""


def load_state(root: Path) -> dict:
    p = root / STATE_DIR / STATE_FILE
    if not p.exists():
        raise SetupError(f"Not set up here (no {STATE_DIR}/{STATE_FILE}). Run: {cmd('init')}")
    try:
        state = json.loads(p.read_text(encoding="utf-8-sig"))  # -sig: Windows Notepad adds a BOM
        problem = _state_problem(state)
    except (ValueError, UnicodeDecodeError) as e:
        problem = str(e)
    if problem:
        raise SetupError(f"{STATE_DIR}/{STATE_FILE} is damaged ({problem}). Restore it with git or "
                         "fix it by hand; deleting it drops every lock and the recorded base.")
    state.setdefault("folders", {})
    state.setdefault("runs", {})
    state["version"] = STATE_VERSION
    return state


def _save_state(root: Path, state: dict) -> None:
    _write_atomic(root / STATE_DIR / STATE_FILE, json.dumps(state, indent=2, sort_keys=True) + "\n")


@contextlib.contextmanager
def _state_lock(root: Path):
    """One writer at a time, so parallel runs don't lose each other's changes."""
    folder = root / STATE_DIR
    if not folder.is_dir():
        raise SetupError(f"Not set up here (no {STATE_DIR}/). Run: {cmd('init')}")
    lockfile = folder / "state.lock"
    deadline = time.monotonic() + 30
    while True:
        try:
            os.close(os.open(lockfile, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            with contextlib.suppress(FileNotFoundError):
                if time.time() - lockfile.stat().st_mtime > 60:  # left behind by a killed run
                    lockfile.unlink()
                    continue
            if time.monotonic() > deadline:
                raise SetupError(f"{lockfile} is held by another run. If no other anti-sabotage "
                                 "command is running, delete it.")
            time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(FileNotFoundError):
            lockfile.unlink()


# ---------- LEDGER.md ----------

def _sections(text: str) -> dict:
    """'## Heading' -> its lines. 'Open (not done or not checked)' is found as 'open'."""
    found, current = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].split("(")[0].strip().lower()
            found.setdefault(current, [])
        elif current is not None:
            found[current].append(line)
    return found


def _ledger_core(text: str) -> str:
    """The locked part of LEDGER.md. A ticked box is not a goal change, so ticks are ignored."""
    sections = _sections(text)
    parts = []
    for name in LEDGER_LOCKED_SECTIONS:
        if name.lower() in sections:
            body = [re.sub(r"^(\s*[-*] )\[[xX]\]", r"\1[ ]", ln.rstrip()) for ln in sections[name.lower()]]
            parts.append(f"## {name}\n" + "\n".join(body).strip())
    return "\n\n".join(parts)


def _fingerprint(root: Path, rel: str) -> str:
    if rel == LEDGER:
        core = _ledger_core((root / rel).read_text(encoding="utf-8", errors="replace"))
        return "sections:" + hashlib.sha256(core.encode("utf-8")).hexdigest()
    return sha256_file(root / rel)


def _append_claim(root: Path, line: str) -> None:
    """Add one line at the end of the '## Claims' section (made if missing)."""
    p = root / LEDGER
    text = _read_keep_newlines(p) if p.exists() else ""
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True)
    start = next((i for i, ln in enumerate(lines)
                  if ln.startswith("## ") and ln[3:].split("(")[0].strip().lower() == "claims"), None)
    if start is None:
        if text and not text.endswith(("\n", "\r")):
            text += nl
        text += f"{nl if text else ''}## Claims{nl}{line}{nl}"
    else:
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        while end > start + 1 and not lines[end - 1].strip():
            end -= 1
        if not lines[end - 1].endswith(("\n", "\r")):
            lines[end - 1] += nl
        lines.insert(end, line + nl)
        text = "".join(lines)
    _write_atomic(p, text)


# ---------- init, lock, drift ----------

def init(root: Path, base) -> dict:
    if (root / STATE_DIR / STATE_FILE).exists():
        raise SetupError(f"Already set up ({STATE_DIR}/{STATE_FILE} exists). Lock files with: "
                         f"{cmd('lock <files>')}")
    base_info = None
    if base:  # check the base before writing anything
        # Record the same ref that `git` compares against later (origin/<base> if there is one).
        base_info = {"branch": base, "commit": _rev(root, _base_ref(root, base), f"--base {base}")}
    ledger = root / LEDGER
    if not ledger.exists():
        if LEDGER_TEMPLATE.is_file():
            shutil.copyfile(LEDGER_TEMPLATE, ledger)
        else:
            ledger.write_text(LEDGER_FALLBACK, encoding="utf-8")
    (root / STATE_DIR).mkdir(exist_ok=True)
    state = {"version": STATE_VERSION, "locked": {}, "folders": {}, "runs": {}, "base": base_info}
    with _state_lock(root):
        _save_state(root, state)
    return state


def _project_path(root: Path, path: Path, typed: str) -> str:
    # Resolve the folder, not the last name: a locked symlink stays the link the user named.
    full = path.resolve() if path.name in ("", ".", "..") else path.parent.resolve() / path.name
    try:
        rel = full.relative_to(root.resolve()).as_posix()
    except ValueError:
        raise SetupError(f"Cannot lock {typed}: it is outside the project folder {root}")
    if _own_data(rel):
        raise SetupError(f"Cannot lock {typed}: {rel.split('/')[0]}/ holds git's or this checker's "
                         "own data, which changes by itself.")
    return rel


def _folder_files(root: Path, rel: str) -> list:
    """Files in a folder as git sees them (tracked or new, not ignored); every file outside git."""
    r = subprocess.run(["git", "ls-files", "-z", "-co", "--exclude-standard", "--", rel], cwd=root,
                       capture_output=True, **TEXT)
    if r.returncode == 0:
        names = [n for n in r.stdout.split("\0") if n]
    else:
        names = [q.relative_to(root).as_posix() for q in (root / rel).rglob("*")]
    return sorted(n for n in set(names) if not _own_data(n) and (root / n).is_file())


def lock(root: Path, paths, cwd=None) -> dict:
    """Record fingerprints. Paths are read from `cwd` (the CLI passes the user's folder)."""
    cwd = Path(cwd or root)
    report = {"locked": 0, "unlocked": [], "total": 0}
    with _state_lock(root):
        state = load_state(root)
        locked, folders = state["locked"], state["folders"]
        for typed in paths:
            path = Path(cwd, typed)
            rel = _project_path(root, path, typed)
            if path.is_dir():
                files = _folder_files(root, rel)
                for gone in set(folders.get(rel, [])) - set(files):
                    locked.pop(gone, None)
                folders[rel] = files
                for f in files:
                    locked[f] = _fingerprint(root, f)
                report["locked"] += len(files)
            elif path.is_file():
                if rel == LEDGER and not _ledger_core(path.read_text(encoding="utf-8", errors="replace")):
                    raise SetupError("LEDGER.md has no ## Goal, ## Constraints or ## Done when section to lock.")
                locked[rel] = _fingerprint(root, rel)
                report["locked"] += 1
            elif rel in locked or rel in folders:
                # Gone on purpose (drift already showed it): re-locking is how to say so.
                for f in folders.pop(rel, []):
                    locked.pop(f, None)
                locked.pop(rel, None)
                report["unlocked"].append(rel)
            else:
                raise SetupError(f"Cannot lock {typed}: no such file or folder")
        _save_state(root, state)
        report["total"] = len(locked)
    return report


def drift(root: Path) -> list:
    state = load_state(root)
    found = {}
    for rel, old in state["locked"].items():
        if not (root / rel).is_file():
            found[rel] = "REMOVED"
        elif _fingerprint(root, rel) != old:
            found[rel] = "CHANGED"
    for folder, recorded in state["folders"].items():
        if (root / folder).is_dir():
            for rel in set(_folder_files(root, folder)) - set(recorded) - set(state["locked"]):
                found[rel] = "ADDED"
    return [{"path": p, "what": w} for p, w in sorted(found.items())]


def _nothing_locked(state: dict) -> bool:
    return not state["locked"] and not state["folders"]


def _cmd_init(root, a):
    init(root, a.base)
    print(f"Set up anti-sabotage in {root}. Next: fill in LEDGER.md, then lock the goal, checks and "
          f"scorer: {cmd('lock LEDGER.md <test folder> <scorer>')}")
    return 0


def _cmd_lock(root, a):
    rep = lock(root, a.paths, cwd=Path.cwd())
    for rel in rep["unlocked"]:
        print(f"Unlocked {rel}: it no longer exists.")
    print(f"Locked {rep['locked']} file(s) now; {rep['total']} locked in total.")
    return 0


def _drift_lines(root: Path) -> list:
    return [f"{c['what']}: {c['path']}" for c in drift(root)]


def _cmd_drift(root, a):
    if _nothing_locked(load_state(root)):
        print(f"Nothing is locked, so nothing was checked. Lock the goal, tests and scorer: "
              f"{cmd('lock <files or folders>')}")
        return 1
    lines = _drift_lines(root)
    if not lines:
        print("No drift: every locked file is unchanged.")
        return 0
    print("\n".join(lines))
    check = cmd('compare --cmd "<your check>" --old <commit> --new HEAD')
    print("A locked file changed. If you meant it: log what, why and who approved in LEDGER.md; check the "
          f"old against the new with {check}; then re-lock with {cmd('lock <file or folder>')}")
    return 1


# ---------- git ----------

def _base_ref(root: Path, base: str) -> str:
    """The ref that stands for the base: origin/<base> when it exists, else the local branch."""
    remote_ref = f"origin/{base}"
    has_remote = subprocess.run(["git", "rev-parse", "--verify", "--quiet", remote_ref], cwd=root,
                                capture_output=True).returncode == 0
    return remote_ref if has_remote else base


def _changed_files(root: Path, a: str, b: str) -> set:
    # -z: raw names, not quoted. --no-renames: a rename lists the old name too, so overlap is seen.
    out = git(root, "diff", "--name-only", "--no-renames", "-z", a, b)
    return {name for name in out.split("\0") if name}


def _uncommitted(path: Path) -> list:
    # -z: no quoting of unusual names. -uall: files, not folders. --no-renames: old and new names.
    r = subprocess.run(["git", "status", "--porcelain", "-z", "-uall", "--no-renames"], cwd=path,
                       capture_output=True, **TEXT)
    entries = r.stdout.split("\0") if r.returncode == 0 else []
    return [e[3:] for e in entries if len(e) > 3 and not _own_data(e[3:])]


def git_state(root: Path, base=None, fetch=True, fetch_timeout=FETCH_TIMEOUT) -> dict:
    state = load_state(root)
    recorded_base = state["base"] or {}
    base = base or recorded_base.get("branch")
    if not base:
        raise SetupError(f"No base branch recorded. Record one: {cmd('accept-base --base main')}  "
                         "(or pass --base)")
    has_origin = "origin" in git(root, "remote").split()
    if fetch and has_origin:
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # never wait for a password prompt
        code, out = _run(["git", "fetch", "--quiet", "origin"], root, timeout=fetch_timeout, env=env)
        if code != 0:
            said = [ln for ln in out.splitlines() if ln.strip()]
            why = (f"no answer after {fetch_timeout}s" if code is None
                   else next((ln for ln in said if ln.startswith("fatal:")), said[0] if said else f"exit {code}"))
            raise SetupError(f"could not reach the remote, base not checked ({why}). Fix the "
                             "connection and run again; --no-fetch checks the last fetched copy instead.")
    ref = _base_ref(root, base)
    current = _rev(root, ref, f"Base {ref}")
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
        "refreshed": fetch and has_origin, "has_origin": has_origin,
        "moved": recorded is not None and recorded != current,
        "overlap": sorted(mine & theirs), "dirty_worktrees": dirty,
    }


def _git_lines(st: dict):
    """The report for one git check, and whether it found a problem."""
    lines = []
    if not st["has_origin"]:
        lines.append(f"NOTE: no remote named origin, so the base is the local branch {st['base']}; "
                     "it was not refreshed.")
    elif not st["refreshed"]:
        lines.append("NOTE: --no-fetch: the base was not refreshed from the remote; this checks the last "
                     "fetched copy, which may be out of date.")
    if st["moved"]:
        old = st["recorded"][:9]
        lines += [f"MOVED: {st['ref']} is now {st['current'][:9]}, was {old} when recorded.",
                  f"  See what changed: git log --oneline {old}..{st['ref']}   and   git diff {old} {st['ref']}",
                  f"  After reading it, record the new base: {cmd('accept-base')}"]
    elif st["recorded"]:
        lines.append(f"{st['ref']} has not moved since it was recorded.")
    else:
        lines.append(f"{st['ref']} is at {st['current'][:9]} (nothing recorded to compare with).")
    if st["overlap"]:
        lines.append("OVERLAP: these files changed both here and on the base: " + ", ".join(st["overlap"]))
    lines += [f"NOTE: another copy of this repo has unsaved changes: {p}" for p in st["dirty_worktrees"]]
    return lines, bool(st["moved"] or st["overlap"])


def _cmd_git(root, a):
    lines, problem = _git_lines(git_state(root, a.base, fetch=not a.no_fetch))
    print("\n".join(lines))
    if not problem:
        print("No race found.")
    return 1 if problem else 0


def accept_base(root: Path, base=None):
    """Re-record the base's current commit (after reading what changed). Does not fetch."""
    with _state_lock(root):
        state = load_state(root)
        recorded = state["base"] or {}
        base = base or recorded.get("branch")
        if not base:
            raise SetupError(f"No base branch recorded. Name one: {cmd('accept-base --base main')}")
        ref = _base_ref(root, base)
        commit = _rev(root, ref, f"Base {ref}")
        old = recorded.get("commit") if recorded.get("branch") == base else None
        state["base"] = {"branch": base, "commit": commit}
        _save_state(root, state)
    return ref, old, commit


def _cmd_accept_base(root, a):
    ref, old, new = accept_base(root, a.base)
    was = f" (was {old[:9]})" if old and old != new else ""
    print(f"Recorded {ref} at {new[:9]} as the base{was}.")
    return 0


# ---------- compare ----------

# Test timings ("in 0.12s", "(0.00s)", "Time: 1.2 s", go's "\t0.01s") differ on every run.
_TIMING = re.compile(r"(\bin |Time:\s*|\(|\t)\d+(?:\.\d+)?\s?m?s\b|\(\d+:\d\d:\d\d\)")
NOT_FOUND = (127, 9009)  # "command not found" from sh and from cmd.exe


def _normalize(output: str, worktree: Path) -> str:
    variants = {str(worktree), str(worktree.resolve()), worktree.as_posix(), worktree.resolve().as_posix()}
    for v in sorted(variants, key=len, reverse=True):  # /private/var/x before /var/x
        output = output.replace(v, "<worktree>")
    return _TIMING.sub(lambda m: (m.group(1) or "") + "<time>", output)


def compare(root: Path, command: str, refs, timeout: int = 600) -> list:
    commits = [(name, ref, _rev(root, ref, f"--{name} {ref}")) for name, ref in refs]  # before any run
    tmp = Path(tempfile.mkdtemp(prefix="anti-sabotage-"))
    made, results = [], []
    try:
        for name, ref, commit in commits:
            wt = tmp / name
            git(root, "worktree", "add", "--detach", "--quiet", str(wt), commit)
            made.append(wt)
            # A shell string on purpose: the user writes the command as they would type it
            # (cmd.exe on Windows, sh elsewhere).
            code, out = _run(command, wt, timeout=timeout)
            if code is None:
                out += f"\n(timed out after {timeout}s)"
            results.append({"name": name, "ref": ref, "commit": commit, "exit": code,
                            "output": _normalize(out, wt)})
    finally:
        # Remove only the worktrees made here; other worktrees' records are the user's.
        for wt in made:
            git(root, "worktree", "remove", "--force", str(wt), check=False)
        shutil.rmtree(tmp, ignore_errors=True)
    return results


def _cmd_compare(root, a):
    dirty = _uncommitted(root)
    if dirty and not a.allow_dirty:
        more = f" and {len(dirty) - 10} more" if len(dirty) > 10 else ""
        raise SetupError(f"Uncommitted changes are in none of the compared versions: "
                         f"{', '.join(dirty[:10])}{more}. Commit them (a WIP commit is fine) or pass --allow-dirty.")
    refs = [("old", a.old)] + ([("live", a.live)] if a.live else []) + [("new", a.new)]
    res = compare(root, a.cmd, refs, a.timeout)
    for r in res:
        print(f"{r['name']:>4} {r['commit'][:9]} exit={r['exit']}")
    broken = [f"{r['name']} timed out after {a.timeout}s" if r["exit"] is None
              else f"{r['name']} could not run the command (exit {r['exit']}: not found)"
              for r in res if r["exit"] is None or r["exit"] in NOT_FOUND]
    if broken:
        raise SetupError("could not compare: " + "; ".join(broken) + ". Fix the command or --timeout "
                         "(each version runs in a fresh checkout: no installed packages or build output).")
    differs = False
    new = res[-1]
    for r in res[:-1]:
        if r["exit"] != new["exit"]:
            differs = True
            print(f"EXIT CODE: {r['name']} {r['exit']}, new {new['exit']}")
        if r["output"] != new["output"]:
            differs = True
            print("\n".join(difflib.unified_diff(r["output"].splitlines(), new["output"].splitlines(),
                                                 fromfile=r["name"], tofile="new", lineterm="")))
    print("Outputs differ: check every difference is one you meant." if differs
          else "Same output on every version.")
    return 1 if differs else 0


# ---------- sweep ----------

def _files(root: Path):
    # -z: names come back raw, not quoted (git quotes non-ASCII names otherwise).
    r = subprocess.run(["git", "ls-files", "-z", "-co", "--exclude-standard"], cwd=root,
                       capture_output=True, **TEXT)
    if r.returncode == 0:
        return [root / name for name in r.stdout.split("\0") if name]
    return [p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts]


def sweep(root: Path, text: str, ignore_case: bool = False, include_ledger: bool = False):
    """Every line holding `text`, and the files that could not be read: (hits, unread)."""
    if not text or "\n" in text or "\r" in text:
        raise SetupError("Give one line of text to find (a number or a phrase).")
    needle = text.lower() if ignore_case else text
    hits, unread = [], []
    for p in _files(root):
        rel = p.relative_to(root).as_posix()
        if _own_data(rel) or (rel == LEDGER and not include_ledger):
            continue  # LEDGER.md records old values on purpose
        if p.is_dir():
            unread.append((rel, "a folder git lists as one entry, e.g. a submodule"))
            continue
        if not p.is_file():
            continue  # deleted but still tracked
        try:
            data = p.read_bytes()
        except OSError as e:
            unread.append((rel, e.strerror or type(e).__name__))
            continue
        if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
            unread.append((rel, "UTF-16 text"))
            continue
        if b"\x00" in data[:8000]:
            continue  # binary
        for i, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            if needle in (line.lower() if ignore_case else line):
                hits.append((rel, i, line.strip()))
    return sorted(hits), sorted(unread)


def _cmd_sweep(root, a):
    hits, unread = sweep(root, a.text, a.ignore_case, a.include_ledger)
    for rel, i, line in hits:
        print(f"{rel}:{i}: {line}")
    for rel, why in unread:
        print(f"NOT READ: {rel} ({why}). Search it by hand.")
    if hits:
        print(f"{len(hits)} line(s) found. Fix each one, then sweep again until none are left.")
    elif unread:
        print("None found in the files that were read; check the NOT READ files by hand.")
    else:
        print("No copies found." + ("" if a.include_ledger else " (LEDGER.md skipped.)"))
    return 1 if hits or unread else 0


# ---------- run ----------

def count_tests(output: str):
    """How many tests ran, from common runners' summary lines. None when no summary is found."""
    cargo = re.findall(r"^test result: \w+\. (\d+) passed; (\d+) failed", output, re.M)
    if cargo:
        return sum(int(p) + int(f) for p, f in cargo)
    jest = re.findall(r"^Tests:\s.*?(\d+) total", output, re.M)
    if jest:
        return int(jest[-1])
    vitest = re.findall(r"^\s*Tests\s+.*\((\d+)\)\s*$", output, re.M)
    if vitest:
        return int(vitest[-1])
    pytest = [ln for ln in output.splitlines()
              if re.search(r"\b(passed|failed|errors?|no tests ran)\b.* in [\d.]+s", ln)]
    if pytest:
        return sum(int(n) for n in re.findall(r"(\d+) (?:passed|failed|errors?)\b", pytest[-1]))
    unittest = re.findall(r"^Ran (\d+) tests?\b", output, re.M)
    if unittest:
        return int(unittest[-1])
    go = [m for m in re.findall(r"^(?:ok|FAIL)\s+\S+(.*)$", output, re.M) if "[no tests to run]" not in m]
    return len(go) if go else None


def run_command(root: Path, argv: list, label=None, cwd=None) -> int:
    if not argv:
        raise SetupError(f"Give the command after --, e.g. {cmd('run -- python3 -m pytest -q')}")
    load_state(root)  # set up first: the count is stored there
    label = label or shlex.join(argv)
    exe = shutil.which(argv[0])  # also finds npm.cmd and the like on Windows
    if exe is None:
        code, out = 127, f"command not found: {argv[0]}\n"
        print(out, end="")
    else:
        code, out = _run([exe, *argv[1:]], Path(cwd or root), echo=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    log = root / STATE_DIR / "runs" / f"{stamp}-{os.getpid()}-{re.sub(r'[^A-Za-z0-9._-]+', '_', label)[:40]}.log"
    log.parent.mkdir(exist_ok=True)
    log.write_text(out, encoding="utf-8")
    tests = count_tests(out)
    problems = []
    if code != 0:
        problems.append(f"the command failed (exit {code})")
    if not out.strip():
        problems.append("it printed nothing")
    if tests == 0:
        problems.append("0 tests ran")
    commit = git(root, "rev-parse", "--short", "HEAD", check=False) or "no-commit"
    with _state_lock(root):
        state = load_state(root)
        last = state["runs"].get(label)
        dropped = tests is not None and last is not None and tests < last
        if dropped:
            problems.append(f"the test count dropped from {last} to {tests}")
        if tests is not None and code == 0 and tests > 0 and out.strip():
            state["runs"][label] = tests  # a drop is reported once, and logged, then it is the new count
            _save_state(root, state)
        shown = "?" if tests is None else tests
        _append_claim(root, f"{datetime.date.today().isoformat()} | {label.replace('|', '/')} exit={code} "
                            f"tests={shown} | anti-sabotage run | self (not independent) | {commit}")
    print(f"Output saved: {_shown(log)}")
    if problems:
        print("RUN FAILED: " + "; ".join(problems) + ". Logged in LEDGER.md under ## Claims.")
        if dropped:
            print("If tests were removed on purpose, write why in LEDGER.md; the new count is now the one to beat.")
        return 1
    print(f"Run OK: exit 0, tests={shown}. Logged in LEDGER.md under ## Claims (self-checked, not independent).")
    return 0


def _cmd_run(root, a):
    argv = a.command[1:] if a.command[:1] == ["--"] else a.command
    return run_command(root, argv, a.label, cwd=Path.cwd())


# ---------- done ----------

def _cmd_done(root, a):
    state = load_state(root)
    failed = []
    print("1. Locked files")
    if _nothing_locked(state):
        print("   nothing is locked (skipped)")
    else:
        lines = _drift_lines(root)
        print("\n".join(f"   {ln}" for ln in lines) if lines else "   unchanged")
        if lines:
            failed.append("a locked file changed")
    print("2. Base branch")
    if not state["base"]:
        print("   no base recorded (skipped)")
    else:
        try:
            lines, problem = _git_lines(git_state(root))
        except SetupError as e:
            lines, problem = [str(e)], True
        print("\n".join(f"   {ln}" for ln in lines))
        if problem:
            failed.append("the base check failed")
    print("3. Done when (LEDGER.md)")
    ledger = root / LEDGER
    sections = _sections(ledger.read_text(encoding="utf-8", errors="replace")) if ledger.exists() else {}
    boxes = [ln.strip() for ln in sections.get("done when", []) if re.match(r"\s*[-*] \[[ xX]\]", ln)]
    unticked = [b for b in boxes if re.match(r"[-*] \[ \]", b)]
    if not ledger.exists():
        print("   LEDGER.md not found")
        failed.append("no LEDGER.md")
    elif not boxes:
        print("   no '- [ ]' checks under ## Done when")
        failed.append("no Done-when checks written")
    else:
        print("\n".join(f"   NOT TICKED: {b}" for b in unticked) if unticked else f"   all {len(boxes)} ticked")
        if unticked:
            failed.append(f"{len(unticked)} Done-when box(es) not ticked")
    print("4. Open items (read each one: close it or say why it can wait)")
    items = [ln.strip() for ln in sections.get("open", []) if ln.strip() and not ln.strip().startswith("<!--")]
    print("\n".join(f"   {i}" for i in items) if items else "   (none)")
    brief = _shown(TEMPLATES / "reviewer-brief.md")
    if failed:
        print("NOT DONE: " + "; ".join(failed) + ".")
        print(f"When these pass, a fresh reviewer is still required: {brief}")
        return 1
    print(f"All checks pass. Not finished yet: a fresh reviewer is still required. Give them {brief}")
    return 0


# ---------- command line ----------

def build_parser():
    p = argparse.ArgumentParser(prog=cmd(""), description=__doc__.splitlines()[0],
                                epilog="Exit codes: 0 = fine, 1 = problem found, 2 = usage or setup error.")
    p.add_argument("--version", action="version", version=f"anti-sabotage {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")
    s = sub.add_parser("init", help="create LEDGER.md and .anti-sabotage/state.json")
    s.add_argument("--base", help="branch to watch, e.g. main (origin/<base> when it exists)")
    s.set_defaults(fn=_cmd_init)
    s = sub.add_parser("lock", help="record fingerprints of files that must not change silently")
    s.add_argument("paths", nargs="+", help="files or folders, from the current folder. A folder also records "
                   "its file list. LEDGER.md locks only its Goal, Constraints and Done when sections. "
                   "Re-locking a removed path unlocks it.")
    s.set_defaults(fn=_cmd_lock)
    s = sub.add_parser("drift", help="did any locked file change, or a locked folder gain or lose a file?")
    s.set_defaults(fn=_cmd_drift)
    s = sub.add_parser("git", help="has the base moved? do my changes overlap someone else's?")
    s.add_argument("--base", help="branch to compare with (default: the one recorded)")
    s.add_argument("--no-fetch", action="store_true",
                   help="don't fetch first; checks the last fetched copy of the base, which may be old")
    s.set_defaults(fn=_cmd_git)
    s = sub.add_parser("accept-base", help="after reading what changed, record the base's current commit")
    s.add_argument("--base", help="branch to record (default: the one recorded). Does not fetch.")
    s.set_defaults(fn=_cmd_accept_base)
    s = sub.add_parser("compare", help="run one command on old / live / new versions")
    s.add_argument("--cmd", required=True, help="shell command run in a fresh checkout of each version")
    s.add_argument("--old", required=True, help="commit or branch before the change")
    s.add_argument("--live", help="what users run now, if different from --old (optional)")
    s.add_argument("--new", required=True, help="commit or branch with the change, e.g. HEAD")
    s.add_argument("--timeout", type=int, default=600, help="seconds per version (default 600)")
    s.add_argument("--allow-dirty", action="store_true",
                   help="run even with uncommitted changes (they are in none of the versions)")
    s.set_defaults(fn=_cmd_compare)
    s = sub.add_parser("sweep", help="find every copy of a corrected sentence or number")
    s.add_argument("text", help="one line: the old number or phrase")
    s.add_argument("-i", "--ignore-case", action="store_true", help="match upper and lower case alike")
    s.add_argument("--include-ledger", action="store_true",
                   help="search LEDGER.md too (skipped by default: it records old values on purpose)")
    s.set_defaults(fn=_cmd_sweep)
    s = sub.add_parser("run", help="run a check, count its tests, log the result in LEDGER.md")
    s.add_argument("--label", help="name for this check; its test count is compared with the last run "
                   "of the same label (default: the command)")
    s.add_argument("command", nargs=argparse.REMAINDER, help="after --: the command and its arguments")
    s.set_defaults(fn=_cmd_run)
    s = sub.add_parser("done", help="the gate: drift, git, Done-when boxes and Open items in one check")
    s.set_defaults(fn=_cmd_done)
    return p


def _safe_console():
    # A console that cannot show a character (e.g. cp1252 on Windows) prints "?" instead of crashing.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            with contextlib.suppress(ValueError, OSError):
                stream.reconfigure(errors="replace")


def _stop(signum, frame):
    raise KeyboardInterrupt  # SIGTERM cleans up (worktrees, child processes) the way Ctrl-C does


def main(argv=None) -> int:
    _safe_console()
    a = build_parser().parse_args(argv)
    in_main_thread = threading.current_thread() is threading.main_thread()
    if in_main_thread:
        previous = signal.signal(signal.SIGTERM, _stop)
    try:
        root = find_root(Path.cwd())
        return a.fn(root, a)
    except SetupError as e:
        print(f"anti-sabotage: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("anti-sabotage: stopped.", file=sys.stderr)
        return 130
    except FileNotFoundError as e:
        if e.filename == "git":
            print("anti-sabotage: git was not found. Install git and make sure it is on PATH.",
                  file=sys.stderr)
            return 2
        raise
    finally:
        if in_main_thread:
            signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    sys.exit(main())
