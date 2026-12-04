#!/usr/bin/env python3
"""anti-sabotage hooks for Claude Code: keep the user's standing rules across sessions, with no model call.

  anti_sabotage_hook.py capture        UserPromptSubmit: append the user's message, with a UTC timestamp,
                                       to .anti-sabotage/requests.md. The file is kept out of git FIRST; if
                                       that cannot be done, or the file is tracked by git, a symbolic link, or
                                       outside the project, the message is not written and the warning is
                                       printed as JSON {"systemMessage": ...} on stdout (shown to the user;
                                       the prompt still goes through) and as one line on stderr. Prints
                                       nothing when the message is saved.
  anti_sabotage_hook.py session-start  SessionStart: print the skill's tiny core (core.md next to scripts/),
                                       then, only if any are saved, one short line and the sentences of past
                                       messages that state a standing rule, dated, newest last (with no rules,
                                       the core alone). The whole block stays within about 400 tokens. {check}
                                       in a core, if used, becomes the command that runs anti_sabotage.py. One line is
                                       printed for each thing that could not be done: core.md missing,
                                       unreadable or empty, the checker missing, hook input that could not be
                                       read or had no usable cwd (the rules shown are then those of the
                                       fallback folder, named), a cwd folder not found, saved rules that could
                                       not be read. The rule picker reads English only; a rule in
                                       another language is kept with the checker's `rules add`.

Hook contract (https://code.claude.com/docs/en/hooks, checked 2026-12-03): the hook gets one JSON object on
stdin (common fields session_id, cwd, hook_event_name; UserPromptSubmit adds `prompt`, SessionStart adds
`source`). On exit 0, plain stdout of SessionStart and UserPromptSubmit is added as context for Claude (capped
by Claude Code at 10,000 characters). Exit 2 from UserPromptSubmit would block the prompt, and any other failure
is non-blocking, so this script always exits 0: a broken hook never blocks the session. Problems are reported,
never hidden: a systemMessage (plus a stderr line) from capture, a short stdout line from session-start.
The project folder is $CLAUDE_PROJECT_DIR (set by Claude Code), else the input's cwd. Every git command runs
with GIT_DIR, GIT_WORK_TREE and the other repository variables removed (_GIT_ENV), so only that folder decides
which repository and exclude file are used. A refused write leaves no new .anti-sabotage folder behind.

Log format: each entry starts "## <UTC time> UTC #<n>" (n counts entries from 1; logs from v0.4.0 have no
#<n>). The number lets session start read only the end of the log and still order the hand changes in
rules.md ("after log entry <n>"). The `rules` command reads the whole log.

Python 3 standard library only; works on POSIX and Windows. The checker's `rules` command uses the same functions.
"""
import contextlib
import datetime
import json
import math
import os
import re
import shlex
import stat
import subprocess
import sys
import time
from pathlib import Path

try:
    import fcntl  # POSIX
except ImportError:  # Windows: the lock falls back to an atomic lock file
    fcntl = None

STATE_DIR = ".anti-sabotage"
REQUESTS = "requests.md"
RULES = "rules.md"
LOCAL_ONLY = (f"/{STATE_DIR}/{REQUESTS}", f"/{STATE_DIR}/{RULES}")
CORE = Path(__file__).resolve().parents[1] / "core.md"  # the skill's tiny core, printed first at session start
CHECKER = Path(__file__).resolve().parent / "anti_sabotage.py"  # {check} in the core becomes the command for this
MAX_LINES = 25            # rule lines printed at session start
MAX_TOKENS = 400          # the whole session-start block, core included (estimate: see est_tokens)
CORE_MAX_TOKENS = 200     # a core file larger than this is cut (with a marker), so rules still fit
MAX_RULE_CHARS = 240      # one long rule is shown as head + marker + tail, never silently cut
MAX_CHARS = MAX_RULE_CHARS * MAX_LINES  # kept for callers that size output in characters
MAX_MESSAGE_CHARS = 20000  # a longer message keeps its head and tail with a "[... N characters cut ...]" marker
MAX_INPUT_BYTES = 4 * 1024 * 1024  # hook input read from stdin; more than this is not saved (and says so)
TAIL_BYTES = 256 * 1024   # session start reads only this much of the end of requests.md
LOCK_WAIT = 5.0           # seconds to wait for another session's write (the hook timeout is 10)
LOCK_STALE = 15.0         # a fallback lock file older than this was left by a killed hook

_HEADER = re.compile(r"^## (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC(?: #(\d+))?$")
_HEADER_LIKE = re.compile(r"^## \d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC")
_LOG_TITLE = "# The user's messages, one per entry (anti-sabotage). Standing rules come from here.\n"


class Unsafe(Exception):
    """A state file cannot be read or written safely. The text says what is wrong and, if it can, what to do."""


# ---------- small helpers ----------

def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def est_tokens(text: str) -> int:
    """Token estimate: ASCII text at 3.5 characters per token (ceil(chars / 3.5)); every non-ASCII character
    counted as a whole token, because CJK and similar text runs close to one token per character."""
    ascii_n = sum(1 for c in text if ord(c) < 128)
    return math.ceil(ascii_n / 3.5) + (len(text) - ascii_n)


# Git variables that would point git at another repository, work tree, index or object store, or stop it from
# finding the repository above cwd. The hook works on the payload's folder only, so they are removed.
_GIT_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CEILING_DIRECTORIES")


def _git_env() -> dict:
    """os.environ without _GIT_ENV (names compared in upper case: Windows names ignore case)."""
    return {k: v for k, v in os.environ.items() if k.upper() not in _GIT_ENV}


def _git_run(cwd: Path, *args):
    """(returncode, stdout, stderr); None if git cannot be run at all. Runs with _GIT_ENV removed, so only
    the folder `cwd` decides which repository git uses."""
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=5, env=_git_env())
    except FileNotFoundError:
        return None
    except (OSError, subprocess.SubprocessError) as e:
        return (-1, "", str(e))
    return (r.returncode, r.stdout, r.stderr)


def _git_out(cwd: Path, *args) -> str:
    r = _git_run(cwd, *args)
    return r[1].strip() if r and r[0] == 0 else ""


NO_CWD = "hook input had no usable cwd"


def _is_dir(path: str) -> bool:
    try:
        return Path(path).is_dir()
    except (OSError, ValueError):  # e.g. a NUL character in the path
        return False


def _project(payload: dict):
    """(project folder, problem). problem is "" when the folder came from $CLAUDE_PROJECT_DIR or the input's
    cwd; NO_CWD when the input has no cwd string (the folder is then the process's own); "folder not found:
    <cwd>" when the cwd does not exist."""
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and _is_dir(env):
        return Path(env), ""
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd.strip():
        return Path(os.getcwd()), NO_CWD
    if not _is_dir(cwd):
        return Path(cwd), f"folder not found: {cwd}"
    top = _git_out(Path(cwd), "rev-parse", "--show-toplevel")
    return (Path(top) if top else Path(cwd)), ""


def project_dir(payload: dict) -> Path:
    return _project(payload)[0]


def _inside_a_git_folder(root: Path) -> bool:
    root = Path(root).absolute()
    return any(os.path.lexists(p / ".git") for p in (root, *root.parents))


def _unconfirmed(r, what: str) -> str:
    """Why git could not confirm that `what` is kept out of git (r: a _git_run result)."""
    if r is None:
        return f"git was not found, so it could not check that {what} is kept out of git"
    first = (r[2].strip().splitlines() or ["error"])[0]
    return f"a .git is here but git could not check that {what} is kept out of git ({first})"


# ---------- safe paths: never through a link, never outside the project ----------

def _state_folder(root: Path, create: bool) -> Path:
    root = Path(root).resolve()
    folder = root / STATE_DIR
    if os.path.islink(folder):
        raise Unsafe(f"{STATE_DIR} is a symbolic link; replace it with a real folder")
    if not os.path.lexists(folder):
        if not create:
            return folder
        try:
            os.mkdir(folder, 0o700)  # private on POSIX; Windows ignores the mode
        except FileExistsError:
            pass
        if os.path.islink(folder):
            raise Unsafe(f"{STATE_DIR} is a symbolic link; replace it with a real folder")
    if not folder.is_dir():
        raise Unsafe(f"{STATE_DIR} is not a folder")
    if folder.resolve().parent != root:
        raise Unsafe(f"{STATE_DIR} resolves outside the project")
    if create and os.name == "posix" and stat.S_IMODE(os.lstat(folder).st_mode) & 0o077:
        try:
            os.chmod(folder, 0o700)  # a folder made by an older version, or by hand: make it private
        except OSError as e:
            raise Unsafe(f"{STATE_DIR} is open to other users and could not be made private "
                         f"({e.strerror or e}); run: chmod 700 {STATE_DIR}") from None
    return folder


