#!/usr/bin/env python3
"""anti-sabotage checker: fast, deterministic checks for long AI-agent projects.

Commands: init, lock, drift, git, compare, sweep. Exit 0 = fine, 1 = problem found, 2 = setup error.
No AI, no network except `git fetch`. Python standard library only.
"""
import argparse
import difflib
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

STATE_DIR = ".anti-sabotage"
STATE_FILE = "state.json"
LEDGER = "LEDGER.md"
__version__ = "0.1.0"
# Decode every subprocess the same way on every OS (Windows would otherwise use its code page).
TEXT = {"text": True, "encoding": "utf-8", "errors": "replace"}

LEDGER_TEMPLATE = """# LEDGER

## Goal
(one or two sentences: the result, for whom)

## Done when
- [ ] (a check anyone can run, with the command)

## Mode
default   <!-- or: deadline -->

## Budget and stop rule
(tokens or hours, the number of helpers, and when to stop and report; e.g. "2 failed tries at one step = stop")

## Locked
file | why it must not change silently | locked on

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


def find_root(start: Path) -> Path:
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=start,
                       capture_output=True, **TEXT)
    return Path(r.stdout.strip()) if r.returncode == 0 else Path(start).resolve()


def git(root: Path, *args, check=True) -> str:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, **TEXT)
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
        raise SetupError("No .anti-sabotage/state.json here. Run: anti_sabotage.py init")
    return json.loads(p.read_text(encoding="utf-8"))


def save_state(root: Path, state: dict) -> None:
    d = root / STATE_DIR
    d.mkdir(exist_ok=True)
    (d / STATE_FILE).write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def init(root: Path, base) -> dict:
    if (root / STATE_DIR / STATE_FILE).exists():
        raise SetupError("Already set up (.anti-sabotage/state.json exists). Use: anti_sabotage.py lock <files>")
    if not (root / LEDGER).exists():
        (root / LEDGER).write_text(LEDGER_TEMPLATE, encoding="utf-8")
    base_info = None
    if base:
        # Record the same ref that `git` compares against later (origin/<base> if there is one).
        base_info = {"branch": base, "commit": git(root, "rev-parse", _base_ref(root, base))}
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
            try:
                key = p.resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                raise SetupError(f"Cannot lock {rel}: it is outside the project folder {root}")
            state["locked"][key] = sha256_file(p)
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
    print(f"Set up anti-sabotage in {root}. Next: fill in LEDGER.md, then lock the goal, "
          "checks and scorer: anti_sabotage.py lock <files>")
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
          "and run the old version beside the new one. Then re-lock: anti_sabotage.py lock <file>")
    return 1


def _changed_files(root: Path, a: str, b: str) -> set:
    out = git(root, "diff", "--name-only", "-z", a, b)  # -z: raw names, not quoted
    return {name for name in out.split("\0") if name}


def _base_ref(root: Path, base: str) -> str:
    """The ref that stands for the base: origin/<base> when it exists, else the local branch."""
    remote_ref = f"origin/{base}"
    has_remote = subprocess.run(["git", "rev-parse", "--verify", "--quiet", remote_ref], cwd=root,
                                capture_output=True).returncode == 0
    return remote_ref if has_remote else base


def _uncommitted(path: Path) -> list:
    # -z: no stripping problems, no quoting of unusual file names. -uall: list files, not folders.
    r = subprocess.run(["git", "status", "--porcelain", "-z", "-uall"], cwd=path,
                       capture_output=True, **TEXT)
    entries = r.stdout.split("\0") if r.returncode == 0 else []
    names, i = [], 0
    while i < len(entries):
        entry = entries[i]
        i += 1
        if len(entry) < 4:
            continue
        status, name = entry[:2], entry[3:]
        if "R" in status or "C" in status:
            i += 1  # the next entry is the old name of a rename or copy
        if not (name == STATE_DIR or name.startswith(STATE_DIR + "/")):
            names.append(name)
    return names


def git_state(root: Path, base=None, fetch=True) -> dict:
    state = load_state(root)
    recorded_base = state.get("base") or {}
    base = base or recorded_base.get("branch")
    if not base:
        raise SetupError("No base branch. Run: anti_sabotage.py init --base main  (or pass --base)")
    if fetch:
        git(root, "fetch", "--quiet", check=False)
    ref = _base_ref(root, base)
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


def compare(root: Path, cmd: str, refs, timeout: int = 600) -> list:
    tmp = Path(tempfile.mkdtemp(prefix="anti-sabotage-"))
    made, results = [], []
    try:
        for name, ref in refs:
            wt = tmp / name
            git(root, "worktree", "add", "--detach", "--quiet", str(wt), ref)
            made.append(wt)
            try:
                # shell=True on purpose: the user writes the command as they would type it
                # (cmd.exe on Windows, sh elsewhere).
                r = subprocess.run(cmd, shell=True, cwd=wt, capture_output=True, timeout=timeout,
                                   **TEXT)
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
    # -z: names come back raw, not quoted (git quotes non-ASCII names otherwise).
    r = subprocess.run(["git", "ls-files", "-z", "-co", "--exclude-standard"], cwd=root,
                       capture_output=True, **TEXT)
    if r.returncode == 0:
        return [root / name for name in r.stdout.split("\0") if name]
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


def build_parser():
    p = argparse.ArgumentParser(prog="anti-sabotage", description=__doc__.splitlines()[0],
                                epilog="Exit codes: 0 = fine, 1 = problem found, 2 = usage or setup error.")
    p.add_argument("--version", action="version", version=f"anti-sabotage {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")
    s = sub.add_parser("init", help="create LEDGER.md and .anti-sabotage/state.json")
    s.add_argument("--base", help="branch to watch, e.g. main")
    s.set_defaults(fn=_cmd_init)
    s = sub.add_parser("lock", help="record fingerprints of files that must not change silently")
    s.add_argument("paths", nargs="+")
    s.set_defaults(fn=_cmd_lock)
    s = sub.add_parser("drift", help="did any locked file change?")
    s.set_defaults(fn=_cmd_drift)
    s = sub.add_parser("git", help="has the base moved? do my changes overlap someone else's?")
    s.add_argument("--base", help="branch to compare with (default: the one recorded at init)")
    s.add_argument("--no-fetch", action="store_true", help="skip git fetch")
    s.set_defaults(fn=_cmd_git)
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
    return p


def _safe_console():
    # A console that cannot show a character (e.g. cp1252 on Windows) prints "?" instead of crashing.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="replace")
            except (ValueError, OSError):
                pass


def main(argv=None) -> int:
    _safe_console()
    a = build_parser().parse_args(argv)
    try:
        root = find_root(Path.cwd())
        return a.fn(root, a)
    except SetupError as e:
        print(f"anti-sabotage: {e}", file=sys.stderr)
        return 2
    except FileNotFoundError as e:
        if getattr(e, "filename", None) == "git" or "git" in str(e):
            print("anti-sabotage: git was not found. Install git and make sure it is on PATH.",
                  file=sys.stderr)
            return 2
        raise


if __name__ == "__main__":
    sys.exit(main())
