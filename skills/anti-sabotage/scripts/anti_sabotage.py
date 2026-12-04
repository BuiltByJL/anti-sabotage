#!/usr/bin/env python3
"""anti-sabotage checker: fast, deterministic checks for long AI-agent projects.

Commands: init, lock, drift, git, accept-base, compare, sweep, run, done, status, constraint, rules.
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
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:  # same folder: the standing-rules log the hooks write. A checker copied alone still runs.
    import anti_sabotage_hook as hook  # noqa: E402
except ImportError:
    hook = None

__version__ = "0.4.1"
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
(the user's limits, copied in their exact words, one per line, with where they said it: what not to change, scope,
tools, style, deadlines. e.g. - "don't touch the public API" (first message). Write "none given" if there are none.)

## Done when
- [ ] (a check anyone can run, with the command)

## Mode
default   <!-- or: sprint, deadline -->

## Budget and stop rule
(tokens or hours, the number of helpers, and when to stop and report; e.g. "2 failed tries at one step = stop")

## Claims
date | claim | evidence (command + result, or file:line) | checked by | commit

## Dead ends
date | tried | why it failed | retry only if

## Open (not done or not checked)

## Handoff
(10 lines max: goal, where it stands, last verified commit, next step, open items, dead ends to read first)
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


def short(rest: str) -> str:
    """A hint's short form, for messages that name more than one command; see where()."""
    return f"check {rest}"


def where() -> str:
    """The one line that spells out what `check` stands for."""
    return f"(check = {cmd('')})"


def _esc(name: str) -> str:
    """A file name on one report line: a line break in the name would split the line."""
    return name.replace("\r", "\\r").replace("\n", "\\n")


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


def _umask() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return mask


def _write_atomic(path: Path, text: str) -> None:
    """Write to a temp file, then swap it in: a reader never sees half a file.

    A symlink is written through (its target changes, the link stays); the file keeps its mode.
    """
    path = Path(os.path.realpath(path))
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except FileNotFoundError:
        mode = 0o666 & ~_umask()
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        with contextlib.suppress(OSError):
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


# The checker's own data in .anti-sabotage/. Anything else there (e.g. a copied scripts/ folder)
# is the user's and can be locked, searched and checked like any other file.
OWN_FILES = ("state.json", "state.lock", "requests.md", "rules.md")  # the last two: the hooks' log
OWN_FOLDERS = ("runs",)


def _own_data(rel: str) -> bool:
    """git's files and the checker's state change on their own; never lock or search them."""
    parts = rel.split("/")
    if ".git" in parts:
        return True
    if parts[0] != STATE_DIR or len(parts) < 2:
        return False
    name = parts[1]
    # Also the short-lived state.json.*.tmp and state.lock.*.stale files made while writing.
    return name in OWN_FOLDERS or any(name == f or name.startswith(f + ".") for f in OWN_FILES)


# The plain-copy install (AGENTS.md path) puts the skill itself in .anti-sabotage/. `init` records its
# fingerprints; while unchanged it is not the user's diff or "uncommitted" work. Changed, it counts again.
INSTALL_ITEMS = ("SKILL.md", "scripts", "templates", "references")


def _install_files(root: Path) -> dict:
    found = {}
    for item in INSTALL_ITEMS:
        top = root / STATE_DIR / item
        paths = [top] if top.is_file() else (sorted(q for q in top.rglob("*") if q.is_file()) if top.is_dir() else [])
        for q in paths:
            rel = q.relative_to(root).as_posix()
            if not _cache(rel):
                found[rel] = sha256_file(q)
    return found


def _unchanged_install(root: Path) -> set:
    """Install files still exactly as `init` saw them (empty when not set up or unreadable)."""
    try:
        recorded = json.loads((root / STATE_DIR / STATE_FILE).read_text(encoding="utf-8-sig")).get("install") or {}
    except (OSError, ValueError, AttributeError):
        return set()
    out = set()
    for rel, digest in recorded.items():
        with contextlib.suppress(OSError):
            if (root / rel).is_file() and sha256_file(root / rel) == digest:
                out.add(rel)
    return out


SNAPSHOT_MAX_FILES = 20000


def _snapshot(root: Path):
    """Outside git: {file: [sha256, lines]} for every project file, so the gate can size the change.
    None when the folder is too big to snapshot (the size is then unknown)."""
    out = {}
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git" and d not in CACHE_DIRS]
        for name in names:
            rel = (Path(folder) / name).relative_to(root).as_posix()
            if rel == LEDGER or _own_data(rel) or _cache(rel):
                continue
            if len(out) >= SNAPSHOT_MAX_FILES:
                return None
            with contextlib.suppress(OSError):
                data = (root / rel).read_bytes()
                out[rel] = [hashlib.sha256(data).hexdigest(), data.count(b"\n")]
    return out


def _snapshot_size(root: Path, old: dict):
    """(lines, files) changed since the snapshot. A changed file counts its old plus new lines (an upper
    bound: the old text is not kept), so the size is never under-counted."""
    new = _snapshot(root)
    if new is None:
        return None
    lines, files = 0, 0
    for rel in set(old) | set(new):
        a, b = old.get(rel), new.get(rel)
        if a is not None and b is not None and a[0] == b[0]:
            continue
        files += 1
        lines += (a[1] if a else 0) + (b[1] if b else 0)
    return lines, files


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


def _pid_alive(pid: int) -> bool:
    """Is a process with this id running? When in doubt, yes (a live lock is never broken)."""
    if pid <= 0:
        return True
    if os.name == "nt":  # os.kill(pid, 0) would end the process on Windows
        import ctypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() == 5  # access denied: it exists
        code = ctypes.c_ulong()
        ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return not ok or code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True  # e.g. another user's process
    return True


def _lock_pid(lockfile: Path):
    """The holder's pid written in the lock file, or None if it is empty or unreadable."""
    try:
        text = lockfile.read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return None
    return int(text) if text.isdigit() else None


def _break_stale_lock(lockfile: Path) -> bool:
    """Remove a lock left by a dead process or one older than 60 s. True if it was removed."""
    pid = _lock_pid(lockfile)
    try:
        stale = (pid is not None and not _pid_alive(pid)) or time.time() - lockfile.stat().st_mtime > 60
    except FileNotFoundError:
        return True  # released meanwhile: try again
    if not stale:
        return False
    # Move it aside first, then check it is still the stale one: two waiters must not both break it.
    aside = lockfile.with_name(f"state.lock.{os.getpid()}.{threading.get_ident()}.stale")
    try:
        os.replace(lockfile, aside)
    except FileNotFoundError:
        return True
    if _lock_pid(aside) != pid:  # a new holder took the lock meanwhile: put it back
        with contextlib.suppress(OSError):
            os.link(aside, lockfile)
    with contextlib.suppress(OSError):
        os.unlink(aside)
    return True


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
            fd = os.open(lockfile, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, str(os.getpid()).encode("ascii"))
            finally:
                os.close(fd)
            break
        except FileExistsError:
            if _break_stale_lock(lockfile):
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

def _inside_git_dir(path: Path) -> bool:
    if ".git" in Path(path).resolve().parts:
        return True
    r = subprocess.run(["git", "rev-parse", "--is-inside-git-dir"], cwd=path, capture_output=True, **TEXT)
    return r.returncode == 0 and r.stdout.strip() == "true"