@contextlib.contextmanager
def _write_folder(root: Path):
    """The state folder for a write (made if missing, made private). If the write is refused or fails, a
    folder made here is removed again when it is still empty: a refusal leaves nothing behind."""
    existed = os.path.lexists(Path(root).resolve() / STATE_DIR)
    folder = _state_folder(root, create=True)
    try:
        yield folder
    except BaseException:
        if not existed:
            with contextlib.suppress(OSError):
                os.rmdir(folder)  # only an empty folder; another session's files stay
        raise


def _state_file(folder: Path, name: str) -> Path:
    """The path of a state file that is safe to open: missing, or a plain file with one link, inside folder."""
    path, rel = folder / name, f"{STATE_DIR}/{name}"
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return path
    if stat.S_ISLNK(st.st_mode):
        raise Unsafe(f"{rel} is a symbolic link; delete the link")
    if not stat.S_ISREG(st.st_mode):
        raise Unsafe(f"{rel} is not a regular file")
    if st.st_nlink > 1:
        raise Unsafe(f"{rel} has another hard link; copy it to a new file")
    if path.resolve().parent != folder.resolve():
        raise Unsafe(f"{rel} resolves outside the project")
    return path


_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_BINARY = getattr(os, "O_BINARY", 0)


def _open_append(path: Path) -> int:
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | _NOFOLLOW | _BINARY, 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
            raise Unsafe(f"{STATE_DIR}/{path.name} is not a plain file")
        if os.name == "posix" and stat.S_IMODE(st.st_mode) & 0o077:
            os.fchmod(fd, 0o600)  # a log made by an older version: make it private
    except BaseException:
        os.close(fd)
        raise
    return fd


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        n = os.write(fd, view)
        view = view[n:]


# ---------- lock: two sessions at once must not lose or mix anything ----------

@contextlib.contextmanager
def _lock(folder: Path):
    """Exclusive lock for one read-modify-write or append. fcntl on the folder (POSIX); else an atomic
    lock file (requests.md.lock), removed afterwards. Raises Unsafe if another session holds it too long."""
    deadline = time.monotonic() + LOCK_WAIT
    if fcntl is not None:
        fd = None
        try:
            fd = os.open(folder, os.O_RDONLY)
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() > deadline:
                        raise Unsafe("another session kept the log locked; try again") from None
                    time.sleep(0.01)
        except OSError:  # this file system cannot lock a folder: use the lock file below
            if fd is not None:
                os.close(fd)
            fd = None
        if fd is not None:
            try:
                yield
            finally:
                os.close(fd)  # closing releases the lock
            return
    lockfile = folder / (REQUESTS + ".lock")
    while True:
        try:
            os.close(os.open(lockfile, os.O_CREAT | os.O_EXCL | os.O_WRONLY | _NOFOLLOW, 0o600))
            break
        except FileExistsError:
            try:
                if time.time() - os.lstat(lockfile).st_mtime > LOCK_STALE:
                    os.unlink(lockfile)
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() > deadline:
                raise Unsafe(f"another session kept {STATE_DIR}/{lockfile.name} too long; try again") from None
            time.sleep(0.01)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            os.unlink(lockfile)


# ---------- git: exclusion first, then confirm git ignores the file ----------

def _ignore_escape(text: str) -> str:
    return re.sub(r"([\\*?\[])", r"\\\1", text)


def _append_missing(exclude: Path, wanted, comment: str) -> None:
    """Append the lines of `wanted` that `exclude` lacks, under one comment line. Appends only: the user's
    lines are never rewritten. Call with the state folder locked (see _lock), so two writers add each line once."""
    have = exclude.read_text(encoding="utf-8", errors="replace") if exclude.exists() else ""
    add = [w for w in wanted if w not in have.splitlines()]
    if add:
        exclude.parent.mkdir(parents=True, exist_ok=True)
        text = ("" if not have or have.endswith("\n") else "\n") + comment + "\n" + "".join(a + "\n" for a in add)
        with open(exclude, "a", encoding="utf-8", newline="\n") as f:
            f.write(text)


def add_to_git_exclude(root: Path, wanted, comment: str) -> bool:
    """Append the missing lines of `wanted` to this clone's .git/info/exclude, under the same lock the hook
    takes for its own lines (the checker's `init` uses this). False when root is not in a git repository.
    Raises Unsafe if the lock is held too long, OSError if the file cannot be written."""
    r = _git_run(root, "rev-parse", "--git-path", "info/exclude")
    if r is None or r[0] != 0 or not r[1].strip():
        if _inside_a_git_folder(root):  # a .git is here, but git could not name its exclude file
            raise Unsafe(_unconfirmed(r, "the exclude file"))
        return False
    with _write_folder(root) as folder, _lock(folder):
        _append_missing(Path(root, r[1].strip()), wanted, comment)
    return True


def _ensure_git_ignores(root: Path, name: str) -> None:
    """Add both state files to .git/info/exclude (local to this clone), then confirm that git ignores
    STATE_DIR/name. Raises Unsafe when that cannot be done or checked: the caller must then not write.
    Call with the state folder locked: the exclude file is read and appended under the same lock."""
    rel = f"{STATE_DIR}/{name}"
    r = _git_run(root, "rev-parse", "--show-prefix", "--git-path", "info/exclude")
    if r is None or r[0] != 0:
        # Nothing to keep out of only when no .git (folder or file) is here or above: git can also say "not a
        # git repository" inside a checkout (a bad GIT_DIR, a linked worktree whose admin folder moved).
        if r is not None and "not a git repository" in r[2].lower() and not _inside_a_git_folder(root):
            return
        if r is None and not _inside_a_git_folder(root):
            return
        raise Unsafe(_unconfirmed(r, rel))
    code, out, err = r
    lines = out.split("\n")
    if len(lines) < 2 or not lines[1].strip():
        raise Unsafe(f"git gave no exclude file path, so it could not check {rel}")
    prefix, exclude = lines[0].strip(), Path(root, lines[1].strip())
    wanted = [f"/{_ignore_escape(prefix)}{STATE_DIR}/{n}" for n in (REQUESTS, RULES)]
    try:
        _append_missing(exclude, wanted, "# anti-sabotage: the user's messages and rules, local only")
    except OSError as e:
        raise Unsafe(f"could not add {rel} to {lines[1].strip()} ({e.strerror or e}); add it there by hand") from None
    r = _git_run(root, "check-ignore", "-q", "--", rel)
    if r is not None and r[0] == 0:
        return
    if r is not None and r[0] == 1:
        t = _git_run(root, "ls-files", "--error-unmatch", "--", rel)
        if t is not None and t[0] == 0:
            raise Unsafe(f"{rel} is tracked by git; run: git rm --cached {rel}")
        raise Unsafe(f"git does not ignore {rel} (a .gitignore line may un-ignore it); fix the .gitignore")
    raise Unsafe(f"git could not check whether {rel} is ignored")


def keep_out_of_git(root: Path) -> None:
    """Add the state files to .git/info/exclude and confirm git ignores them (raises Unsafe if not)."""
    with _write_folder(root) as folder, _lock(folder):
        for name in (REQUESTS, RULES):
            _ensure_git_ignores(Path(root).resolve(), name)


# ---------- the log ----------

def _cut_middle(text: str, limit: int, where: str = "") -> str:
    """text, or its head and tail around a marker that says how much was cut (and where the full text is)."""
    if len(text) <= limit:
        return text
    marker_room = 80 if where else 40
    keep = max(limit - marker_room, 20)
    head, tail = keep - keep // 2, keep // 2
    n = len(text) - head - tail
    mark = f"[... {n} characters cut; full text in {where}]" if where else f"[... {n} characters cut ...]"
    return text[:head].rstrip() + " " + mark + " " + text[len(text) - tail:].lstrip()


def _cap_message(message: str) -> str:
    if len(message) <= MAX_MESSAGE_CHARS:
        return message
    head = MAX_MESSAGE_CHARS // 2
    tail = MAX_MESSAGE_CHARS - head
    n = len(message) - head - tail
    return f"{message[:head]}\n\n[... {n} characters cut ...]\n\n{message[len(message) - tail:]}"


