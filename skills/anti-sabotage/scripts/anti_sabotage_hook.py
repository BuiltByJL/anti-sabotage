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
                                       then the sentences of past messages that state a standing rule, dated,
                                       newest last. The whole block stays within about 400 tokens. If the
                                       saved rules cannot be read, prints one line saying so.

Hook contract (https://code.claude.com/docs/en/hooks, checked 2026-12-03): the hook gets one JSON object on
stdin (common fields session_id, cwd, hook_event_name; UserPromptSubmit adds `prompt`, SessionStart adds
`source`). On exit 0, plain stdout of SessionStart and UserPromptSubmit is added as context for Claude (capped
by Claude Code at 10,000 characters). Exit 2 from UserPromptSubmit would block the prompt, and any other failure
is non-blocking, so this script always exits 0: a broken hook never blocks the session. Problems are reported,
never hidden: a systemMessage (plus a stderr line) from capture, a short stdout line from session-start.
The project folder is $CLAUDE_PROJECT_DIR (set by Claude Code), else the input's cwd.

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


def _git_run(cwd: Path, *args):
    """(returncode, stdout, stderr); None if git cannot be run at all."""
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=5)
    except FileNotFoundError:
        return None
    except (OSError, subprocess.SubprocessError) as e:
        return (-1, "", str(e))
    return (r.returncode, r.stdout, r.stderr)


def _git_out(cwd: Path, *args) -> str:
    r = _git_run(cwd, *args)
    return r[1].strip() if r and r[0] == 0 else ""


def project_dir(payload: dict) -> Path:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and Path(env).is_dir():
        return Path(env)
    cwd = Path(payload.get("cwd") or os.getcwd())
    top = _git_out(cwd, "rev-parse", "--show-toplevel")
    return Path(top) if top else cwd


def _inside_a_git_folder(root: Path) -> bool:
    return any((p / ".git").exists() for p in (root, *root.parents))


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
    return folder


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
        return False
    folder = _state_folder(root, create=True)
    with _lock(folder):
        _append_missing(Path(root, r[1].strip()), wanted, comment)
    return True


def _ensure_git_ignores(root: Path, name: str) -> None:
    """Add both state files to .git/info/exclude (local to this clone), then confirm that git ignores
    STATE_DIR/name. Raises Unsafe when that cannot be done or checked: the caller must then not write.
    Call with the state folder locked: the exclude file is read and appended under the same lock."""
    rel = f"{STATE_DIR}/{name}"
    r = _git_run(root, "rev-parse", "--show-prefix", "--git-path", "info/exclude")
    if r is None:
        if _inside_a_git_folder(root):
            raise Unsafe(f"git was not found, so it could not check that {rel} is kept out of git")
        return
    code, out, err = r
    if code != 0:
        if "not a git repository" in err.lower():
            return  # nothing to keep out of
        raise Unsafe(f"git could not check {rel} ({(err.strip().splitlines() or ['error'])[0]})")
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
    folder = _state_folder(root, create=True)
    with _lock(folder):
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
    folder = _state_folder(root, create=True)
    with _lock(folder):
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


def _is_fact(s: str, m) -> bool:
    """Does this weak rule word sit in a statement about a third-person thing ("The build always fails")?"""
    words = _clause_words(s, m.start())
    if not words:
        return False  # "Always run ...", "Use tabs, never spaces"
    if any(w in _SPEAKER for w in words):
        return False  # "We always use metric", "When you push, always ..."
    after = [w.lower() for w in _WORD.findall(s[m.end():])[:1]]
    marker = " ".join(m.group(0).lower().split())
    p0 = words[0]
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
        return True  # "Main is always protected"
    return False


def _is_rule(s: str) -> bool:
    plain = re.sub(r"\bnever\s*mind\b", "", s, flags=re.IGNORECASE)
    if _STRONG.search(plain):
        return True
    first = (_WORD.findall(plain)[:1] or [""])[0].lower()
    if first in ("keep", "stick", "prefer", "remember"):
        return True  # "Keep responses short.", "Remember that the API never returns null."
    weak = list(_WEAK.finditer(plain))
    if not weak:
        return False
    # Approved design: a question with a rule word is shown. A stray question costs little; a lost rule is a
    # false all-clear.
    if plain.rstrip(" \"')]").endswith("?"):
        return True
    if _NORMATIVE.search(plain):
        return True
    return any(not _is_fact(plain, m) for m in weak)


def rule_sentences(text: str) -> list:
    """The sentences of one message that read as a standing rule, in the user's own words. When unsure, show:
    a stray non-rule line is cheaper than a lost rule."""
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
    folder = _state_folder(root, create=True)
    with _lock(folder):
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


def _core_text() -> str:
    try:
        text = CORE.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""  # no core file: print only the rules
    if est_tokens(text) > CORE_MAX_TOKENS:
        text = _cut_middle(text, int(CORE_MAX_TOKENS * 3.5) - 20, str(CORE))
    return text


def session_text(root: Path) -> str:
    core = _core_text()
    parts = [core] if core else []
    try:
        rules, truncated = recent_standing_rules(root)
    except (Unsafe, OSError, ValueError) as e:
        reason = str(e) if isinstance(e, Unsafe) else (getattr(e, "strerror", None) or type(e).__name__)
        parts.append(f"anti-sabotage: could not read saved rules ({reason})")
        return "\n".join(parts) + "\n"
    if rules or truncated:
        head = (f"Standing rules the user gave in earlier messages (anti-sabotage; full log: {STATE_DIR}/{REQUESTS}). "
                "They still hold unless the user changed them. Re-read them before anything that cannot be undone:")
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
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("hook input is not a JSON object")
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
    except ValueError:
        payload, problem = {}, "the hook input is not a JSON object"
    root = project_dir(payload)
    if mode == "session-start":
        return session_text(root), ""
    note = "; if it gave a standing rule, record it with: rules add"
    if problem:
        return "", f"anti-sabotage: message not saved: {problem}{note}\n"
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