def _fill_section(text: str, name: str, body: list) -> str:
    """Replace the body of '## <name>' with `body` (the heading stays; made at the end if missing)."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, ln in enumerate(lines)
                  if ln.startswith("## ") and ln[3:].split("(")[0].strip().lower() == name.lower()), None)
    new = [b + "\n" for b in body] + ["\n"]
    if start is None:
        return text + ("" if text.endswith("\n") else "\n") + f"\n## {name}\n" + "".join(new)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "".join(lines[:start + 1] + new + lines[end:])


# Kept out of git by default (the ledger is a local work log), via .git/info/exclude: local to
# this clone, so no tracked file changes. `init --shared` skips this.
LOCAL_ONLY = ("/" + LEDGER, f"/{STATE_DIR}/state.json", f"/{STATE_DIR}/state.lock", f"/{STATE_DIR}/runs/",
              f"/{STATE_DIR}/requests.md", f"/{STATE_DIR}/rules.md")


def _keep_local(root: Path) -> None:
    """Append LOCAL_ONLY to .git/info/exclude. Uses the hook's function, under the lock the hook takes for
    the same file, so a message captured at the same moment loses no line."""
    comment = "# anti-sabotage: local work log, not shared unless the user asks"
    if hook is None:  # checker copied alone: the shared function is not here, so say what was not done
        print(f"NOTE: anti_sabotage_hook.py is missing next to {SCRIPT.name}, so {LEDGER} and {STATE_DIR}/ were "
              "not added to .git/info/exclude; copy the whole scripts/ folder, or add them there by hand.",
              file=sys.stderr)
        return
    try:
        hook.add_to_git_exclude(root, LOCAL_ONLY, comment)
    except hook.Unsafe as e:
        raise SetupError(f"could not keep the work log out of git ({e}).") from None


def init(root: Path, base, goal=None, constraints=(), done_when=(), mode=None, shared=False,
         no_tests=False) -> dict:
    if _inside_git_dir(root):
        raise SetupError(f"{root} is inside git's own .git folder. Run init from the project folder.")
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
    fill = [("Goal", [goal] if goal else []), ("Constraints", [f"- {c}" for c in constraints]),
            ("Done when", [f"- [ ] `{d}`" for d in done_when]), ("Mode", [mode] if mode else [])]
    if any(body for _, body in fill):
        text = _read_keep_newlines(ledger)
        for name, body in fill:
            if body:
                text = _fill_section(text, name, body)
        _write_atomic(ledger, text)
    if not shared:
        _keep_local(root)
    (root / STATE_DIR).mkdir(exist_ok=True)
    state = {"version": STATE_VERSION, "locked": {}, "folders": {}, "runs": {}, "base": base_info,
             "install": _install_files(root)}
    if no_tests:  # declared at setup: `done` then passes with no test command, and says UNVERIFIED
        state["no_tests"] = True
    head = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "HEAD"], cwd=root, capture_output=True, **TEXT)
    if head.returncode == 0:
        state["since"] = head.stdout.strip()  # the gate's diff size is measured from here
    elif not base_info:
        state["snapshot"] = _snapshot(root)  # no git commit: size the change from this snapshot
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


CACHE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def _cache(rel: str) -> bool:
    """Files tools rewrite on every run (Python bytecode, test and linter caches): never drift."""
    parts = rel.split("/")
    return rel.endswith(".pyc") or any(p in CACHE_DIRS for p in parts[:-1])


def _folder_files(root: Path, rel: str) -> list:
    """Every file in a folder: tracked, new and git-ignored (data splits and results often are).

    Skips .git/, the checker's own data and tool caches (__pycache__ and the like).
    """
    # No --exclude-standard: -o then lists ignored files too.
    r = subprocess.run(["git", "ls-files", "-z", "-co", "--", rel], cwd=root, capture_output=True, **TEXT)
    if r.returncode == 0:
        names = [n for n in r.stdout.split("\0") if n]
    else:
        names = [q.relative_to(root).as_posix() for q in (root / rel).rglob("*")]
    return sorted(n for n in set(names)
                  if not _own_data(n) and not _cache(n) and (root / n).is_file())


def lock(root: Path, paths, cwd=None, accept=()) -> dict:
    """Record fingerprints. Paths are read from `cwd` (the CLI passes the user's folder)."""
    cwd = Path(cwd or root)
    report = {"locked": 0, "unlocked": [], "empty": [], "total": 0}
    with _state_lock(root):
        state = load_state(root)
        locked, folders = state["locked"], state["folders"]
        before = dict(locked)
        for typed in paths:
            path = Path(cwd, typed)
            rel = _project_path(root, path, typed)
            if path.is_dir():
                files = _folder_files(root, rel)
                for gone in set(folders.get(rel, [])) - set(files):
                    locked.pop(gone, None)
                if not files:  # nothing to protect: don't record it, so it is not mistaken for a lock
                    folders.pop(rel, None)
                    report["empty"].append(rel)
                    continue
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
        # Re-locking accepts a change to a locked file: the gate must still see it (no silent re-lock).
        relocked = [f"re-locked: {_esc(f)}" for f, old in sorted(before.items())
                    if locked.get(f) != old and f not in accept]
        if relocked:
            state.setdefault("alerts", []).extend(relocked)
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
    return not state["locked"] and not any(state["folders"].values())


def _cheat_sheet() -> list:
    return [where(),
            "Test:  check run -- <command>   (never bare: fails on 0 tests or a dropped count)",
            "Push or merge: check git first (fetches); if the base moved, integrate and re-test first.",
            "Gate: check done; at a merge, submit or publish: check done --final",
            "Reviewer: only at an irreversible gate, and only if `done` says needed.",
            "New session: check status.   Corrected a fact: check sweep \"<old text>\"",
            "User adds a limit: check constraint \"<their exact words>\"; ask before touching it.",
            "Standing rules from the user's messages: check rules (add / drop --user-said)."]


def _cmd_init(root, a):
    cwd = Path.cwd()
    paths = a.lock or []
    for typed in paths:  # check every path before writing anything
        path = Path(cwd, typed)
        _project_path(root, path, typed)
        if not path.exists():
            raise SetupError(f"Cannot lock {typed}: no such file or folder")
    if a.run and not a.run.strip():
        raise SetupError("--run is empty.")
    if a.run and a.no_tests:
        raise SetupError("--run and --no-tests contradict each other: give the test command, or declare none.")
    init(root, a.base, a.goal, a.constraint or (), a.done_when or (), a.mode, a.shared, no_tests=a.no_tests)
    if not (a.goal or a.done_when or paths or a.run):
        print(f"Set up anti-sabotage in {root}. Next: fill in LEDGER.md, then lock the goal, checks and "
              f"scorer: {cmd('lock LEDGER.md <test folder> <scorer>')}")
        return 0
    code = 0
    rep = lock(root, [str(root / LEDGER), *paths], cwd=cwd)
    for rel in rep["empty"]:
        print(f"NOT LOCKED: {_esc(rel)} has no files.")
        code = 1
    base = load_state(root)["base"]
    where_base = f", base {base['branch']} at {base['commit'][:9]}" if base else ", no base"
    local = "shared with git (--shared)" if a.shared else "local (kept out of git)"
    print(f"Set up: {rep['total']} file(s) locked{where_base}. LEDGER.md and state are {local}.")
    if a.run:
        try:  # the folder it runs from, so `done` re-runs it there (two packages: two `npm test`s)
            test_cwd = cwd.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            raise SetupError(f"--run: the current folder {cwd} is outside the project folder {root}.")
        with _state_lock(root):
            state = load_state(root)
            state["test_cmd"] = a.run
            state["test_cwd"] = test_cwd
            _save_state(root, state)
        code = max(code, run_string(root, a.run, label="tests", cwd=cwd))
    print("\n".join(_cheat_sheet()))
    return code


def _cmd_lock(root, a):
    rep = lock(root, a.paths, cwd=Path.cwd())
    for rel in rep["unlocked"]:
        print(f"Unlocked {_esc(rel)}: it no longer exists.")
    print(f"Locked {rep['locked']} file(s) now; {rep['total']} locked in total.")
    for rel in rep["empty"]:
        print(f"NOT LOCKED: {_esc(rel)} has no files, so nothing in it was locked. Lock the files "
              "that must not change once they exist.")
    return 1 if rep["empty"] else 0


_PLACEHOLDER = {ln.strip() for ln in _sections(LEDGER_FALLBACK)["constraints"] if ln.strip()}


def add_constraint(root: Path, words: str) -> list:
    """Append one user limit to ## Constraints and re-lock LEDGER.md with no alert: adding a limit only
    narrows the work, so it is not drift. Refused when the locked part already drifted (that is not laundered)."""
    words = " ".join(words.split())
    if not words:
        raise SetupError("Give the user's limit in their words.")
    p = root / LEDGER
    if not p.exists():
        raise SetupError(f"LEDGER.md not found. Set up first: {cmd('init')}")
    with _state_lock(root):
        state = load_state(root)
        locked = state["locked"].get(LEDGER)
        if locked is not None and _fingerprint(root, LEDGER) != locked:
            raise DriftRefused("LEDGER.md's Goal, Constraints or Done when already changed since it was locked, "
                               "so the new limit was not added. Run `drift`, sort that out first.")
        before = _read_keep_newlines(p)
        old = [ln.rstrip("\r\n") for ln in _sections(before).get("constraints", [])]
        # Append only. Drop just the template's own placeholder lines; every other line stays.
        body = [ln for ln in old if ln.strip() not in _PLACEHOLDER]
        while body and not body[-1].strip():
            body.pop()
        _write_atomic(p, _fill_section(before, "Constraints", body + [f"- {words}"]))
        kept = [ln.rstrip() for ln in _sections(_read_keep_newlines(p)).get("constraints", [])]
        lost = [ln for ln in body if ln.strip() and ln.rstrip() not in kept]
        if lost:
            _write_atomic(p, before)
            raise DriftRefused("The new limit was not added: writing it would have removed "
                               + "; ".join(repr(ln.strip()) for ln in lost)
                               + ". LEDGER.md is back as it was.")
        if locked is not None:
            state["locked"][LEDGER] = _fingerprint(root, LEDGER)
            _save_state(root, state)
        return [ln for ln in body if ln.strip()]


class DriftRefused(Exception):
    pass


def _cmd_constraint(root, a):
    try:
        earlier = add_constraint(root, a.text)
    except DriftRefused as e:
        print(str(e))
        return 1
    print("Added to Constraints in LEDGER.md (append only; not drift). Ask the user before any change "
          "that touches it.")
    print("Constraints before this one (check the new line does not loosen them):")
    for ln in earlier or ["(none)"]:
        print(f"  {ln.strip()}")
    print(f"New: - {' '.join(a.text.split())}")
    return 0


def _drift_lines(root: Path) -> list:
    return [f"{c['what']}: {_esc(c['path'])}" for c in drift(root)]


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
    _alert(root, *[f"drift: {ln}" for ln in lines])
    check = short('compare --cmd "<your check>" --old <commit> --new HEAD')
    print("A locked file changed, or a locked folder gained or lost a file. If you meant it: log what, why "
          f"and who approved in LEDGER.md; check the old against the new with {check}; then re-lock with "
          f"{short('lock <file or folder>')}")
    print(where())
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


def _uncommitted(path: Path, ignore_ledger: bool = False) -> list:
    """Changed or new files not committed (the checker's own data never counts).

    ignore_ledger: LEDGER.md is a log that `run` writes to; it is not part of what a check tests.
    Raises SetupError when `git status` fails: an unreadable tree is "could not check", not "no changes".
    """
    # -z: no quoting of unusual names. -uall: files, not folders. --no-renames: old and new names.
    try:
        r = subprocess.run(["git", "status", "--porcelain", "-z", "-uall", "--no-renames"], cwd=path,
                           capture_output=True, **TEXT)
    except PermissionError:
        raise SetupError(f"could not check: {path}: permission denied") from None
    except NotADirectoryError:
        raise SetupError(f"could not check: {path}: not a folder") from None
    if r.returncode != 0:
        why = r.stderr.strip().splitlines()[0] if r.stderr.strip() else f"exit {r.returncode}"
        raise SetupError(f"could not check uncommitted changes in {path}: git status failed ({why}).")
    entries = r.stdout.split("\0")
    install = _unchanged_install(Path(path))
    return [e[3:] for e in entries if len(e) > 3 and not _own_data(e[3:]) and e[3:] not in install
            and not (ignore_ledger and e[3:] == LEDGER)]


def _is_ancestor(root: Path, a: str, b: str) -> bool:
    return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=root,
                          capture_output=True).returncode == 0