def _read_log(path: Path, tail_bytes, need_numbers=True):
    """([(number, timestamp, text)], truncated). With tail_bytes, reads only that much of the end of the file
    and drops the partial first entry; numbers then come from the numbered headers (legacy logs: counted, but
    only if need_numbers; otherwise they only keep the order)."""
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        truncated = bool(tail_bytes) and size > tail_bytes
        if truncated:
            f.seek(size - tail_bytes)
            data = f.read(tail_bytes)
            data = data[data.find(b"\n") + 1:] if b"\n" in data else b""
        else:
            data = f.read()
    entries = []
    for line in data.decode("utf-8", errors="replace").splitlines():
        m = _HEADER.match(line)
        if m:
            entries.append([int(m.group(2)) if m.group(2) else None, m.group(1), []])
        elif entries:
            entries[-1][2].append(line)
    if not truncated:
        numbers = list(range(1, len(entries) + 1))
    else:
        known = [(i, e[0]) for i, e in enumerate(entries) if e[0] is not None]
        if known:
            i, n = known[-1]
            numbers = [n - (i - j) for j in range(len(entries))]
        else:  # a log written before entries were numbered: count every header once
            total = _count_headers(path) if need_numbers else len(entries)
            numbers = [total - (len(entries) - 1 - j) for j in range(len(entries))]
    return [(numbers[j], e[1], "\n".join(e[2]).strip()) for j, e in enumerate(entries)], truncated


_HEADER_BYTES = re.compile(rb"^## \d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC(?: #\d+)?\r?$", re.MULTILINE)


def _count_headers(path: Path) -> int:
    """Entry headers in the whole log, read in blocks (bounded memory). Only for logs written before entries
    were numbered, and only when a hand change in rules.md needs the absolute entry numbers."""
    n, carry = 0, b""
    with open(path, "rb") as f:
        while True:
            block = f.read(256 * 1024)
            if not block:
                break
            data = carry + block
            cut = data.rfind(b"\n") + 1
            n += sum(1 for _ in _HEADER_BYTES.finditer(data, 0, cut))
            carry = data[cut:]
    return n + (1 if carry and _HEADER_BYTES.fullmatch(carry) else 0)


def _log_path_for_reading(root: Path, name: str):
    folder = _state_folder(root, create=False)
    if not folder.exists():
        return None
    path = _state_file(folder, name)
    return path if path.exists() else None


def read_requests(root: Path, tail_bytes=None) -> list:
    """[(timestamp, text)] in the order written (all of it, or only the tail)."""
    path = _log_path_for_reading(root, REQUESTS)
    if path is None:
        return []
    return [(ts, text) for _n, ts, text in _read_log(path, tail_bytes)[0]]


def _last_number(root: Path) -> int:
    path = _log_path_for_reading(root, REQUESTS)
    if path is None:
        return 0
    entries, _ = _read_log(path, TAIL_BYTES)
    if entries:
        return entries[-1][0]
    return _count_headers(path)


def capture(root: Path, message: str) -> None:
    """Append one message to the log. Raises Unsafe (nothing written) if it cannot be kept private."""
    message = message.replace("\r\n", "\n").strip()
    if not message:
        return
    message = _cap_message(message)
    # A line in the message that looks like an entry header would split it; indent it.
    message = "\n".join(" " + ln if _HEADER_LIKE.match(ln) else ln for ln in message.split("\n"))
    root = Path(root).resolve()
    with _write_folder(root) as folder, _lock(folder):
        path = _state_file(folder, REQUESTS)
        _ensure_git_ignores(root, REQUESTS)  # exclusion first: no write if git would see the file
        number = _last_number(root) + 1
        fd = _open_append(path)
        try:
            new = os.fstat(fd).st_size == 0
            text = (_LOG_TITLE if new else "") + f"\n## {_now()} UTC #{number}\n{message}\n"
            _write_all(fd, text.encode("utf-8"))
        finally:
            os.close(fd)


# ---------- which sentences are standing rules ----------

# Words that make a sentence an instruction wherever they stand.
_STRONG = re.compile(
    r"\b(?:must|mustn'?t|from now on|going forward|for all (?:the |of the |this |future )?work|"
    r"keep (?:it|them|all|everything|the|this|that|to|using|each|every|my|our|your)|make sure|ensure|only use|"
    r"use only|only ever|under no circumstances|in no case|no more than|not allowed|never allowed|off[- ]limits|"
    r"leave .{1,40} alone|remember to|forbidden|prohibited|stop (?:doing|using|adding|making)|stick (?:to|with)|"
    r"as a rule|from here on|henceforth|no exceptions|without exception|for the rest of|avoid|"
    r"(?:is|are|'s)\s+(?:never|not|always)\s+(?:ok|okay|fine|acceptable|allowed|safe|appropriate)|"
    r"(?:is|are)\s+(?:never\s+|not\s+|always\s+)?to\s+be|"
    r"(?:every|each|all|any)\b[^.!?]{0,40}\b(?:needs?|should|has to|have to|requires?|is required|are required)|"
    r"(?:nothing|nobody|no one|no)\b[^.!?]{0,40}\b(?:should|shall|may|can|must|is to|are to))\b",
    re.IGNORECASE)
# Words that make an instruction only when the speaker or the listener is the subject ("Never deploy",
# "We always use metric"); with a third-person thing as subject they state a fact ("The build always fails").
_WEAK = re.compile(r"\b(?:always|never|don'?t|do not|every time|each time|whenever|at all times|throughout|"
                   r"without asking)\b", re.IGNORECASE)
_TRAILING = {"every time", "each time", "whenever", "throughout", "without asking"}
# Obligation anywhere in the sentence keeps it a rule, whatever the subject.
_NORMATIVE = re.compile(r"\b(?:should|shouldn'?t|shall|need|needs|have to|has to|required|requires?|allowed|"
                        r"permitted|supposed|ought|rule|policy|convention)\b", re.IGNORECASE)
_SPEAKER = {"i", "we", "you", "let's", "lets", "us", "please", "you'll", "we'll", "i'll", "you're", "we're",
            "i'm", "i've", "we've", "you've", "i'd", "we'd", "you'd", "u", "yourself", "me"}
_THIRD = {"the", "a", "an", "this", "that", "these", "those", "it", "it's", "its", "he", "she", "they", "they're",
          "his", "her", "their", "my", "our", "your", "some", "most", "many", "several", "both", "nothing",
          "nobody", "everything", "everyone", "everybody", "someone", "somebody", "something", "every", "each",
          "all", "he's", "she's"}
_DISCOURSE = {"ok", "okay", "so", "also", "and", "but", "btw", "then", "just", "plus", "again", "oh", "well",
              "now", "yes", "yeah", "remember", "note", "important", "rule", "hey", "hi", "please", "and,", "or"}
_IMPERATIVE = set("""use run keep make add write put leave check test commit push ask tell follow stick avoid prefer
name format document update include call set mark show give let stop start do try read note wrap sort review deploy
merge rebase build install store log print return save delete remove change edit touch open close create send sign
lint type label tag pin lock cite link list quote reply answer explain report confirm verify measure round convert
ship release fix refactor rename move copy clean squash prefix end begin finish target write treat default prefer
respond reply speak spell indent comment be have go take""".split())
_FINITE = {"is", "are", "was", "were", "has", "have", "had", "does", "did", "gets", "got", "goes", "went", "seems",
           "seemed", "can", "could", "will", "would", "isn't", "aren't", "wasn't", "doesn't", "didn't"}
_FUNCTION_END = {"to", "the", "a", "an", "and", "or", "of", "in", "on", "for", "with", "without", "from", "by", "at",
                 "that", "which", "if", "unless", "until", "before", "after", "than", "but", "not", "any", "your",
                 "my", "our", "their", "its", "is", "are", "be", "into", "onto", "never", "always", "don't", "every",
                 "each", "all", "no", "as", "so", "when", "while", "where"}
_FENCE = re.compile(r"^\s*(```|~~~)")
_QUOTE_LINE = re.compile(r"^\s*>")
_BULLET = re.compile(r"^\s*(?:[-*+\u2022]|\d+[.)])\s+")
_CODE_LINE = re.compile(r"^\s*(//|/\*|#!)|[{}]\s*$")  # code outside a fence; bullets and indents are not code
_TOOL_LINE = re.compile(  # lines printed by tools (git, npm, pytest, Python, JS), not written by the user
    r"^\s*(?:(?:error|fatal|warning|hint|usage)(?:\[\w+\])?:|ERROR\b|npm (?:ERR|WARN)!|"
    r"Traceback \(most recent call last\)|E {2,}|FAILED |\w*(?:Error|Exception)(?::|$)|at \S+ \(|"
    r"File \"[^\"]*\", line \d+)")
_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_LONG_QUOTE = re.compile(r"\"([^\"]*)\"|\u201c([^\u201d]*)\u201d")
_WORD = re.compile(r"[A-Za-z0-9_'./-]+")