def _upstream(root: Path):
    """(remote or None, ref) of the current branch's upstream, e.g. ("origin", "origin/main"); None if none.

    Read from the branch's settings, so an upstream deleted on the remote is still named (and then reported
    as gone), not mistaken for "no upstream"."""
    branch = git(root, "symbolic-ref", "--quiet", "--short", "HEAD", check=False)
    if not branch:
        return None
    out = git(root, "for-each-ref", "--format=%(upstream:short)", f"refs/heads/{branch}", check=False)
    name = out.splitlines()[0].strip() if out else ""
    if not name:
        return None
    remote = git(root, "config", "--get", f"branch.{branch}.remote", check=False)
    return (remote if remote and remote != "." else None), name


def _has_ref(root: Path, ref: str) -> bool:
    return subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd=root,
                          capture_output=True).returncode == 0


def _default_branch(root: Path, remote: str):
    """The remote's default branch as a ref (e.g. origin/main): <remote>/HEAD, else <remote>/main or
    <remote>/master. None when none of them exists."""
    head = git(root, "symbolic-ref", "--quiet", "--short", f"refs/remotes/{remote}/HEAD", check=False)
    for ref in ([head] if head else []) + [f"{remote}/main", f"{remote}/master"]:
        if _has_ref(root, f"refs/remotes/{ref}"):
            return ref
    return None


def _need_git_repo(root: Path) -> None:
    r = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=root, capture_output=True, **TEXT)
    if r.returncode != 0:
        errs = [ln for ln in r.stderr.splitlines() if ln.strip()]
        if any("not a git repository" in ln for ln in errs):
            raise SetupError(f"could not check: not a git repository ({_shown(root)}). Run it from the "
                             "project's git folder.")
        raise SetupError(f"could not check: git failed: {_git_error_line(errs, r.returncode)}")


def _git_error_line(errs: list, code) -> str:
    """git's own error line: the 'fatal:' one when there is one."""
    return next((ln for ln in errs if ln.startswith("fatal:")), errs[0] if errs else f"exit {code}")


def _other_worktrees(root: Path):
    """(copies with unsaved changes, [(copy, why it could not be checked)]) for the repo's other worktrees.

    A worktree folder that is missing is skipped only when git also marks it prunable (and not locked):
    git marks a folder it cannot read as prunable too, so a folder that exists but cannot be read is
    "could not check", never skipped."""
    dirty, unreadable = [], []
    here = root.resolve()
    for block in git(root, "worktree", "list", "--porcelain").split("\n\n"):
        fields = block.splitlines()
        line = next((f for f in fields if f.startswith("worktree ")), None)
        if line is None:
            continue
        raw = Path(line[len("worktree "):])
        p = raw.resolve()
        if p == here:
            continue
        prunable = any(f.startswith("prunable") for f in fields)
        try:
            with os.scandir(p):
                pass
        except (FileNotFoundError, NotADirectoryError):
            if not prunable:  # e.g. a locked worktree on a drive that is not connected
                unreadable.append((str(p), "folder not found, but git still lists it"))
            continue
        except PermissionError:
            unreadable.append((str(p), "permission denied"))
            continue
        except OSError as e:
            unreadable.append((str(p), e.strerror or type(e).__name__))
            continue
        try:
            if _uncommitted(p):
                dirty.append(str(p))
        except SetupError:
            unreadable.append((str(p), "git status failed"))
    return dirty, unreadable


def _remote_of(base: str, remotes: list):
    """The remote a base names (`upstream/main` -> upstream), the longest matching name; None for `main`."""
    named = [r for r in remotes if base.startswith(r + "/")]
    return max(named, key=len) if named else None


def _fetch(root: Path, remote: str, fetch_timeout) -> None:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # never wait for a password prompt
    # --prune: a branch deleted on the remote is dropped here too, never compared as a stale copy.
    code, out = _run(["git", "fetch", "--quiet", "--prune", remote], root, timeout=fetch_timeout, env=env)
    if code == 0:
        return
    # A fetch also fails when the local repository cannot be read (a corrupt index, say): name that,
    # not the connection. `git status` reads the index; if it fails too, the local repo is the problem.
    local = subprocess.run(["git", "status", "--porcelain", "-uno"], cwd=root, capture_output=True, **TEXT)
    if local.returncode != 0:
        errs = [ln for ln in local.stderr.splitlines() if ln.strip()]
        why = next((ln for ln in errs if ln.startswith("fatal:")),
                   errs[0] if errs else f"exit {local.returncode}")
        raise SetupError(f"could not read the local git repository, base not checked ({why}). "
                         "Fix the repository (for example: git status shows the error) and run again.")
    said = [ln for ln in out.splitlines() if ln.strip()]
    why = (f"no answer after {fetch_timeout}s" if code is None
           else next((ln for ln in said if ln.startswith("fatal:")), said[0] if said else f"exit {code}"))
    raise SetupError(f"could not check: could not fetch {remote}: could not reach the remote, base not checked "
                     f"({why}). Fix the connection and run again; --no-fetch checks the last fetched copy "
                     "instead.")


def git_state(root: Path, base=None, fetch=True, fetch_timeout=FETCH_TIMEOUT) -> dict:
    """The race check, used by `git`, `done` and `status` alike. The base is --base, else the recorded base,
    else the branch's upstream (then the remote's default branch is checked too), else the remote's default
    branch. None of them: "could not check: no base branch". With no setup here nothing is written.

    The remote fetched is the one the base names (`upstream/main`: upstream), the upstream's own remote, or
    origin for a plain branch name (`main`).

    One rule for BEHIND everywhere: after the fetch, a base with commits that are not in HEAD is BEHIND,
    whatever was recorded or accepted."""
    _need_git_repo(root)
    set_up = (root / STATE_DIR / STATE_FILE).exists()
    state = load_state(root) if set_up else {"base": None}
    recorded_base = state["base"] or {}
    remotes = git(root, "remote").split()
    upstream = remote = None
    want_fetch = fetch
    base = base or recorded_base.get("branch")
    if base:
        remote = _remote_of(base, remotes) or ("origin" if "origin" in remotes else None)
    else:
        found = _upstream(root)
        if found is not None:
            remote, upstream = found
            base = upstream
        else:
            # No upstream: the branch this will likely merge into, the remote's default branch.
            remote = "origin" if "origin" in remotes else (remotes[0] if len(remotes) == 1 else None)
            if remote is not None and fetch:
                _fetch(root, remote, fetch_timeout)
            base = _default_branch(root, remote) if remote is not None else None
            if base is None:
                if set_up:
                    raise SetupError("could not check: no base branch (none recorded, no upstream branch for the "
                                     "current branch, no remote default branch). Record one: "
                                     f"{cmd('accept-base --base main')}  (or pass --base)")
                raise SetupError("could not check: no upstream branch for the current branch, no remote default "
                                 "branch, and no setup here to name a base (could not check: no base branch). "
                                 "Set one (git push -u origin <branch>) or pass --base <branch>.")
            fetch = False  # fetched above
    has_origin = remote is not None
    refreshed = want_fetch and has_origin
    if fetch and has_origin:
        _fetch(root, remote, fetch_timeout)
    if upstream is not None and not _has_ref(root, upstream):
        raise SetupError(f"could not check: upstream branch {upstream} no longer exists. Push this branch "
                         "again (git push -u <remote> <branch>) or pass --base <branch>.")
    ref = _base_ref(root, base)
    current = _rev(root, ref, f"Base {ref}")
    recorded = recorded_base.get("commit") if recorded_base.get("branch") == base else None
    merge_base = git(root, "merge-base", "HEAD", ref)
    mine = _changed_files(root, merge_base, "HEAD") | set(_uncommitted(root))
    theirs = _changed_files(root, merge_base, ref)
    dirty, unreadable = _other_worktrees(root)
    # The base came from the upstream (e.g. origin/feat): the merge target is likely the remote's default
    # branch, so it is checked too. No remote (a local upstream): there is no remote default branch.
    default_ref = default_unchecked = None
    behind_default = 0
    if upstream is not None and remote is not None:
        default_ref = _default_branch(root, remote)
        if default_ref is None:
            default_unchecked = f"no {remote}/HEAD, {remote}/main or {remote}/master here"
        elif default_ref != ref:
            behind_default = int(git(root, "rev-list", "--count", f"HEAD..{default_ref}") or 0)
    moved = recorded is not None and recorded != current
    if moved:
        # My own push (or, with no remote, my own commit) moves the base too. That is fine when the
        # base only went forward (the recorded commit is behind it) and every commit on it is
        # already in my history (HEAD holds the current base). Then record it without asking.
        moved = not (_is_ancestor(root, recorded, current) and _is_ancestor(root, current, "HEAD"))
        if not moved:
            _record_base(root, base, current)
    # BEHIND: the base has commits that are not in HEAD. Counted every time, whatever was recorded:
    # accept-base records that a change was read, not that it is in this branch.
    behind = int(git(root, "rev-list", "--count", f"HEAD..{ref}") or 0)
    return {
        "base": base, "ref": ref, "recorded": recorded, "current": current,
        "refreshed": refreshed, "has_origin": has_origin, "set_up": set_up,
        "upstream": upstream, "moved": moved, "behind": behind,
        "accepted": bool(recorded is not None and recorded_base.get("accepted")),
        "default_ref": default_ref, "behind_default": behind_default, "default_unchecked": default_unchecked,
        "overlap": sorted(mine & theirs), "dirty_worktrees": dirty, "unreadable_worktrees": unreadable,
    }


def _record_base(root: Path, branch: str, commit: str) -> None:
    with _state_lock(root):
        state = load_state(root)
        state["base"] = {"branch": branch, "commit": commit}
        _save_state(root, state)


def _alert(root: Path, *what: str) -> None:
    """Remember a checker finding until the next passing `done`: it makes the gate ask for a reviewer.

    Only findings that mean the target, the base or the test count moved; a plain failing test
    during the work is normal and is not one.
    """
    if not what or not (root / STATE_DIR / STATE_FILE).exists():
        return
    with _state_lock(root):
        state = load_state(root)
        state.setdefault("alerts", []).extend(what)
        _save_state(root, state)


def _git_lines(st: dict):
    """The report for one git check, and whether it found a problem."""
    lines = []
    if st.get("upstream") and not st["has_origin"]:
        lines.append(f"NOTE: the upstream {st['ref']} is a local branch; the race check is local-only (it sees "
                     "this machine's commits, not anyone else's).")
    elif not st["has_origin"]:
        lines.append(f"NOTE: no remote named origin, so the base is the local branch {st['base']}; "
                     "the race check is local-only (it sees this machine's commits, not anyone else's).")
    elif not st["refreshed"]:
        lines.append("NOTE: --no-fetch: the base was not refreshed from the remote; this checks the last "
                     "fetched copy, which may be out of date.")
    if st["moved"]:
        old = st["recorded"][:9]
        lines += [f"MOVED: {st['ref']} is now {st['current'][:9]}, was {old} when recorded.",
                  f"  See what changed: git log --oneline {old}..{st['ref']}   and   git diff {old} {st['ref']}",
                  f"  After reading it, record the new base: {cmd('accept-base')}"]
    elif st["recorded"] and st["recorded"] != st["current"]:
        lines.append(f"{st['ref']} went forward to {st['current'][:9]} (was {st['recorded'][:9]}) with "
                     "commits already in HEAD (your own push), so it is not moved; base updated.")
    elif st["recorded"]:
        lines.append(f"{st['ref']} has not moved since it was recorded.")
    elif st.get("set_up", True):
        lines.append(f"{st['ref']} is at {st['current'][:9]} (nothing recorded to compare with).")
    else:
        lines.append(f"Not set up here: compared with {st['ref']} as it is now ({st['current'][:9]}); "
                     "nothing recorded or saved.")
    for ref, count in ((st["ref"], st.get("behind")), (st.get("default_ref"), st.get("behind_default"))):
        if count:
            read = (" accept-base recorded the base as read; that does not put its commits in this branch."
                    if ref == st["ref"] and st.get("accepted") else "")
            lines += [f"BEHIND: {ref} has {count} commit(s) that are not in this branch.{read}",
                      f"  Read them (git log --oneline HEAD..{ref}), integrate them (git merge {ref}, or "
                      f"git rebase {ref}), then re-test before pushing or merging."]
    if st.get("default_unchecked"):
        lines.append(f"NOTE: could not check the default branch ({st['default_unchecked']}). Pass --base "
                     "<branch> to compare with the branch this will merge into.")
    if st["overlap"]:
        lines.append("OVERLAP: these files changed both here and on the base: "
                     + ", ".join(_esc(f) for f in st["overlap"]))
    lines += [f"NOTE: another copy of this repo has unsaved changes: {p}" for p in st["dirty_worktrees"]]
    lines += [f"NOTE: could not check another copy of this repo for unsaved changes ({why}): {p}"
              for p, why in st.get("unreadable_worktrees", [])]
    return lines, bool(st["moved"] or st.get("behind") or st.get("behind_default") or st["overlap"])


def _git_unchecked(st: dict) -> list:
    """The parts of a git check that could not be done: any one means the check is not a pass."""
    parts = [f"{p}: {why}" for p, why in st.get("unreadable_worktrees", [])]
    if st.get("default_unchecked"):
        parts.append(f"the default branch ({st['default_unchecked']})")
    return parts


def _cmd_git(root, a):
    st = git_state(root, a.base, fetch=not a.no_fetch)
    lines, problem = _git_lines(st)
    unchecked = _git_unchecked(st)
    print("\n".join(lines))
    if problem:
        _alert(root, *[f"git: {ln}" for ln in lines if ln.startswith(("MOVED", "BEHIND", "OVERLAP"))])
    if unchecked:  # never "No race found" when a part was not checked
        print("could not check: " + "; ".join(unchecked))
        return 1 if problem else 2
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
        # "accepted": read, not integrated; `git` reports BEHIND until HEAD contains this commit.
        state["base"] = {"branch": base, "commit": commit, "accepted": True}
        _save_state(root, state)
    return ref, old, commit


def _cmd_accept_base(root, a):
    ref, old, new = accept_base(root, a.base)
    was = f" (was {old[:9]})" if old and old != new else ""
    print(f"Recorded {ref} at {new[:9]} as the base{was}.")
    if not _is_ancestor(root, new, "HEAD"):
        print(f"NOTE: {ref} at {new[:9]} has commits not in this branch. Accepting it does not integrate "
              f"it: `git` and `done` report BEHIND until you merge or rebase onto {ref} and re-test.")
    return 0


# ---------- compare ----------

# Test runners print how long they took, which differs on every run. Timings are dropped only on
# those runners' summary lines; on any other line a time is a result ("done in 48s" vs "in 0.05s").
_RUNNER_SUMMARY = re.compile(
    r"\b\d+ (?:passed|failed|errors?|skipped|xfailed|xpassed|deselected|warnings?)\b.* in [\d.]+s\b"  # pytest
    r"|\bno tests ran in [\d.]+s\b"                     # pytest, nothing collected
    r"|^Ran \d+ tests? in [\d.]+s\b"                    # unittest
    r"|^Time:\s+[\d.]+\s?m?s\b"                         # jest
    r"|^(?:ok|FAIL)\s+\S+\t[\d.]+s\b")                   # go test
_TIMING = re.compile(r"(\bin |Time:\s*|\t)\d+(?:\.\d+)?\s?m?s\b|\(\d+:\d\d:\d\d\)")
NOT_FOUND = (127, 9009)  # "command not found" from sh and from cmd.exe


def _normalize(output: str, worktree: Path) -> str:
    variants = {str(worktree), str(worktree.resolve()), worktree.as_posix(), worktree.resolve().as_posix()}
    for v in sorted(variants, key=len, reverse=True):  # /private/var/x before /var/x
        output = output.replace(v, "<worktree>")
    return "".join(_TIMING.sub(lambda m: (m.group(1) or "") + "<time>", line)
                   if _RUNNER_SUMMARY.search(line) else line
                   for line in output.splitlines(keepends=True))


def compare(root: Path, command: str, refs, timeout: int = 600) -> list:
    commits = [(name, ref, _rev(root, ref, f"--{name} {ref}")) for name, ref in refs]  # before any run
    # Started exactly as `run` starts a command: a pipe runs under bash -o pipefail, so
    # `app.py | tail -3` fails when app.py fails; with no bash that is "could not check".
    argv, shell = _split(command)
    if not argv:
        raise SetupError("--cmd is empty.")
    if shell is not None and _bash() is None:
        raise SetupError(f"could not check: {NO_BASH}. Nothing was run.")
    tmp = Path(tempfile.mkdtemp(prefix="anti-sabotage-"))
    made, results = [], []
    try:
        for name, ref, commit in commits:
            wt = tmp / name
            # Noted before the add: `worktree add` writes its record before it returns, so a stop (SIGTERM,
            # Ctrl-C) during the add must still remove it.
            made.append(wt)
            git(root, "worktree", "add", "--detach", "--quiet", str(wt), commit)
            code, out, cannot = _launch(argv, shell, wt, timeout=timeout)
            if cannot:
                raise SetupError(f"could not check: {cannot}.")
            if code is None:
                out += f"\n(timed out after {timeout}s)"
            # Read like `run` reads it: failures in a runner summary, and a summary where 0 tests ran.
            results.append({"name": name, "ref": ref, "commit": commit, "exit": code,
                            "output": _normalize(out, wt), "failures": reported_failures(out),
                            "tests": count_tests(out)})
    finally:
        _remove_worktrees(root, made, tmp)
    return results


def _remove_worktrees(root: Path, made: list, tmp: Path) -> None:
    """Remove only the worktrees made here (folder and git's record); other worktrees' records are the
    user's, so there is no `git worktree prune`. A worktree stopped half-way through `worktree add` (no .git
    file yet) cannot be removed by git: its folder is deleted first, then git removes the record. A record
    still listed afterwards is named, never left silently."""
    def remove(wt):
        return subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=root,
                              capture_output=True).returncode == 0
    for wt in made:
        if not remove(wt) and wt.exists():
            shutil.rmtree(wt, ignore_errors=True)
            remove(wt)
    shutil.rmtree(tmp, ignore_errors=True)
    listed = git(root, "worktree", "list", "--porcelain", check=False)
    left = [ln[len("worktree "):] for ln in listed.splitlines() if ln.startswith("worktree ")
            and any(Path(ln[len("worktree "):]).resolve() == wt.resolve() for wt in made)]
    for path in left:
        print(f"anti-sabotage: NOTE: could not remove the temporary worktree {path}; remove it with: "
              f"git worktree remove --force \"{path}\"  (or git worktree prune)", file=sys.stderr)