def _segments(text: str) -> list:
    """The user's own lines, with hard-wrapped lines of one sentence joined. Skips fenced code, quoted lines
    ("> ..."), code lines and pasted tool output (to the end of its paragraph). A blank line or a bullet
    ends a sentence."""
    out, cur, fenced, tool_para = [], None, False, False

    def flush():
        nonlocal cur
        if cur:
            out.append(cur)
        cur = None

    for raw in text.replace("\u2019", "'").split("\n"):
        if _FENCE.match(raw):
            flush()
            fenced = not fenced
            continue
        if fenced:
            continue
        if not raw.strip():
            flush()
            tool_para = False
            continue
        if _QUOTE_LINE.match(raw) or _CODE_LINE.search(raw):
            flush()
            continue
        if tool_para or _TOOL_LINE.match(raw):
            flush()
            tool_para = True
            continue
        line = _TAG.sub("", raw)
        bullet = _BULLET.match(line)
        line = line[bullet.end():].strip() if bullet else line.strip()
        if not line:
            continue
        if bullet or cur is None or not _continues(cur, line):
            flush()
            cur = line
        else:
            cur = cur + " " + line
    flush()
    return out


def _continues(prev: str, nxt: str) -> bool:
    """Is nxt the rest of prev's sentence (a hard-wrapped line)?"""
    end = prev.rstrip(" \"')]*_")
    if not end or end[-1] in ".!?;:":
        return False
    last = end.split()[-1].lower()
    return nxt[0].islower() or last in _FUNCTION_END


def _drop_long_quotes(s: str) -> str:
    """Long quoted text (10+ words, or more than one sentence) is pasted material, not the user's own rule."""
    def repl(m):
        inner = m.group(1) if m.group(1) is not None else m.group(2)
        if len(inner.split()) >= 10 or re.search(r"[.!?]\s+\w", inner):
            return "[quoted text]"
        return m.group(0)
    return _LONG_QUOTE.sub(repl, s)


def _clause_words(s: str, start: int) -> list:
    """The words of the clause before position start (after the last , ; : or dash), discourse words dropped."""
    clause = re.split(r"[,;:\u2014\u2013(]|\s-\s", s[:start])[-1]
    words = [w.strip("'\".").lower() for w in _WORD.findall(clause)]
    words = [w for w in words if w]
    while words and words[0] in _DISCOURSE:
        words.pop(0)
    return words


def _looks_finite(w: str) -> bool:
    return w in _FINITE or bool(re.fullmatch(r"[a-z]{2,}[^su\W]s", w)) or bool(re.fullmatch(r"[a-z]{3,}ed", w))


# ---------- word classes for telling a standing rule from a report, a complaint, reassurance or a guess ----------
# English only (the whole picker is): a rule in another language is kept with `rules add`.

_PAST_IRREGULAR = set("""was were had did said told got went saw made gave took came knew thought found wrote broke ran
left sent meant heard felt lost kept brought bought caught taught fought sought built began spoke stole forgot
became chose drove ate fell flew froze grew hid held hurt let paid rode rose sang sat slept stood struck swore threw
understood woke wore won been done gone seen given taken written spoken broken forgotten chosen driven eaten fallen
""".split())
_ED_NOT_PAST = {"need", "feed", "seed", "speed", "proceed", "exceed", "succeed", "embed", "shed", "bed", "red",
                "indeed", "breed", "bleed", "heed", "weed", "deed", "reed", "greed", "shred", "led"}
_PRESENT_PERFECT = {"have", "has", "had", "i've", "we've", "you've", "they've", "i'd", "we'd", "you'd"}
# Verbs that make "Don't ..." reassurance, not a rule ("Don't worry about it").
_REASSURE = {"worry", "panic", "stress", "fret", "sweat", "apologize", "apologise", "feel"}
# A thing that happens to someone ("we always get this error"): an event verb with a trouble noun after it.
_EXPERIENCE = {"get", "gets", "getting", "see", "sees", "hit", "hits", "have", "has", "encounter", "encounters",
               "face", "faces", "receive", "receives", "notice", "notices", "run", "runs", "end", "ends", "keep"}
_TROUBLE = re.compile(r"(?:error|warning|bug|crash|problem|issue|failure|fail|exception|timeout|time-out|conflict|"
                      r"trouble|glitch|outage|segfault|panic|regression|flake|hang|freeze|leak|stall)(?:e?s)?$")
# A slip someone has (a complaint about a person, not a rule): "I always forget", "You never finish".
_LAPSE = {"forget", "forgets", "lose", "loses", "miss", "misses", "mess", "messes", "mix", "mixes", "confuse",
          "struggle", "struggles", "skip", "skips", "finish", "finishes", "listen", "listens", "read", "reads",
          "check", "checks", "test", "tests", "ask", "asks", "answer", "answers", "do", "does", "get", "gets",
          "remember", "remembers", "understand", "understands", "complete", "completes", "stop", "stops",
          "wonder", "wonders"}
# Words that turn a statement into a standing condition ("before you push", "after merging", "unless asked").
_CONDITION = re.compile(r"\b(?:before|after|when|whenever|unless|until|while|without|once|if|each time|every time)\s+"
                        r"(?:\w+ing\b|(?:you|we|i)\b(?!\s*(?:are|'re|am|'m|have|'ve|get|got)?\s*(?:done|finished|"
                        r"ready|back|happy|free|sure|through)\b)|anyone\b|anything\b|someone\b|asked\b|needed\b|"
                        r"possible\b|told\b|in doubt\b)", re.IGNORECASE)
_SCOPE = re.compile(r"\b(?:all|every|each|any|per|throughout|everywhere|entire|whole|only|anything|everything|"
                    r"anywhere|anyone|everyone|whatever|wherever|by default|in general|on (?:save|commit|push|merge|"
                    r"deploy|release|startup|every \w+)|"
                    r"generally|usually|normally|consistently|in (?:the )?future|next time|as standard|"
                    r"as a default|across the board)\b", re.IGNORECASE)
_DEICTIC = {"this", "that", "these", "those", "it", "them", "here", "above", "below", "attached", "yesterday",
            "today", "now"}
_DETERMINER = {"the", "a", "an", "this", "that", "these", "those", "my", "your", "our", "their", "his", "her", "its",
               "it", "them", "me", "us", "him", "some", "one", "to", "of", "is", "are", "was", "were", "be", "and",
               "or", "in", "on", "at", "for", "with", "from", "by", "up", "out", "it's", "what", "which", "how", "why"}
_PREPOSITION = {"in", "on", "at", "for", "with", "without", "to", "as", "by", "from", "after", "before", "under",
                "over", "into", "using", "via", "per", "across", "throughout", "like", "when", "unless", "next",
                "beside", "alongside", "near", "inside", "outside", "within", "off", "through", "about", "against",
                "between", "behind", "around", "toward", "towards", "beneath", "onto", "upon", "among"}
_ONE_OFF = {"today", "yesterday", "tonight", "tomorrow", "morning", "afternoon", "earlier", "again", "anymore",
            "still"}
_STATE = {"fine", "ok", "okay", "good", "done", "ready", "finished", "working", "there", "back", "up", "down", "live",
          "available", "fixed", "resolved", "enough", "faster", "slower", "better", "worse", "easy", "possible",
          "quick", "safe", "gone", "over", "sorted", "here", "set", "able"}
_PERCEIVE = {"see", "get", "have", "notice", "receive", "find", "hear", "be", "feel", "know", "probably"}
_HEDGE = re.compile(r"\b(?:probably|maybe|perhaps|hopefully|i think|i guess|i suppose|i bet|possibly|presumably)\b",
                    re.IGNORECASE)
_PRONOUN_SUBJECT = {"it", "that", "this", "which", "there", "everything", "something", "what", "he", "she", "they",
                    "things", "these", "those", "nothing", "it's", "that's"}
# Imperative verbs that set a standing way of working by themselves ("Use ...", "Prefer ...", "Be brief.").
_STANDING_VERBS = {"use", "prefer", "keep", "follow", "stick", "avoid", "stay", "be", "default", "treat", "spell",
                   "indent", "cite", "limit", "match", "respect", "favor", "favour", "minimize", "minimise",
                   "maximize", "maximise", "remember", "capitalize", "capitalise", "lowercase", "uppercase"}