def _cmd_compare(root, a):
    dirty = _uncommitted(root, ignore_ledger=True)
    if dirty and not a.allow_dirty:
        more = f" and {len(dirty) - 10} more" if len(dirty) > 10 else ""
        raise SetupError(f"Uncommitted changes are in none of the compared versions: "
                         f"{', '.join(_esc(d) for d in dirty[:10])}{more}. Commit them (a WIP commit is fine) "
                         "or pass --allow-dirty.")
    refs = [("old", a.old)] + ([("live", a.live)] if a.live else []) + [("new", a.new)]
    res = compare(root, a.cmd, refs, a.timeout)
    for r in res:
        print(f"{r['name']:>4} {r['commit'][:9]} exit={r['exit']}")
    def failure(r):
        return "TIMED OUT" if r["exit"] is None else "NOT FOUND" if r["exit"] in NOT_FOUND else None

    kinds = [failure(r) for r in res]
    if kinds[0] and all(k == kinds[0] for k in kinds):  # every version failed the same way
        why = f"timed out after {a.timeout}s" if kinds[0] == "TIMED OUT" else "could not run the command (not found)"
        sys.stdout.flush()  # the exit= lines above come first, then the error
        raise SetupError(f"could not compare: every version {why}. Fix the command or --timeout "
                         "(each version runs in a fresh checkout: no installed packages or build output).")
    differs = False
    for r, kind in zip(res, kinds):
        if kind:  # only some versions failed: that is a difference to read, not a setup error
            differs = True
            print(f"{kind}: {r['name']}")
    new = res[-1]
    for r in res[:-1]:
        if r["exit"] != new["exit"] and not (failure(r) or failure(new)):
            differs = True
            print(f"EXIT CODE: {r['name']} {r['exit']}, new {new['exit']}")
        if r["output"] != new["output"]:
            differs = True
            print("\n".join(difflib.unified_diff(r["output"].splitlines(), new["output"].splitlines(),
                                                 fromfile=r["name"], tofile="new", lineterm="")))
    def reported(r):  # exit 0, but the output says the run did not pass (as `run` reads it)
        if r["exit"] != 0:
            return None
        if r.get("failures"):
            return f"REPORTS FAILURES: {r['name']} ({_esc(r['failures'][-1])})"
        return f"0 TESTS RAN: {r['name']}" if r.get("tests") == 0 else None

    said = [reported(r) for r in res]
    for line in filter(None, said):
        print(line)
    if any(said) and not all(said):
        differs = True
    if all(r["exit"] != 0 or s for r, s in zip(res, said)):  # no version ran the command successfully
        codes = ", ".join(f"{r['name']} {r['exit']}" + (" but " + s.split(":")[0].lower() if s else "")
                          for r, s in zip(res, said))
        sys.stdout.flush()
        raise SetupError(f"could not compare: every version failed (exit {codes}), so none of them was "
                         "tested" + (" (their outputs differ, shown above)" if differs else "")
                         + ". Fix the command or the setup (each version runs in a fresh checkout: no "
                         "installed packages or build output), then compare again.")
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
    files = _files(root)
    if include_ledger and (root / LEDGER).is_file() and root / LEDGER not in files:
        files.append(root / LEDGER)  # kept out of git by default, so git does not list it
    for p in files:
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
        print(f"{_esc(rel)}:{i}: {line}")
    for rel, why in unread:
        print(f"NOT READ: {_esc(rel)} ({why}). Search it by hand.")
    if hits:
        print(f"{len(hits)} line(s) found. Fix each one, then sweep again until none are left.")
    elif unread:
        print("None found in the files that were read; check the NOT READ files by hand.")
    else:
        print("No copies found." + ("" if a.include_ledger else " (LEDGER.md skipped.)"))
    return 1 if hits or unread else 0


# ---------- run ----------

_NOT_RUN = ("skipped", "xfailed", "deselected")  # in a summary, but these did not run
_RAN = r"(\d+) (?:passed|failed)\b"  # jest and vitest: only these ran (not skipped, todo, pending)


def count_tests(output: str):
    """How many tests ran, from common runners' summary lines. None when no summary is found.

    Skipped, xfailed, deselected, todo and pending tests did not run; an xpassed test (unittest: an
    unexpected success) did run. A summary where none ran is 0, so it can never pass as a test run.
    """
    cargo = re.findall(r"^test result: \w+\. (\d+) passed; (\d+) failed", output, re.M)
    if cargo:
        return sum(int(p) + int(f) for p, f in cargo)
    jest = re.findall(r"^Tests:\s.*?\d+ total.*$", output, re.M)
    if jest:  # "Tests: 1 failed, 2 skipped, 5 passed, 8 total": the total includes skipped ones
        return sum(int(n) for n in re.findall(_RAN, jest[-1]))
    vitest = re.findall(r"^\s*Tests\s+.*\(\d+\)\s*$", output, re.M)
    if vitest:  # " Tests  1 failed | 3 passed | 2 skipped (6)"
        return sum(int(n) for n in re.findall(_RAN, vitest[-1]))
    words = "passed|failed|errors?|xpassed|no tests ran|" + "|".join(_NOT_RUN)
    # "== 1 failed, 2 passed in 0.1s ==", and the same framed line with no timing.
    pytest = [ln for ln in output.splitlines() if re.search(rf"\b({words})\b.* in [\d.]+s", ln)
              or re.fullmatch(rf"=+ .*\d+ ({words})\b.* =+", ln.strip())]
    if pytest:
        return sum(int(n) for n in re.findall(r"(\d+) (?:passed|failed|errors?|xpassed)\b", pytest[-1]))
    unittest = list(re.finditer(r"^Ran (\d+) tests?\b", output, re.M))
    if unittest:
        ran = int(unittest[-1].group(1))
        # The status line after it: "OK (skipped=2)", "FAILED (failures=1, expected failures=1)".
        status = re.search(r"^(?:OK|FAILED)\b.*$", output[unittest[-1].end():], re.M)
        if status:
            for what in ("skipped", "expected failures"):
                m = re.search(rf"\b{what}=(\d+)", status.group(0))
                ran -= int(m.group(1)) if m else 0
        return max(ran, 0)
    tap = _tap_count(output)
    if tap is not None:
        return tap
    mocha = re.findall(r"^\s*(\d+) (passing|failing)\b", output, re.M)
    if any(kind == "passing" for _, kind in mocha):  # "  3 passing (12ms)", "  1 failing", "  2 pending"
        return sum(int(n) for n, _ in mocha)
    # go test: one "ok"/"FAIL" line per package, only in go's own format (so "ok build-finished" or a TAP
    # "ok 1 - x" line is not one). "[no test files]" or "[no tests to run]" ran none.
    none = r"\[no test(?: files|s to run)\]"
    go = [rest for rest in _GO_PACKAGE.findall(output) if not re.search(none, rest)]
    if go:
        # go test -v: every test SKIPped (no PASS or FAIL line) means none ran.
        if re.search(r"^\s*--- SKIP\b", output, re.M) and not re.search(r"^\s*--- (?:PASS|FAIL)\b", output, re.M):
            return 0
        return len(go)
    return 0 if re.search(rf"^(?:ok|\?)\s+\S+.*{none}", output, re.M) else None


# go test's package line: "ok  \texample.com/x\t0.01s", "... (cached)", optional coverage or [no tests to run].
_GO_PACKAGE = re.compile(
    r"^(?:ok|FAIL)[ \t]+\S+[ \t]+(?:\d+(?:\.\d+)?s|\(cached\))"
    r"((?:[ \t]+(?:coverage: (?:[\d.]+% of statements(?: in \S+)?|\[no statements\])|\[no tests to run\]))*)"
    r"[ \t]*$", re.M)


def _tap_count(output: str):
    """Tests run, from TAP output (node --test --test-reporter=tap, tape, ...). None when it is not TAP.

    TAP is recognised only with a plan ("1..N") or a "TAP version" line. The summary ("# tests", "# pass",
    "# fail", "# skip(ped)", "# todo") is used when present; otherwise the top-level "ok"/"not ok" lines,
    never counting one marked "# SKIP" or "# TODO".
    """
    if not re.search(r"^\s*(?:TAP version \d+|1\.\.\d+)", output, re.M):
        return None
    summary = {}
    for key, n in re.findall(r"^# (tests|pass|fail|skip|skipped|todo|cancelled) (\d+)\s*$", output, re.M):
        summary[key] = int(n)
    if {"tests", "pass", "fail"} & set(summary):
        ran_or_failed = (summary.get("pass", 0) + summary.get("fail", 0) + summary.get("cancelled", 0)
                         if {"pass", "fail"} & set(summary) else None)
        total = summary.get("tests", ran_or_failed or 0)
        ran = total - summary.get("skip", 0) - summary.get("skipped", 0) - summary.get("todo", 0)
        if ran_or_failed is not None:  # node: pass excludes skipped; tape: pass may include them
            ran = min(ran, ran_or_failed)
        return max(ran, 0)
    lines = re.findall(r"^(?:not )?ok\b(.*)$", output, re.M)
    if not lines:
        return None
    return sum(1 for rest in lines if not re.search(r"#\s*(?:SKIP|TODO)\b", rest, re.I))


def _some(pattern: str, line: str) -> bool:
    """Does `line` hold `pattern`'s number above 0? ("1 failed" yes, "0 failed" no)"""
    return any(int(n) > 0 for n in re.findall(pattern, line))


def reported_failures(output: str) -> list:
    """The runner summary lines in `output` that report a failed test or an error.

    Read from the output itself, so a failure is seen even when the exit code was lost
    (`pytest | tee log`, `npm test || true`). Only summary lines count: a log line such as
    "connection failed, retrying" is not one.
    """
    found = []
    for line in output.splitlines():
        s = line.strip()
        if (re.match(r"(?:Tests|Test Suites|Test Files):?\s", s) and _some(r"(\d+) failed\b", s)  # jest, vitest
                or (re.search(r" in [\d.]+s\b", s) or re.fullmatch(r"=+ .* =+", s))      # pytest summary
                and _some(r"(\d+) (?:failed|errors?)\b", s)
                or re.match(r"FAILED \(", s)                                               # unittest
                or re.match(r"--- FAIL\b", s) or re.match(r"FAIL(?:\s|$)", line)          # go test
                or re.match(r"test result: FAILED\b", s)                                   # cargo
                or re.match(r"\d+ failing\b", s) and _some(r"(\d+) failing", s)             # mocha
                or re.match(r"not ok\b", s) and not re.search(r"#\s*(?:TODO|SKIP)", s, re.I)):  # TAP
            found.append(s)
    return found


_RUN_LOGS = f"{STATE_DIR}/runs/"


def _set_run_claim(root: Path, label: str, line: str) -> None:
    """Keep one claim line per label in LEDGER.md: replace this label's last line, or add one.

    Every run's full output stays in .anti-sabotage/runs/, so nothing is lost.
    """
    p = root / LEDGER
    if p.exists():
        text = _read_keep_newlines(p)
        lines = text.splitlines(keepends=True)
        start = next((i for i, ln in enumerate(lines)
                      if ln.startswith("## ") and ln[3:].split("(")[0].strip().lower() == "claims"), None)
        if start is not None:
            end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
            for i in range(start + 1, end):
                cols = [c.strip() for c in lines[i].split("|")]
                if len(cols) >= 5 and cols[1].startswith(f"{label} exit=") and cols[2].startswith(_RUN_LOGS):
                    nl = lines[i][len(lines[i].rstrip("\r\n")):]
                    lines[i] = line + nl
                    _write_atomic(p, "".join(lines))
                    return
    _append_claim(root, line)


def _run_record(value):
    """A label's stored record: {"tests": N, "command": "..."}. State v1/v2 kept just the number."""
    if isinstance(value, dict):
        return value
    return {"tests": value, "command": None} if isinstance(value, int) else {"tests": None, "command": None}


def _similar_best(runs: dict, argv: list):
    """The largest count, and its label, among labels whose command starts with the same two words."""
    head = argv[:2]
    best = None
    for other, value in runs.items():
        rec = _run_record(value)
        command = rec.get("command") or other
        try:
            words = shlex.split(command)
        except ValueError:
            words = command.split()
        if words[:2] == head and isinstance(rec.get("tests"), int):
            if best is None or rec["tests"] > best[0]:
                best = (rec["tests"], other)
    return best


_SHELL_OPS = re.compile(r"[|&;<>()$`\n]")


def _bash():
    return shutil.which("bash")


NO_BASH = "bash was not found, and a command with | needs it to see every part's exit"


def _which(name: str, cwd: Path):
    """The program to start for `name`. A name with a folder in it (./t.sh) is found from `cwd`."""
    if "/" in name or (os.name == "nt" and "\\" in name):
        return shutil.which(str(Path(cwd, name)))
    return shutil.which(name)  # also finds npm.cmd and the like on Windows


def _launch(argv, shell, cwd: Path, timeout=None, echo=False):
    """Start a check the one way `run`, `done` and `compare` all use. Returns (exit code or None if
    it timed out, output, why it could not start or None).

    `shell`: a string with shell operators, run by bash with pipefail, so a pipe fails if any part
    fails (`pytest | tail -3` must not pass on a failing test). With no bash the result would be a
    guess, so it is "could not check". Otherwise `argv` is started directly, with no shell.
    """
    if shell is not None:
        bash = _bash()
        if bash is None:
            return None, "", NO_BASH
        code, out = _run([bash, "-o", "pipefail", "-c", shell], cwd, timeout=timeout, echo=echo)
        return code, out, None
    exe = _which(argv[0], cwd)
    if exe is None:
        return 127, f"command not found: {argv[0]}\n", None
    code, out = _run([exe, *argv[1:]], cwd, timeout=timeout, echo=echo)
    return code, out, None


def _split(command: str):
    """A command written as one string -> (argv, shell). A string with shell operators
    (| && ; > < $ ...) goes through the shell, so `a | grep -q PASS` means what it says."""
    if _SHELL_OPS.search(command):
        try:
            argv = shlex.split(command)
        except ValueError:
            argv = command.split()
        return argv, command
    try:
        return shlex.split(command), None
    except ValueError:
        return command.split(), None


def run_string(root: Path, command: str, label=None, cwd=None, echo=False, silent_ok=False,
               need_count=True) -> int:
    """Run a command written as one string (Done when, init --run)."""
    argv, shell = _split(command)
    return run_command(root, argv, label=label, cwd=cwd, echo=echo, shell=shell, silent_ok=silent_ok,
                       need_count=need_count)


def run_command(root: Path, argv: list, label=None, cwd=None, accept_count=None, echo=True,
                shell=None, silent_ok=False, need_count=True) -> int:
    """Run a check, count its tests, log one claim line. echo=False shows only a failure's last lines.
    `shell`: run this string through the shell instead of argv. `silent_ok`: printing nothing is fine
    (a Done-when check such as `test -f x` or `grep -q`). `need_count`: a test command, so output with
    no readable test count is "could not check" (exit 2), never a pass.

    Returns 0 (passed), 1 (a problem found) or 2 (could not check). With no setup here
    (no .anti-sabotage/state.json) it runs and reports, and saves nothing.
    """
    if shell is not None:
        argv = _split(shell)[0]
    if not argv:
        raise SetupError(f"Give the command after --, e.g. {cmd('run -- python3 -m pytest -q')}")
    if shell is None and len(argv) == 1 and " " in argv[0].strip() and shutil.which(argv[0]) is None:
        raise SetupError(f"The command is one quoted string ({argv[0]!r}). Drop the quotes: "
                         f"{cmd('run -- ' + argv[0].strip())}")
    if accept_count is not None and accept_count < 0:
        raise SetupError("--accept-count must be 0 or more.")
    set_up = (root / STATE_DIR / STATE_FILE).exists()
    if set_up:
        load_state(root)  # a damaged state file is a setup error, not "no setup"
    elif accept_count is not None:
        raise SetupError(f"--accept-count needs setup (there is no stored count here). Run: {cmd('init')}")
    command = shell if shell is not None else shlex.join(argv)
    label = label or command
    code, out, cannot = _launch(argv, shell, Path(cwd or root), echo=echo)
    if cannot:
        print(f"could not check: {cannot}. Nothing was run.")
        return 2
    if echo and code == 127 and out.startswith("command not found:"):
        print(out, end="")  # nothing ran, so nothing was echoed
    tests = count_tests(out)
    failures = reported_failures(out)
    problems, notes, unchecked = [], [], []
    if code != 0:
        problems.append(f"the command failed (exit {code})")
    elif failures:
        problems.append(f"the output reports failures ({_esc(failures[-1])}) although the exit code was 0; "
                        "a pipe or `|| true` may hide the real exit code")
    if not out.strip() and not silent_ok:
        problems.append("it printed nothing")
    if tests == 0:
        problems.append("0 tests ran")
    shown = "?" if tests is None else tests
    if not set_up:
        if tests is None and need_count:
            unchecked.append("no test count found in the output")
        return _report_run(out, echo, problems, unchecked, notes, None, None, tests, shown, need_count,
                           saved=False)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    log = root / STATE_DIR / "runs" / f"{stamp}-{os.getpid()}-{re.sub(r'[^A-Za-z0-9._-]+', '_', label)[:40]}.log"
    log.parent.mkdir(exist_ok=True)
    log.write_text(out, encoding="utf-8")
    log_rel = log.relative_to(root).as_posix()
    commit = git(root, "rev-parse", "--short", "HEAD", check=False) or "no-commit"
    try:
        dirty = _uncommitted(root, ignore_ledger=True)
    except SetupError:  # not a git folder, or git status failed: say so, never "clean"
        dirty = None
    if dirty:
        commit += "+dirty"  # the tested code is not all in that commit
    elif dirty is None and commit != "no-commit":
        commit += "+unchecked"  # could not check for uncommitted changes
    today = datetime.date.today().isoformat()
    shown_label = _esc(label.replace("|", "/"))
    dropped = accepted = None
    with _state_lock(root):
        state = load_state(root)
        runs = state["runs"]
        is_new = label not in runs
        rec = _run_record(runs.get(label))
        best = rec.get("tests")
        if tests is None and best is not None:
            problems.append(f"could not count tests; was {best}")
        elif tests is None and need_count:
            unchecked.append("no test count found in the output")
        elif tests is not None and best is not None and tests < best:
            if accept_count is not None and accept_count == tests:
                accepted = best
            else:
                dropped = best
                problems.append(f"the test count dropped from {best} to {tests}"
                                + (f" (--accept-count {accept_count} does not match)"
                                   if accept_count is not None else ""))
        if is_new and tests is not None:
            similar = _similar_best(runs, argv)
            if similar and tests < similar[0]:
                notes.append(f"WARNING: this new label counted {tests} test(s), but {similar[1]!r} counted "
                             f"{similar[0]}. If tests were left out on purpose (a filter, a narrower path), "
                             "say so in LEDGER.md.")
        if tests is not None and tests > 0:
            # Keep the highest count: a drop fails every run until it is accepted.
            new_best = tests if accepted is not None else max(best or 0, tests)
            runs[label] = {"tests": new_best, "command": command}
            _save_state(root, state)
        elif label in runs and not isinstance(runs[label], dict):
            runs[label] = {"tests": best, "command": command}
            _save_state(root, state)
        # A failing test is normal work; these mean the check itself or the count moved.
        serious = [x for x in problems if not x.startswith("the command failed")]
        if accepted is not None:
            serious.append(f"test count lowered on purpose from {accepted} to {tests}")
        if serious:
            state.setdefault("alerts", []).append(f"run {shown_label}: " + "; ".join(serious))
            _save_state(root, state)
        if accepted is not None:
            _append_claim(root, f"{today} | {shown_label} test count lowered from {accepted} to {tests} "
                                f"(run --accept-count) | {log_rel} | self (not independent) | {commit}")
        unread = " (count not checked)" if tests is None and not problems else ""
        _set_run_claim(root, shown_label, f"{today} | {shown_label} exit={code} tests={shown}{unread} | "
                                          f"{log_rel} | self (not independent) | {commit}")
    return _report_run(out, echo, problems, unchecked, notes, log, (dropped, accepted), tests, shown,
                       need_count, saved=True)


def _report_run(out, echo, problems, unchecked, notes, log, counts, tests, shown, need_count, saved):
    """Print a run's result; return 0 (passed), 1 (a problem found) or 2 (could not check)."""
    dropped, accepted = counts or (None, None)
    where_logged = " Logged in LEDGER.md under ## Claims." if saved else ""
    if not echo and (problems or unchecked):
        print("".join(out.splitlines(keepends=True)[-15:]), end="" if out.endswith("\n") else "\n")
    if saved and (echo or problems or unchecked):
        print(f"Output saved: {_shown(log)}")
    if not saved and echo:
        print(f"Not set up here (no {STATE_DIR}/{STATE_FILE}): nothing saved, no earlier count to compare with.")
    for note in notes:
        print(note)
    if problems:
        print("RUN FAILED: " + "; ".join(problems) + "." + where_logged)
        if unchecked:
            print("Also could not check: " + "; ".join(unchecked) + ".")
        if dropped is not None:
            print(f"The highest count ({dropped}) stays the one to beat. If tests were removed on purpose, write "
                  f"why in LEDGER.md, then accept the new count: {cmd(f'run --accept-count {tests} -- <command>')}")
        return 1
    if unchecked:
        print("could not check: " + "; ".join(unchecked) + " (exit 0, but how many tests ran is unknown)."
              + where_logged)
        print(f"If this is not a test command, say so: {cmd('run --no-count -- <command>')}")
        return 2
    if accepted is not None:
        print(f"Accepted the drop from {accepted} to {tests} tests; logged in LEDGER.md under ## Claims.")
    if tests is None and not need_count:
        print("Ran: exit 0. UNVERIFIED: test count not checked (--no-count)." + where_logged if echo
              else "Ran: exit 0. UNVERIFIED: test count not checked.")
        return 0
    self_checked = " Logged in LEDGER.md under ## Claims (self-checked, not independent)." if saved else ""
    print(f"Run OK: exit 0, tests={shown}.{self_checked}" if echo else f"Run OK: exit 0, tests={shown}.")
    return 0