# Imperative verbs about how something is said or written: standing when a manner follows ("Reply in French").
_MANNER_VERBS = {"reply", "respond", "speak", "answer", "talk", "write", "comment", "document", "format", "log",
                 "print", "output", "return", "report", "explain", "describe", "summarize", "summarise", "show",
                 "display", "store", "save", "name", "label", "title", "translate", "address", "word", "phrase",
                 "express", "date", "round", "sign", "prefix", "suffix", "sort", "wrap", "number", "quote"}
_TASK_VERBS = _IMPERATIVE | _MANNER_VERBS | set("""validate escape sanitize sanitise localize localise normalize
normalise trim strip align group split encode encrypt hash cache minify compress annotate mention credit attribute
notify schedule bump pin tag link squash rebase lint type declare define import export expose hide wrap""".split())
_FORMAT_WORD = re.compile(r"\b(?:in|as|using|like)\s+(?:[A-Z][\w+#-]*\b(?![./])|plain\b|simple\b|short\b|lower|upper|"
                          r"snake|camel|kebab|sentence case|title case|bullet|tables?\b|metric|imperial|british|"
                          r"american|utc|iso|the imperative|imperative|past tense|present tense|full sentences|"
                          r"one line|\w+ style\b|\w+_case|\w+-case|(?:the )?(?:first|second|third)[- ]person|(?:active|passive) voice|"
                          r"\w+ tense|\w+ mood)")
_OPENER = re.compile(r"^(?:(?:ok|okay|so|also|and|but|btw|then|just|plus|oh|well|now|hey|hi|please|kindly|"
                     r"let'?s|lets|one more thing|another thing|reminder|note)\b[\s,:;-]*)*", re.IGNORECASE)
_POLITE = re.compile(r"^(?:can|could|would|will)\s+(?:you|we|u)\s+(?:please\s+|kindly\s+|always\s+)?", re.IGNORECASE)
_NO_IDIOM = {"problem", "problems", "worries", "worry", "idea", "clue", "luck", "thanks", "thank", "way", "doubt",
             "kidding", "rush", "wonder", "offense", "offence", "pressure", "biggie", "big", "matter", "one", "sir",
             "i", "it", "you", "we", "that", "this", "not", "longer", "sorry", "need", "point", "reason", "harm",
             "comment", "change", "changes", "difference", "response", "reply", "answer", "dice", "joke", "chance",
             "hurry", "issue", "issues", "stress", "sweat", "go", "more", "nothing", "mercy", "surprise", "question",
             "questions", "rest", "time", "news", "results", "result", "output", "errors", "error", "luck"}
_MODAL = {"should", "must", "would", "could", "can", "will", "may", "might", "shall", "won't", "can't", "couldn't",
          "wouldn't", "shouldn't", "mustn't"}
_INTERJECTION = {"thanks", "thank", "great", "nice", "cool", "awesome", "perfect", "sorry", "good", "wow", "lol",
                 "cheers", "excellent", "amazing", "brilliant", "sweet", "oops", "ugh", "damn", "congrats", "welcome"}
_YES_NO = {"no", "yes", "ok", "okay", "nope", "yeah", "yep", "sure", "right", "wait", "hmm", "well", "fine"}
_SCOPE_START_VERBS = {"get", "gets", "go", "goes", "has", "have", "carry", "carries", "use", "uses", "follow",
                      "follows", "start", "starts", "end", "ends", "include", "includes", "live", "lives", "stay",
                      "stays", "need", "needs", "belong", "belongs"}
_SCOPE_START_NOT = {"good", "set", "done", "right", "fine", "clear", "okay", "ok", "the", "of", "i", "we", "you", "it",
                    "this", "that", "time", "day", "night", "week", "morning", "along", "together", "over", "in",
                    "at", "is", "was", "else", "idea", "ideas", "chance", "luck", "update", "updates", "news"}
_TRAILING_START = re.compile(r"^(?:every time|each time|whenever)\b[^,]*,\s*(.*)$", re.IGNORECASE)


def _is_past(w: str) -> bool:
    return w in _PAST_IRREGULAR or (bool(re.fullmatch(r"[a-z]{2,}ed", w)) and w not in _ED_NOT_PAST)


def _tokens(text: str) -> list:
    words = [w.strip("'\".,;:!?()").lower() for w in _WORD.findall(text)]
    return [w for w in words if w]


def _clause_after(s: str, end: int) -> list:
    """The words after position end, up to the end of that clause."""
    return _tokens(re.split(r"[,;:—–(]|\s-\s", s[end:])[0])


def _is_participle(w: str) -> bool:
    return (w in _PAST_IRREGULAR or bool(re.fullmatch(r"[a-z]{2,}(?:ed|wn)", w))
            or bool(re.fullmatch(r"[a-z]{3,}en", w)) and w not in {"often", "open", "even", "seven", "eleven", "when",
                                                                      "then", "listen", "happen", "token", "kitten"})


_BAD_STATE = {"broken", "stuck", "blocked", "crashed", "failed", "delayed", "cancelled", "canceled", "killed",
              "corrupted", "lost", "gone", "skipped", "ignored", "rejected", "flagged", "throttled", "overwritten",
              "disconnected", "timed", "wiped", "deleted", "dropped", "missed", "forgotten", "late", "slow",
              "flaky", "red", "down", "outdated", "stale", "wrong", "behind", "empty", "full"}


def _weak_cue_is_dead(s: str, m) -> bool:
    """Is this always/never/don't a report, a complaint or reassurance rather than a rule?
    "I never said that", "We always get this error", "You never finish the task", "Don't worry about it"."""
    before = _clause_words(s, m.start())
    marker = " ".join(m.group(0).lower().split())
    after = _clause_after(s, m.end())
    while after and after[0] in ("really", "even", "ever", "actually", "just", "quite", "truly", "once", "yet",
                                 "still", "again", "seem", "seems", "to", "properly", "fully"):
        after = after[1:]
    verb = after[0] if after else ""
    if before and before[-1] in _PRESENT_PERFECT:
        return True  # "I have never used it", "We've always done it this way": a report
    if verb and _is_past(verb) and not (before and before[-1] in ("is", "are", "be", "am", "'s", "'re")):
        return True  # "I never said that", "We always got ..." (not a passive: "Main is always protected")
    if marker in ("don't", "do not", "dont"):
        if (verb in _REASSURE or (verb == "be" and after[1:2] and after[1] in ("sorry", "sad", "upset", "afraid"))
                or (verb == "bother" and len(after) == 1)):
            return True  # "Don't worry about it", "Don't bother, I fixed it"
        return False
    if verb in _EXPERIENCE:
        rest = after[1:6]
        if verb in ("run", "runs") and (not rest or rest[0] != "into"):
            rest = []
        if verb in ("end", "ends") and (not rest or rest[0] != "up"):
            rest = []
        if verb == "keep" and (not rest or not rest[0].endswith("ing")):
            rest = []
        for w in rest:
            if w in ("to", "before", "after", "when", "unless", "for"):
                break
            if _TROUBLE.match(w):
                return True  # "We always get this error after upgrading"
    if before and before[-1] in _SPEAKER | {"he", "she", "they", "it"} and verb in _LAPSE:
        return True  # "I always forget ...", "You never finish the task": a slip, not a rule
    if before and before[-1] in ("you", "u") and not (_CONDITION.search(s) or _NORMATIVE.search(s)):
        return True  # "You always ...": about what happened, unless it says when ("..., before you push")
    return False


def _is_fact(s: str, m) -> bool:
    """Does this weak rule word sit in a statement about a third-person thing ("The build always fails")?"""
    words = _clause_words(s, m.start())
    marker = " ".join(m.group(0).lower().split())
    if not words:
        lead = _TRAILING_START.match(s.strip()) if marker in _TRAILING else None
        if lead:  # "Every time I run it, it crashes": the main clause after the comma decides
            main = _tokens(lead.group(1))
            while main and main[0] in _DISCOURSE:
                main = main[1:]
            if main and (main[0] in _THIRD or (len(main) > 1 and _looks_finite(main[1]) and main[0] not in _SPEAKER)):
                return True
        return False  # "Always run ...", "Use tabs, never spaces"
    if any(w in _SPEAKER for w in words):
        return False  # "We always use metric", "When you push, always ..."
    after = _tokens(s[m.end():])[:1]
    p0 = words[0]
    if (words[-1] in ("is", "are", "be", "'s") and after and _is_participle(after[0]) and after[0] not in _BAD_STATE
            and p0 not in _PRONOUN_SUBJECT):
        return False  # a passive norm: "Prices are always shown in USD", "Main is always protected"
    if p0 in _THIRD:
        return True
    if p0 in _IMPERATIVE:
        return False
    if marker in _TRAILING:
        verb = words[1] if len(words) > 1 else ""
    else:
        verb = after[0] if after else ""
    if len(words) <= 3 and verb and _looks_finite(verb):
        return True  # "CI always times out", "Postgres never returns ..."
    if len(words) <= 2 and re.fullmatch(r"[a-z]{3,}[^su\W]s", p0) and verb.isalpha():
        return True  # plural subject: "Deploys always take forever", "Tests don't run"
    if any(w in ("is", "are", "was", "were", "has", "have", "had", "been") for w in words[1:]):
        return True  # "The cache is always cold"
    return False


_GUESS_PAST = re.compile(r"\b(?:must|should|could|might|may)(?:\s+not)?\s*(?:have|'ve)\s+(?:been|\w+ed|"
                         + "|".join(sorted(_PAST_IRREGULAR)) + r")\b", re.IGNORECASE)  # not "must have alt text"
_GUESS_PRONOUN = re.compile(r"\b(?:" + "|".join(sorted(_PRONOUN_SUBJECT - {"which", "what"}, key=len, reverse=True))
                            + r")\s+must\s+be\b", re.IGNORECASE)
_GUESS_FEELING = re.compile(r"\b(?:you|we|i)\s+must\s+be\s+(?:so\s+|really\s+|very\s+)?(?:tired|joking|kidding|sick|"
                            r"bored|busy|exhausted|frustrated|confused|thinking|mistaken|new|right|wrong|wondering|"
                            r"annoyed|fed up)\b", re.IGNORECASE)


def _unspeculate(s: str) -> str:
    """s without guesses that use rule words: "It must have been the cache", "That must be why", "He must be busy"."""
    for guess in (_GUESS_PAST, _GUESS_PRONOUN, _GUESS_FEELING):
        s = guess.sub(" ", s)
    return s


def _is_plural(w: str) -> bool:
    return len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is", "'s"))


def _general(words: list, s: str, plural_alone: bool = False) -> bool:
    """Does this request hold beyond one task? A scope word ("all", "every", "by default"), a standing condition
    ("before you push", "after merging"), or a general plural object ("commit messages in English")."""
    if _SCOPE.search(s) or _CONDITION.search(s):
        return True
    if any(w in _DEICTIC for w in words):
        return False  # "this file", "the attached one", "today": one task
    if not words or words[0] in _DETERMINER:
        return False
    for i, w in enumerate(words[:3]):
        if w in _PREPOSITION or w in _DETERMINER:
            break
        if _is_plural(w):
            rest = words[i + 1:]
            if plural_alone or (rest and (rest[0] in _PREPOSITION or rest[0].endswith("ly") or rest[0] == "first")):
                return True  # "commit messages in ...", "imports alphabetically", (with a preference) "short answers"
    return False


def _modal_rule(s: str) -> bool:
    """"<thing> should/needs to/has to/ought to ...": a rule unless it is a guess, an expectation or a regret."""
    if _HEDGE.search(s):
        return False
    for m in re.finditer(r"\b(?:should|shall|ought to|needs? to|has to|have to|had better|(?:is|are) supposed to|"
                         r"(?:is|are) required to|(?:is|are) to)\b", s, re.IGNORECASE):
        subject = _clause_words(s, m.start())
        after = _clause_after(s, m.end())
        while after and after[0] in ("not", "always", "never", "really", "also", "still", "only", "ever", "all"):
            after = after[1:]
        verb = after[0] if after else ""
        if not subject or verb in ("have", "'ve", "been"):
            continue  # "Should we ...", "should have asked": a question or a regret
        if any(_is_past(w) for w in subject) and any(w in ("never", "not", "didn't", "did", "no") for w in subject):
            continue  # "I never said you should do that"
        last = subject[-1]
        if last in ("i", "we") or last in _PRONOUN_SUBJECT:
            if _general(after[1:], s[m.end():]):
                return True
            continue  # "We need to fix this bug", "This should fix the bug", "It should be fine now"
        if last in ("you", "u"):
            if verb in _PERCEIVE:
                continue  # "You should see it now"
            return True
        if verb == "be" and after[1:2] and after[1] in _STATE and len(after) <= 4:
            continue  # "The build should be done soon"
        return True
    return False


def _preference(head: str, words: list) -> bool:
    """"I prefer ...", "I'd rather ...", "I want every function to have a docstring", "We need all output in JSON"."""
    m = re.match(r"(?:i|we)(?:'d|'ll| would| really| also| do| always| generally| usually)*\s+"
                 r"(prefer|expect|want|need|like|rather|love|hate)\b\s*(.*)$", head, re.IGNORECASE)
    if not m:
        return False
    verb, rest = m.group(1).lower(), m.group(2)
    rest_words = _tokens(rest)
    if verb in ("prefer", "rather"):
        return True
    if verb == "expect":
        return bool(rest_words) and rest_words[0] not in _PRONOUN_SUBJECT | {"to", "you"}
    if rest_words[:1] == ["to"]:
        return _general(rest_words[2:], rest)  # "I want to see the diff": one task
    if re.search(r"\b(?:to (?:be|have|stay|use|follow|look|read|go|include|match|start|end|keep|get|sound))\b", rest,
                 re.IGNORECASE) and not any(w in _DEICTIC for w in rest_words):
        return True  # "I want the docs to be in Markdown"
    return _general(rest_words, rest, plural_alone=True)