def _cmd_run(root, a):
    argv = a.command[1:] if a.command[:1] == ["--"] else a.command
    return run_command(root, argv, a.label, cwd=Path.cwd(), accept_count=a.accept_count,
                       need_count=not a.no_count)


# ---------- done ----------

class _GitFailed(Exception):
    pass


LARGE_LINES = 300  # a diff over this many changed lines, or
LARGE_FILES = 10   # touching over this many files, is "large": the gate then asks for a reviewer


def diff_size(root: Path, state: dict):
    """(lines, files) changed since the last passing `done` (or since init), uncommitted and new files
    included; the ledger and the checker's data are not counted. None when there is nothing to measure
    from; "git failed: <git's error line>" when git could not measure it."""
    def run_git(*args):
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, **TEXT)
        if r.returncode != 0:
            raise _GitFailed(_git_error_line([ln for ln in r.stderr.splitlines() if ln.strip()], r.returncode))
        return r.stdout.strip()

    since = state.get("since")
    if not since and not state["base"] and state.get("snapshot") is not None:
        return _snapshot_size(root, state["snapshot"])
    try:
        if not since and state["base"]:
            since = run_git("merge-base", "HEAD", _base_ref(root, state["base"]["branch"]))
        if not since:
            return None
        numstat = run_git("diff", "--numstat", "--no-renames", "-z", since)
        others = run_git("ls-files", "-z", "--others", "--exclude-standard")
    except _GitFailed as e:
        return f"git failed: {e}"
    lines, files = 0, set()
    install = _unchanged_install(root)
    for row in numstat.split("\0"):
        parts = row.split("\t")
        if len(parts) == 3 and parts[2] and parts[2] != LEDGER and not _own_data(parts[2]):
            files.add(parts[2])
            lines += sum(int(n) for n in parts[:2] if n.isdigit())
    for name in others.split("\0"):
        if name and name != LEDGER and not _own_data(name) and name not in files and name not in install:
            files.add(name)
            with contextlib.suppress(OSError):
                lines += (root / name).read_bytes().count(b"\n")
    return lines, len(files)


_BOX = re.compile(r"^(\s*[-*] \[)([ xX])(\].*)$")
_BOX_CMD = re.compile(r"`([^`]+)`")


def _set_box(root: Path, box_line: str, ticked: bool) -> None:
    """Tick or untick one Done-when box in LEDGER.md (ticks are not drift)."""
    p = root / LEDGER
    lines = _read_keep_newlines(p).splitlines(keepends=True)
    for i, ln in enumerate(lines):
        body = ln.rstrip("\r\n")
        m = _BOX.match(body)
        if m and body.strip() == box_line:
            lines[i] = m.group(1) + ("x" if ticked else " ") + m.group(3) + ln[len(body):]
            break
    _write_atomic(p, "".join(lines))


def _section_items(sections: dict, name: str) -> list:
    """Filled-in lines of a section: no blanks, template placeholders or table headers."""
    return [ln.strip() for ln in sections.get(name, []) if ln.strip()
            and not ln.strip().startswith(("(", "<!--", "date |"))]


def _test_folder(root: Path, state: dict):
    """(folder to run the locked test command in, note or None, could-not-check reason or None)."""
    if "test_cwd" not in state:  # state from 0.4.0 or older: the folder was never saved
        return root, (f"the folder the test command was set up from was not recorded (state from 0.4.0 or "
                      f"older), so it ran from the project root, {_shown(root)}; if it belongs in a "
                      "sub-folder, this result is for the wrong folder. Record it: set \"test_cwd\" (the "
                      f"folder, relative to the project root) in {STATE_DIR}/{STATE_FILE}"), None
    folder = root / state["test_cwd"]
    if not folder.is_dir():
        return folder, None, (f"could not check: the tests' folder {state['test_cwd']!r} (where the "
                              "command was set up) no longer exists")
    try:  # a folder that exists but cannot be entered: the command cannot start there
        with os.scandir(folder):
            pass
    except OSError as e:
        why = "permission denied" if isinstance(e, PermissionError) else (e.strerror or type(e).__name__)
        return folder, None, f"could not check: {_shown(folder)}: {why}"
    return folder, None, None


def _not_a_git_repo(root: Path) -> bool:
    r = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=root, capture_output=True, **TEXT)
    return r.returncode != 0 and "not a git repository" in r.stderr


def _base_check(root: Path, fetch: bool):
    """The base part of `done` and `status`: the same git_state as `git`. (lines, problem found, what could
    not be checked or None). A setup with no recorded base still checks the upstream or default branch."""
    if _not_a_git_repo(root):
        return (["not a git repository: there is no base branch here (copies of this folder made elsewhere "
                 "are not seen)."], False, None)
    try:
        st = git_state(root, fetch=fetch)
    except SetupError as e:
        return [str(e)], False, "the base could not be checked"
    lines, problem = _git_lines(st)
    parts = _git_unchecked(st)
    if parts:
        lines.append("could not check: " + "; ".join(parts))
        return lines, problem, "part of the base check (" + "; ".join(parts) + ")"
    return lines, problem, None


def _cmd_done(root, a):
    state = load_state(root)
    failed, unchecked, alerts, review = [], [], [], []
    print("1. Base branch (found as `git` finds it: the recorded base, else the upstream, else the default branch)")
    lines, problem, cannot = _base_check(root, fetch=not a.no_fetch)
    print("\n".join(f"   {ln}" for ln in lines))
    if cannot:  # could not check: not a pass, and not a found problem either
        unchecked.append(cannot)
    if problem:
        failed.append("the base check failed")
        alerts += [f"git: {ln}" for ln in lines if ln.startswith(("MOVED", "BEHIND", "OVERLAP"))]
    print("2. Tests (the command locked at setup, run from the folder it was set up in)")
    results = {}  # (command, folder) -> exit code: a Done-when box with the same run is not re-run
    test_cmd = state.get("test_cmd")
    if not test_cmd:
        if state.get("no_tests"):
            print("   none: this project was set up with init --no-tests (UNVERIFIED)")
        else:  # never a pass: nothing says the work was tested
            print("   Tests: none recorded: UNVERIFIED. Set up with init --run \"<test command>\" (or init "
                  f"--no-tests for a project with no tests); a project already set up keeps it in "
                  f"{STATE_DIR}/{STATE_FILE} as \"test_cmd\" (and \"test_cwd\", its folder from the project root).")
            unchecked.append("the tests (none recorded)")
    else:
        folder, note, cannot = _test_folder(root, state)
        if cannot:
            print(f"   {cannot}")
            gone = "no longer exists" in cannot
            unchecked.append("the tests could not be run (their folder " + ("is gone)" if gone else
                                                                            "cannot be read)"))
        else:
            if note:
                print(f"   NOTE: {note}")
                review.append("the tests' folder was not recorded; they ran from the project root")
            elif folder.resolve() != root.resolve():
                print(f"   in {state['test_cwd']}/")
            key = (test_cmd, folder.resolve())
            results[key] = run_string(root, test_cmd, label="tests", cwd=folder)
            if results[key] == 2:  # e.g. no readable test count: never a pass
                unchecked.append("the tests' result could not be checked")
            elif results[key] != 0:
                failed.append("the tests failed")
                alerts.append("done: the tests failed at the gate")
    print("3. Done-when commands (run from the project root): each box under ## Done when in LEDGER.md that "
          "holds a `command` is ticked or unticked from its run")
    ledger = root / LEDGER
    sections = _sections(ledger.read_text(encoding="utf-8", errors="replace")) if ledger.exists() else {}
    boxes = [ln.strip() for ln in sections.get("done when", []) if _BOX.match(ln)]
    unticked, not_run = [], []
    for box in boxes:
        m = _BOX_CMD.search(box)
        if m:
            command = m.group(1).strip()
            key = (command, root.resolve())
            if key not in results:
                print(f"   running: {command}")
                # A Done-when check need not be a test command (`test -f x`): no count is needed.
                results[key] = run_string(root, command, silent_ok=True, need_count=False)
            ok = results[key] == 0
            _set_box(root, box, ok)
            if results[key] == 2:
                not_run.append(box)
                unchecked.append(f"Done-when check could not run: {command}")
            elif not ok:
                unticked.append(box)
                alerts.append(f"done: Done-when check failed: {command}")
        elif re.match(r"[-*] \[ \]", box):
            unticked.append(box)
    if not ledger.exists():
        print("   LEDGER.md not found")
        failed.append("no LEDGER.md")
    elif not boxes:
        print("   no '- [ ]' checks under ## Done when")
        failed.append("no Done-when checks written")
    else:
        shown = [f"   NOT TICKED: {b}" for b in unticked] + [f"   NOT CHECKED: {b}" for b in not_run]
        print("\n".join(shown) if shown else f"   all {len(boxes)} ticked")
        if unticked:
            failed.append(f"{len(unticked)} Done-when box(es) not ticked")
    # Checked after the runs above: a test or Done-when command that rewrites a locked file is caught.
    print("4. Locked files (checked after the runs above)")
    if _nothing_locked(state):
        print(f"   nothing is locked, so nothing was checked. Lock the goal, tests and scorer: "
              f"{cmd('lock <files or folders>')}")
        failed.append("nothing is locked")
    else:
        lines = _drift_lines(root)
        print("\n".join(f"   {ln}" for ln in lines) if lines else "   unchanged")
        if lines:
            failed.append("a locked file changed")
            alerts += [f"drift: {ln}" for ln in lines]
    print("5. Open items (read each one: close it or say why it can wait)")
    items = _section_items(sections, "open")
    print("\n".join(f"   {i}" for i in items) if items else "   (none)")
    brief = _shown(TEMPLATES / "reviewer-brief.md")
    if failed or unchecked:
        if alerts:
            _alert(root, *alerts)
        # A problem found is exit 1 even when something else could not be checked; both are named.
        parts = (["; ".join(failed)] if failed else []) + (
            ["Could not check: " + "; ".join(unchecked)] if unchecked else [])
        print("NOT DONE: " + ". ".join(parts) + ".")
        return 1 if failed else 2  # 2: the only failures are checks that could not run
    earlier = load_state(root).get("alerts", [])
    size = diff_size(root, state)
    why = [f"a check failed earlier: {x}" for x in earlier] + review
    if isinstance(size, str):
        why.append(f"diff size unknown ({size})")
    elif size is None:
        why.append("diff size unknown (no git commit to measure from)")
    elif size[0] > LARGE_LINES or size[1] > LARGE_FILES:
        why.append(f"large diff: {size[0]} lines in {size[1]} files (over {LARGE_LINES} lines or "
                   f"{LARGE_FILES} files)")
    print("All checks pass.")
    if why:
        print("Reviewer: needed if this is an irreversible gate (merge to a shared branch, publish, submit), "
              f"because: {'; '.join(why)}. One fresh reviewer, given {brief}")
    else:
        print(f"Reviewer: not needed (no check failed; diff {size[0]} lines in {size[1]} files). "
              f"`done` is the gate. Brief, if the user asks for a review: {brief}")
    no_tests = "UNVERIFIED: this project declares no tests" if not test_cmd and state.get("no_tests") else None
    if not getattr(a, "final", False):
        print("Not the final gate, so the reviewer signal is kept. At the irreversible gate (merge to a shared "
              f"branch, publish, submit, hand-off) run {short('done --final')}.")
        if no_tests:
            print(no_tests)
        return 0
    head = git(root, "rev-parse", "HEAD", check=False)
    with _state_lock(root):  # a final pass clears the alerts (reported above); the next gate measures from here
        st = load_state(root)
        st["alerts"] = []
        if head:
            st["since"] = head
        elif st.get("snapshot") is not None:
            st["snapshot"] = _snapshot(root)
        _save_state(root, st)
    if no_tests:
        print(no_tests)
    return 0


def _cmd_status(root, a):
    """Everything a new session needs, in one call: no need to re-read the skill or the whole ledger."""
    state = load_state(root)
    ledger = root / LEDGER
    sections = _sections(ledger.read_text(encoding="utf-8", errors="replace")) if ledger.exists() else {}
    # Only the end of the log, like session start: a big log must not slow every status call.
    rules, truncated = hook.recent_standing_rules(root) if hook else ([], False)
    if rules or truncated:
        print("Standing rules (from the user's messages; `rules` lists all and changes them):")
        print("\n".join("  " + ln for ln in hook.capped(rules, truncated=truncated)))
    for name in ("mode", "goal", "constraints", "open", "dead ends", "handoff"):
        items = _section_items(sections, name)
        if items:
            print(f"{name.capitalize()}:")
            print("\n".join(f"  {i}" for i in items))
    problem, unchecked = False, False
    if _nothing_locked(state):
        print("Locked files: nothing is locked.")
        problem = True
    else:
        lines = _drift_lines(root)
        print("Locked files: " + ("unchanged" if not lines else "\n  " + "\n  ".join(lines)))
        if lines:
            problem = True
            _alert(root, *[f"drift: {ln}" for ln in lines])
    lines, moved, cannot = _base_check(root, fetch=not a.no_fetch)
    print("Base: " + "\n  ".join(lines))
    unchecked = bool(cannot)
    if moved:
        problem = True
        _alert(root, *[f"git: {ln}" for ln in lines if ln.startswith(("MOVED", "BEHIND", "OVERLAP"))])
    if state.get("alerts"):
        print("Checks that failed since the last passing done: " + "; ".join(state["alerts"]))
    print(where())
    return 1 if problem else 2 if unchecked else 0


def _cmd_rules(root, a):
    """The user's standing rules: from their logged messages (hooks) plus hand-added ones, minus dropped ones."""
    if hook is None:
        raise SetupError(f"anti_sabotage_hook.py is missing next to {SCRIPT.name}; copy the whole scripts/ folder.")
    # Never a false all-clear: a log that cannot be read safely, or a rule that cannot be saved privately
    # (tracked by git, a symbolic link, no git exclusion), is an error, not "no rules" or "Added".
    try:
        rules = hook.standing_rules(root)
    except (hook.Unsafe, OSError) as e:
        raise SetupError(f"could not read saved rules ({getattr(e, 'strerror', None) or e}).") from None
    try:
        return _cmd_rules_change(root, a, rules)
    except (hook.Unsafe, OSError) as e:
        raise SetupError(f"rule not saved: {getattr(e, 'strerror', None) or e}.") from None


def _cmd_rules_change(root, a, rules):
    if a.action == "add":
        if not a.text or not a.text.strip():
            raise SetupError("rules add needs the rule, in the user's words.")
        hook.add_rule(root, a.text)
        print(f"Added: {' '.join(a.text.split())}")
        return 0
    if a.action == "drop":
        if not a.text:
            raise SetupError("rules drop needs the rule's number (from `rules`) or its text.")
        if not a.user_said or not a.user_said.strip():
            raise SetupError("rules drop needs --user-said \"<the user's words that lift the rule>\".")
        pick = None
        if a.text.strip().isdigit():
            n = int(a.text)
            pick = rules[n - 1][1] if 1 <= n <= len(rules) else None
        else:
            pick = next((t for _d, t in rules if hook.norm(t) == hook.norm(a.text)), None)
        if pick is None:
            print(f"No standing rule {a.text!r}. `{short('rules')}` lists them.")
            print(where())
            return 1
        hook.drop_rule(root, pick, a.user_said)
        print(f"Dropped: {pick}\nUser said: \"{' '.join(a.user_said.split())}\" (kept in {STATE_DIR}/{hook.RULES})")
        print("Only this rule was dropped. Other lines that mention it stay listed; drop each one the user lifted.")
        return 0
    if not rules:
        print(f"No standing rules yet. The Claude Code hooks log the user's messages to {STATE_DIR}/{hook.REQUESTS}; "
              f"elsewhere add one: {short('rules add')} \"<the user's words>\".")
        print(where())
        return 0
    print("Standing rules, oldest first (from the user's messages and `rules add`):")
    for i, (d, t) in enumerate(rules, start=1):
        print(f"  {i}. [{d}] {t}")
    print(where())
    return 0


# ---------- command line ----------

def build_parser():
    p = argparse.ArgumentParser(prog=cmd(""), description=__doc__.splitlines()[0],
                                epilog="Exit codes: 0 = fine, 1 = problem found, 2 = usage or setup error.")
    p.add_argument("--version", action="version", version=f"anti-sabotage {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")
    s = sub.add_parser("init", help="set up in one call: write LEDGER.md, lock, run the tests once")
    s.add_argument("--base", help="branch to watch, e.g. main (origin/<base> when it exists)")
    s.add_argument("--goal", help="the result, for whom (written under ## Goal)")
    s.add_argument("--constraint", action="append", metavar="TEXT",
                   help="one of the user's limits, in their exact words (repeat for each)")
    s.add_argument("--done-when", action="append", metavar="CMD",
                   help="a command that must pass before done (repeat); `done` runs it and ticks its box")
    s.add_argument("--lock", nargs="+", metavar="PATH", help="tests, scorer, data split (LEDGER.md is added)")
    s.add_argument("--run", metavar="CMD", help="the test command: run once now and again by `done`")
    s.add_argument("--mode", choices=["default", "sprint", "deadline", "sprint deadline"],
                   help="written under ## Mode (default: default)")
    s.add_argument("--shared", action="store_true",
                   help="let git see LEDGER.md and the state (default: kept local, via .git/info/exclude)")
    s.add_argument("--no-tests", action="store_true",
                   help="this project has no tests: `done` passes without a test command and says UNVERIFIED "
                        "(without --run or this flag, `done` cannot pass: the tests were not checked)")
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
    s.add_argument("--label", help="name for this check; its test count must not fall below the highest "
                   "count of the same label (default: the command)")
    s.add_argument("--accept-count", type=int, metavar="N",
                   help="accept a lower test count on purpose: the run passes only if it counts exactly N, "
                   "N becomes the count to beat, and the drop is logged under ## Claims")
    s.add_argument("--no-count", action="store_true",
                   help="not a test command: pass on exit 0 with no test count (printed as UNVERIFIED). "
                   "Without it, output with no readable test count is 'could not check' (exit 2)")
    s.add_argument("command", nargs=argparse.REMAINDER, help="after --: the command and its arguments, "
                   "unquoted (run -- npm test, not run -- \"npm test\")")
    s.set_defaults(fn=_cmd_run)
    s = sub.add_parser("constraint", help="add the user's new limit to Constraints, in their words (not drift)")
    s.add_argument("text", help="the limit, in the user's exact words")
    s.set_defaults(fn=_cmd_constraint)
    s = sub.add_parser("done", help="the gate: drift, base, tests, Done when, Open, and whether a reviewer is needed")
    s.add_argument("--no-fetch", action="store_true",
                   help="don't fetch first; checks the last fetched copy of the base, which may be old")
    s.add_argument("--final", action="store_true",
                   help="this is the irreversible gate (merge, publish, submit, hand-off): a pass clears the "
                        "reviewer signal and the next gate measures the diff from here")
    s.set_defaults(fn=_cmd_done)
    s = sub.add_parser("status", help="session start in one call: drift, base, Goal, Constraints, Open, "
                       "Dead ends, Handoff")
    s.add_argument("--no-fetch", action="store_true",
                   help="don't fetch first; checks the last fetched copy of the base, which may be old")
    s.set_defaults(fn=_cmd_status)
    s = sub.add_parser("rules", help="list the user's standing rules, or add or drop one by hand")
    s.add_argument("action", nargs="?", choices=["list", "add", "drop"], default="list",
                   help="list (default), add \"<rule>\", or drop <number or text> --user-said \"<words>\"")
    s.add_argument("text", nargs="?", help="add: the rule in the user's words; drop: its number or text")
    s.add_argument("--user-said", metavar="WORDS",
                   help="drop: the user's own words that lift the rule (required; kept on record)")
    s.set_defaults(fn=_cmd_rules)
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
        sys.stdout.flush()  # what was printed so far reads before the error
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