def _direct_rule(s: str) -> bool:
    """A standing rule with no always/never/must: "Please keep answers short.", "Tabs, not spaces.",
    "No emojis in the UI copy.", "Dates should be ISO 8601.", "Ask me before deleting anything."."""
    text = s.strip()
    body = text.rstrip(" .!\"')]*_")
    head = _OPENER.sub("", body)
    polite = _POLITE.match(head)
    if polite:
        head = head[polite.end():]
    elif body.endswith("?"):
        return False  # a question is a rule only with a rule word (see _is_rule)
    head = head.rstrip(" ?")
    words = _tokens(head)
    if not words or (len(words) < 2 and words[0] not in _STANDING_VERBS):
        return False
    has_finite = any(w in _FINITE or w in _MODAL or _is_past(w) for w in words)
    has_subject = any(w in ("i", "you", "we", "it", "he", "she", "they", "i'm", "it's", "we're", "you're", "they're")
                      for w in words)
    # "Tabs, not spaces." / "pnpm instead of npm": a preference with no verb
    if not has_finite:
        m = re.fullmatch(r"([^,;:]{1,60}),\s*(?:and\s+|but\s+)?not\s+[^,;:]{1,60}", head, re.IGNORECASE)
        if m and m.group(1).strip().lower() not in _YES_NO:
            return True
        if (re.search(r"\b(?:instead of|rather than)\b", head, re.IGNORECASE)
                and words[0] not in _SPEAKER | _TASK_VERBS | {"try"}):  # not "Try a queue instead of polling."
            return True
    # "No emojis in the UI copy.", "Plain text in emails, no HTML." (not "No problem.", "No, the other file.")
    for m in re.finditer(r"(?:^|,\s*)no\s+([\w'-]+)", head, re.IGNORECASE):
        if not has_finite and m.group(1).lower() not in _NO_IDIOM and not polite:
            return True
    # "Max line length is 100.", "At most three retries."
    if re.match(r"(?:max|maximum|min|minimum|at most|at least|up to|limit|cap)\b", head, re.IGNORECASE):
        return True
    # "Short paragraphs, please.", "One commit per change.", "Two-space indentation everywhere."
    if (not has_finite and not has_subject and words[0] not in _SPEAKER | _YES_NO | (_DETERMINER - {"one"})
            | _INTERJECTION | _TASK_VERBS | _PRONOUN_SUBJECT
            and not (words[0] in ("all", "every", "each", "any", "only") and words[1] in _SCOPE_START_NOT)):
        if re.search(r",\s*please$", head, re.IGNORECASE) or _SCOPE.search(head):
            return True
    # "Ask me before deleting anything.", "Check with me first.", "Get my OK before merging."
    if re.search(r"\b(?:ask|check with|confirm with|talk to|speak to|consult|ping|run (?:it|this|that|them|things|"
                 r"changes|everything) (?:by|past))\s+(?:me|us)\b(?:[^.!?]{0,60}\b(?:before|first|prior to)\b)",
                 head, re.IGNORECASE) or re.search(r"\bask (?:me |us )?first\b", head, re.IGNORECASE):
        return True
    approval = r"(?:ok|okay|approval|sign-?off|go-ahead|permission|review|consent|say-so|green light)"
    if re.search(rf"\b(?:my|our)\s+{approval}\b[^.!?]{{0,40}}\b(?:before|first)\b|\bwithout (?:my|our) {approval}\b|"
                 rf"\b(?:needs?|requires?|gets?)\s+(?:my|our)\s+(?:explicit\s+|written\s+)?{approval}\b",
                 head, re.IGNORECASE):
        return True
    if _modal_rule(head):
        return True
    if _preference(head, words):
        return True
    # "We follow PEP 8.", "We deploy only on Tuesdays.": the team's way of working, in the present
    if words[0] == "we" and len(words) > 1 and not (words[1] in _FINITE or _is_past(words[1])):
        if words[1] in {"use", "follow", "prefer", "avoid", "stick", "target", "support", "write", "name", "format",
                        "indent", "squash", "rebase", "review", "document", "test", "keep", "ship"}:
            return True
        if words[1] in _TASK_VERBS and _general(words[2:], head):
            return True
    # "All dates in UTC.", "Only British spelling.", "Every function gets a docstring."
    if words[0] in ("all", "every", "each", "only", "any") and words[1] not in _SCOPE_START_NOT:
        finite = [w for w in words[1:] if (w in _FINITE or _is_past(w)) and w not in _SCOPE_START_VERBS]
        if not finite and not any(w in ("now", "anymore", "yet", "today", "yesterday", "again") for w in words):
            return True  # a fragment, or a norm verb in the present: "Each module gets its own test file."
    # "The main branch stays green.": a thing that has to stay in a state
    m = re.search(r"\b(?:stays|remains|stay|remain)\s+(\w+)", head, re.IGNORECASE)
    if (m and words[0] not in _SPEAKER | _PRONOUN_SUBJECT and m.group(1).lower() not in _BAD_STATE
            and not any(_is_past(w) or w in _ONE_OFF for w in words)):
        return True
    # "Tests go in the tests folder.": a general plural thing and where it belongs
    if (_is_plural(words[0]) and len(words) > 2 and words[1] in ("go", "belong", "live", "stay", "sit")
            and words[2] in _PREPOSITION | {"under", "next", "inside", "outside", "together"}):
        return True
    # "Units in metric.", "Code comments in English only.": a verbless norm about how things are written
    if (not has_finite and words[0] not in _SPEAKER | _YES_NO | _STANDING_VERBS | _TASK_VERBS | _DETERMINER
            and not any(w in _DEICTIC for w in words) and any(_is_plural(w) for w in words[:3])
            and (_FORMAT_WORD.search(head) or words[-1] == "only")):
        return True
    # An imperative: "Be brief.", "Use double quotes for strings.", "Capitalize all headings."
    verb, nxt = words[0], (words[1] if len(words) > 1 else "")
    if nxt in ("of", "is", "are", "was", "were", "'s", "has", "can", "will"):
        return False  # "Use of global state caused this"
    if re.search(r"\bfirst,?\s+then\b", head, re.IGNORECASE) and (verb in _TASK_VERBS | _STANDING_VERBS):
        return True  # an order of work: "Answer first, then explain."
    if verb in _STANDING_VERBS:
        return not (nxt in _DEICTIC or any(_is_past(w) or w in _ONE_OFF for w in words[1:]))
    if verb in _MANNER_VERBS and nxt not in ("a", "an") and not any(w in _DEICTIC for w in words):
        if _FORMAT_WORD.search(head):
            return True  # "Reply in French.", "Write docstrings in Google style."
        if nxt and nxt not in _DETERMINER and len(words) > 2 and words[2] in _PREPOSITION:
            return True  # "Format money with two decimals.", "Return errors as JSON."
    if verb in _TASK_VERBS or re.fullmatch(r"[a-z]{3,}(?:ize|ise|ify|ate)", verb):
        return _general(words[1:], head)
    # A verb not in the lists ("Mock external APIs in tests."): only a general plural object with a complement
    if (not has_finite and not has_subject and verb.isalpha()
            and verb not in _SPEAKER | _THIRD | _DETERMINER | _INTERJECTION | _YES_NO | _PRONOUN_SUBJECT | _FUNCTION_END
            and not _is_plural(verb)
            and not re.search(r"(?:ing|ed)$", verb) and not (nxt in _FINITE or _looks_finite(nxt))
            and not any(_TROUBLE.match(w) or w in _ONE_OFF or _is_past(w) for w in words)):
        return _general(words[1:], head)
    return False


def _is_rule(s: str) -> bool:
    plain = re.sub(r"\bnever\s*mind\b", "", s, flags=re.IGNORECASE)
    plain = _unspeculate(plain)
    if _STRONG.search(plain):
        return True
    first = (_WORD.findall(plain)[:1] or [""])[0].lower()
    if first in ("keep", "stick", "prefer", "remember"):
        return True  # "Keep responses short.", "Remember that the API never returns null."
    weak = list(_WEAK.finditer(plain))
    # Approved design: a question with a rule word is shown. A stray question costs little; a lost rule is a
    # false all-clear.
    if weak and plain.rstrip(" \"')]").endswith("?"):
        return True
    weak = [m for m in weak if not _weak_cue_is_dead(plain, m)]
    if weak:
        if _NORMATIVE.search(plain):
            return True
        if any(not _is_fact(plain, m) for m in weak):
            return True
    return _direct_rule(plain)


def rule_sentences(text: str) -> list:
    """The sentences of one message that read as a standing rule, in the user's own words. When unsure, show:
    a stray non-rule line is cheaper than a lost rule. English only: the word lists are English, so a rule in
    another language is not picked up here; keep it with the checker's `rules add`."""
    out = []
    for seg in _segments(text):
        for s in _SENTENCE_END.split(_drop_long_quotes(seg)):
            s = s.strip()
            if len(s.split()) >= 2 and _is_rule(s):
                out.append(s)
    return out


# ---------- standing rules: the log's rule sentences plus hand changes ----------

def norm(text: str) -> str:
    return " ".join(text.lower().split()).rstrip(".!")


def _clean(text: str) -> str:
    return " ".join(text.split())


def read_rules_file(root: Path) -> list:
    """Hand-made changes: [(kind '+' or '-', timestamp, after_entries, text, user_said)]."""
    path = _log_path_for_reading(root, RULES)
    if path is None:
        return []
    out = []
    with open(path, "rb") as f:
        lines = f.read().decode("utf-8", errors="replace").splitlines()
    for line in lines:
        if line[:2] not in ("+ ", "- "):
            continue
        said = ""
        body = line[2:]
        if line[0] == "-" and ' | user said: "' in body:
            body, said = body.rsplit(' | user said: "', 1)
            said = said[:-1] if said.endswith('"') else said
        parts = body.split(" | ", 2)
        if len(parts) != 3:
            continue
        ts, after, text = parts
        m = re.fullmatch(r"after log entry (\d+)", after)
        if not m:
            continue
        out.append((line[0], ts.replace(" UTC", ""), int(m.group(1)), text, said))
    return out


def _standing(root: Path, tail_bytes=None):
    """([(date, text)] oldest first, truncated). A rule said again after it was dropped is back."""
    changes = read_rules_file(root)
    path = _log_path_for_reading(root, REQUESTS)
    entries, truncated = _read_log(path, tail_bytes, bool(changes)) if path is not None else ([], False)
    events = []
    for num, ts, text in entries:
        for s in rule_sentences(text):
            events.append(((num, 0), "+", ts, s))
    for k, (kind, ts, after, text, _said) in enumerate(changes):
        events.append(((after, 1, k), kind, ts, text))
    events.sort(key=lambda e: e[0])
    found = {}
    for _key, kind, ts, text in events:
        n = norm(text)
        found.pop(n, None)  # a drop removes exactly this rule and nothing else
        if kind == "+":
            found[n] = (ts[:10], _clean(text))
    return list(found.values()), truncated  # dicts keep insertion order: last said is last


def standing_rules(root: Path, tail_bytes=None) -> list:
    """[(date, text)] oldest first: rule sentences of the log plus hand-added rules, minus dropped ones."""
    return _standing(root, tail_bytes)[0]


def recent_standing_rules(root: Path):
    """([(date, text)], truncated): standing rules from only the last TAIL_BYTES of the log (bounded work),
    as session start reads them. truncated says older messages were not read; capped() then says so."""
    return _standing(root, TAIL_BYTES)


def add_rule(root: Path, text: str) -> None:
    _append_rules_line(root, lambda n: f"+ {_now()} UTC | after log entry {n} | {_clean(text)}")


def drop_rule(root: Path, text: str, user_said: str) -> None:
    said = _clean(user_said).replace('"', "'")
    _append_rules_line(root, lambda n: f"- {_now()} UTC | after log entry {n} | {_clean(text)}"
                                       f' | user said: "{said}"')


def _append_rules_line(root: Path, make_line) -> None:
    root = Path(root).resolve()
    with _write_folder(root) as folder, _lock(folder):
        path = _state_file(folder, RULES)
        _ensure_git_ignores(root, RULES)
        line = make_line(_last_number(root))
        fd = _open_append(path)
        try:
            head = ("# Standing rules changed by hand (anti-sabotage `rules add` / `rules drop`).\n"
                    "# + added, - dropped (with the user's words). Edit with the command, not by hand.\n")
            new = os.fstat(fd).st_size == 0
            _write_all(fd, ((head if new else "") + line + "\n").encode("utf-8"))
        finally:
            os.close(fd)


# ---------- what session start prints ----------

RULES_HEAD = "Standing rules from the user (re-read before anything that cannot be undone):"


def _rule_line(date: str, text: str, limit: int = MAX_RULE_CHARS) -> str:
    return f"- [{date}] {_cut_middle(text, limit, f'{STATE_DIR}/{REQUESTS} or {RULES}')}"


def _more_line(hidden: int, truncated: bool) -> str:
    where = f"see {STATE_DIR}/{REQUESTS}"
    if truncated and hidden:
        return f"({hidden} older rules not shown, and messages before the last {TAIL_BYTES // 1024} KB were not read; {where}.)"
    if truncated:
        return f"(Messages before the last {TAIL_BYTES // 1024} KB were not read; older rules may be there; {where}.)"
    return f"({hidden} older rules not shown; {where}.)"


def capped(rules: list, budget: int = MAX_TOKENS, truncated: bool = False) -> list:
    """The newest rules that fit MAX_LINES lines and `budget` tokens (est_tokens), oldest first, plus a line
    for the rest. A rule too long for the room left is shown cut (head, marker, tail), never silently."""
    reserve = est_tokens(_more_line(len(rules), True)) + 1
    shown, used = [], 0
    for date, text in reversed(rules):
        if len(shown) >= MAX_LINES:
            break
        line = _rule_line(date, text)
        room = budget - reserve - used
        if est_tokens(line) + 1 > room:
            if shown:
                break
            limit = int((room - 1) * 3.5) - len(date) - 6  # the newest rule always shows, cut to fit
            if limit < 120:
                break
            line = _rule_line(date, text, limit)
            while est_tokens(line) + 1 > room and limit > 120:  # non-ASCII text: shrink until it fits
                limit = int(limit * 0.8)
                line = _rule_line(date, text, limit)
        shown.append(line)
        used += est_tokens(line) + 1
    lines = list(reversed(shown))
    hidden = len(rules) - len(shown)
    if hidden or truncated:
        lines.append(_more_line(hidden, truncated))
    return lines


def checker_command(windows=None) -> str:
    """The exact command that runs this plugin's checker, path quoted. POSIX: python3, as hooks.json runs the
    hook. Windows: the Python running this hook (sys.executable), quoted, since python3 may not be on PATH."""
    windows = os.name == "nt" if windows is None else windows
    path = str(CHECKER)
    if windows:
        return f'"{sys.executable}" "{path}"'
    if any(c in path for c in '"$`\\'):  # characters a POSIX shell still reads inside double quotes
        return "python3 " + shlex.quote(path)
    return f'python3 "{path}"'


def _core_text():
    """(core text, notes): the core with {check} filled in, and one line for each thing that could not be done."""
    try:
        text = CORE.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return "", [f"anti-sabotage: core text missing ({CORE})"]
    if not text:
        return "", [f"anti-sabotage: core text empty ({CORE})"]
    notes = []
    if "{check}" in text:
        text = text.replace("{check}", checker_command())
        if not CHECKER.is_file():
            notes.append(f"anti-sabotage: checker missing ({CHECKER}); copy the whole scripts/ folder")
    if est_tokens(text) > CORE_MAX_TOKENS:
        text = _cut_middle(text, int(CORE_MAX_TOKENS * 3.5) - 20, str(CORE))
    return text, notes


def session_text(root: Path, input_problem: str = "", folder_problem: str = "") -> str:
    """What session start prints: the core, a line for each problem, then, only when rules are saved, RULES_HEAD
    and the standing rules (capped). folder_problem: from _project (no usable cwd, or the folder not found)."""
    core, notes = _core_text()
    if input_problem:
        notes.append(f"anti-sabotage: hook input could not be read ({input_problem}); rules shown for {root}")
    elif folder_problem:
        shown = f"; rules shown for {root}" if _is_dir(str(root)) else ""
        notes.append(f"anti-sabotage: {folder_problem}{shown}")
    parts = ([core] if core else []) + notes
    try:
        rules, truncated = recent_standing_rules(root)
    except (Unsafe, OSError, ValueError) as e:
        reason = str(e) if isinstance(e, Unsafe) else (getattr(e, "strerror", None) or type(e).__name__)
        parts.append(f"anti-sabotage: could not read saved rules ({reason})")
        return "\n".join(parts) + "\n"
    if rules or truncated:  # no rules saved: nothing about rules is printed (this text is paid on every turn)
        head = RULES_HEAD
        budget = MAX_TOKENS - sum(est_tokens(p) + 1 for p in parts) - est_tokens(head) - 1
        parts += [head, *capped(rules, budget, truncated)]
    return "\n".join(parts) + "\n" if parts else ""


# ---------- entry point ----------

class _TooBig(Exception):
    pass


def _payload() -> dict:
    if sys.stdin is None or sys.stdin.isatty():
        return {}
    raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        raise _TooBig()
    text = raw.decode("utf-8", errors="replace")
    try:
        data = json.loads(text) if text.strip() else {}
    except ValueError:
        raise ValueError("not valid JSON") from None
    if not isinstance(data, dict):
        raise ValueError(f"a JSON {type(data).__name__}, not an object")
    return data


def _main(argv: list):
    """(stdout text, stderr text)."""
    mode = argv[0] if argv else ""
    if mode not in ("capture", "session-start"):
        return "", f"anti-sabotage: unknown hook mode {mode!r}; expected capture or session-start\n"
    try:
        payload, problem = _payload(), ""
    except _TooBig:
        payload, problem = {}, f"the hook input is over {MAX_INPUT_BYTES // (1024 * 1024)} MB"
    except ValueError as e:
        payload, problem = {}, f"the hook input is {e}"
    root, where = _project(payload)
    if mode == "session-start":
        return session_text(root, problem.replace("the hook input is ", "", 1), where), ""
    note = "; if it gave a standing rule, record it with: rules add"
    if problem or where:
        return "", f"anti-sabotage: message not saved: {problem or where}{note}\n"
    prompt = payload.get("prompt")
    if not isinstance(prompt, str):
        return "", "anti-sabotage: message not saved: the hook input has no prompt\n"
    try:
        capture(root, prompt)
    except Unsafe as e:
        return "", f"anti-sabotage: message not saved: {e}\n"
    except OSError as e:
        return "", f"anti-sabotage: message not saved: {e.strerror or e} ({STATE_DIR}/{REQUESTS})\n"
    return "", ""


def _emit(stream, text: str) -> None:
    if not text or stream is None:
        return
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(errors="replace")
    stream.write(text)
    stream.flush()


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        out, err = _main(argv)
    except BaseException as e:  # noqa: BLE001 - a hook must never fail the session, nor fail silently
        what = f"{type(e).__name__}: {e}"[:200]
        if argv and argv[0] == "session-start":
            out, err = f"anti-sabotage: could not read saved rules ({what})\n", ""
        else:
            out, err = "", f"anti-sabotage: message not saved ({what})\n"
    if argv and argv[0] == "capture" and err and not out:
        # Docs (https://code.claude.com/docs/en/hooks, checked 2026-12-03): "Claude never sees stderr from a hook
        # that exits 0", and "To surface a message to the user on any platform, return `systemMessage` in JSON
        # output." The JSON output table: "`systemMessage` | none | Warning message shown to the user", and
        # UserPromptSubmit: "All JSON output fields are available." So the warning also goes to stdout as one
        # JSON object with only systemMessage: no "decision" or "continue", so the prompt is not blocked.
        # stderr keeps the line for the debug log.
        out = json.dumps({"systemMessage": err.strip()}) + "\n"
    for stream, text in ((sys.stdout, out), (sys.stderr, err)):
        try:
            _emit(stream, text)
        except BaseException:  # noqa: BLE001 - a closed stream must not turn into a failed hook
            pass
    return 0


if __name__ == "__main__":
    try:
        main()
    finally:
        os._exit(0)  # exit 0 even if stdout is closed; nothing left to flush
