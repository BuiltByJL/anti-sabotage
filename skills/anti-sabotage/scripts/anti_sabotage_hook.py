#!/usr/bin/env python3
"""anti-sabotage hooks for Claude Code: keep the user's standing rules across sessions, with no model call.

  anti_sabotage_hook.py capture        UserPromptSubmit: append the user's message, with a UTC timestamp,
                                       to .anti-sabotage/requests.md (kept out of git). Prints nothing.
  anti_sabotage_hook.py session-start  SessionStart: print the sentences of past messages that state a
                                       standing rule (never / always / don't / must / from now on ...),
                                       dated, newest last, capped. Prints nothing when there are none.

Hook contract (https://code.claude.com/docs/en/hooks, checked 2026-12-03): the hook gets one JSON object on
stdin (common fields session_id, cwd, hook_event_name; UserPromptSubmit adds `prompt`, SessionStart adds
`source`). On exit 0, plain stdout of SessionStart and UserPromptSubmit is added as context for Claude (capped
by Claude Code at 10,000 characters). Exit 2 from UserPromptSubmit would block the prompt, so this script
always exits 0 and prints nothing on any error: a broken hook must never block or fail the session.
The project folder is $CLAUDE_PROJECT_DIR (set by Claude Code), else the input's cwd.

Python 3 standard library only. The checker's `rules` command uses the same functions.
"""
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

STATE_DIR = ".anti-sabotage"
REQUESTS = "requests.md"
RULES = "rules.md"
LOCAL_ONLY = (f"/{STATE_DIR}/{REQUESTS}", f"/{STATE_DIR}/{RULES}")
MAX_LINES = 25          # rule lines printed at session start
MAX_CHARS = 1600        # about 400 tokens
MAX_RULE_CHARS = 240    # one long sentence is cut, not dropped
MAX_MESSAGE_CHARS = 20000

_HEADER = re.compile(r"^## (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC$")
_RULE = re.compile(
    r"\b(never|always|don'?t|do not|must|mustn'?t|from now on|going forward|for all (?:the |of the |this |"
    r"future )?work|every time|each time|whenever|keep (?:it|them|all|everything|the|this|that)|make sure|"
    r"only use|only ever|at all times|under no circumstances|without asking|avoid|no more than|not allowed|"
    r"off[- ]limits|leave .{1,40} alone|remember to|forbidden|stop (?:doing|using|adding))\b",
    re.IGNORECASE)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_CODE_LINE = re.compile(r"^\s*(//|/\*|#!)|[{}]\s*$")  # code outside a ``` fence; bullets and indents are not code
_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
# A "?" sentence with a rule word is shown unless it plainly starts like a question: a question word, or a
# helping verb before a subject ("do you", "are we", "don't you"). Losing a rule costs more than showing a question.
_QUESTION_START = re.compile(
    r"^(?:(?:so|also|and|but|ok|okay|well|hey|then)\b,?\s+)?"
    r"(?:(?:what|why|how|when|where|which|who)\b"
    r"|(?:do|does|did|is|are|was|were|can|could|should|would|will|shall|may|might|have|has|had|am|"
    r"don'?t|doesn'?t|didn'?t|isn'?t|aren'?t|wasn'?t|weren'?t|can'?t|couldn'?t|shouldn'?t|wouldn'?t|"
    r"won'?t|haven'?t|hasn'?t)\s+(?:you|we|i|they|it|he|she|this|that|these|those|there|the|my|our|your)\b"
    r"(?!\s+dare\b))",
    re.IGNORECASE)


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _git_out(cwd: Path, *args) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def project_dir(payload: dict) -> Path:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and Path(env).is_dir():
        return Path(env)
    cwd = Path(payload.get("cwd") or os.getcwd())
    top = _git_out(cwd, "rev-parse", "--show-toplevel")
    return Path(top) if top else cwd


def keep_out_of_git(root: Path) -> None:
    """Add the log files to .git/info/exclude (local to this clone; no tracked file changes)."""
    rel = _git_out(root, "rev-parse", "--git-path", "info/exclude")
    if not rel:
        return
    exclude = Path(root, rel)
    have = exclude.read_text(encoding="utf-8", errors="replace").splitlines() if exclude.exists() else []
    add = [x for x in LOCAL_ONLY if x not in have]
    if add:
        exclude.parent.mkdir(parents=True, exist_ok=True)
        lines = have + ["# anti-sabotage: the user's messages and rules, local only", *add]
        exclude.write_text("\n".join(lines) + "\n", encoding="utf-8")


def capture(root: Path, message: str) -> None:
    message = message.replace("\r\n", "\n").strip()
    if not message:
        return
    if len(message) > MAX_MESSAGE_CHARS:
        message = message[:MAX_MESSAGE_CHARS] + " [cut]"
    # A line in the message that looks like an entry header would split it; indent it.
    message = "\n".join(" " + ln if _HEADER.match(ln) else ln for ln in message.split("\n"))
    folder = root / STATE_DIR
    folder.mkdir(exist_ok=True)
    path = folder / REQUESTS
    new = not path.exists()
    with open(path, "a", encoding="utf-8") as f:
        if new:
            f.write("# The user's messages, one per entry (anti-sabotage). Standing rules come from here.\n")
        f.write(f"\n## {_now()} UTC\n{message}\n")
    keep_out_of_git(root)


def read_requests(root: Path) -> list:
    """[(timestamp, text)] in the order written."""
    path = root / STATE_DIR / REQUESTS
    if not path.is_file():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = _HEADER.match(line)
        if m:
            entries.append([m.group(1), []])
        elif entries:
            entries[-1][1].append(line)
    return [(ts, "\n".join(body).strip()) for ts, body in entries]


def rule_sentences(text: str) -> list:
    """The sentences of one message that read as a standing rule, in the user's own words."""
    out, fenced = [], False
    for line in text.replace("\u2019", "'").split("\n"):
        if line.strip().startswith("```"):
            fenced = not fenced
            continue
        if fenced or _CODE_LINE.search(line):
            continue
        line = re.sub(r"^\s*(?:[-*+>]|\d+[.)])\s+", "", _TAG.sub("", line)).strip()
        for s in _SENTENCE_END.split(line):
            s = s.strip()
            question = s.endswith("?") and _QUESTION_START.match(s)  # "Never delete it, ok?" is a rule
            if len(s.split()) >= 2 and not question and _RULE.search(s):
                out.append(s)
    return out


def norm(text: str) -> str:
    return " ".join(text.lower().split()).rstrip(".!")


def _clean(text: str) -> str:
    return " ".join(text.split())


def read_rules_file(root: Path) -> list:
    """Hand-made changes: [(kind '+' or '-', timestamp, after_entries, text, user_said)]."""
    path = root / STATE_DIR / RULES
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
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


def standing_rules(root: Path) -> list:
    """[(date, text)] oldest first: rule sentences of the log plus hand-added rules, minus dropped ones.
    A rule said again after it was dropped is back."""
    events = []
    for i, (ts, text) in enumerate(read_requests(root), start=1):
        for s in rule_sentences(text):
            events.append(((i, 0), "+", ts, s, ""))
    for k, (kind, ts, after, text, said) in enumerate(read_rules_file(root)):
        events.append(((after, 1, k), kind, ts, text, said))
    events.sort(key=lambda e: e[0])
    found = {}
    for _key, kind, ts, text, said in events:
        n = norm(text)
        if kind == "+":
            found.pop(n, None)
            found[n] = (ts[:10], _clean(text))
        else:  # exactly this rule and nothing else: no other rule may be hidden without the user seeing it
            found.pop(n, None)
    return list(found.values())  # dicts keep insertion order: last said is last


def add_rule(root: Path, text: str) -> None:
    _append_rules_line(root, f"+ {_now()} UTC | after log entry {len(read_requests(root))} | {_clean(text)}")


def drop_rule(root: Path, text: str, user_said: str) -> None:
    said = _clean(user_said).replace('"', "'")
    _append_rules_line(root, f"- {_now()} UTC | after log entry {len(read_requests(root))} | {_clean(text)}"
                             f' | user said: "{said}"')


def _append_rules_line(root: Path, line: str) -> None:
    folder = root / STATE_DIR
    folder.mkdir(exist_ok=True)
    path = folder / RULES
    new = not path.exists()
    with open(path, "a", encoding="utf-8") as f:
        if new:
            f.write("# Standing rules changed by hand (anti-sabotage `rules add` / `rules drop`).\n"
                    "# + added, - dropped (with the user's words). Edit with the command, not by hand.\n")
        f.write(line + "\n")
    keep_out_of_git(root)


def _cut(text: str) -> str:
    return text if len(text) <= MAX_RULE_CHARS else text[:MAX_RULE_CHARS - 1].rstrip() + "\u2026"


def capped(rules: list, budget: int = MAX_CHARS) -> list:
    """The newest rules that fit 25 lines and the character budget, oldest first, plus a line for the rest."""
    shown, size = [], 0
    for date, text in reversed(rules):
        line = f"- [{date}] {_cut(text)}"
        if len(shown) >= MAX_LINES or size + len(line) + 1 > budget:
            break
        shown.append(line)
        size += len(line) + 1
    lines = list(reversed(shown))
    hidden = len(rules) - len(shown)
    if hidden:
        lines.append(f"({hidden} older rule sentences not shown; all are in {STATE_DIR}/{REQUESTS}.)")
    return lines


def session_text(root: Path) -> str:
    rules = standing_rules(root)
    if not rules:
        return ""
    head = (f"Standing rules the user gave in earlier messages (anti-sabotage; full log: {STATE_DIR}/{REQUESTS}). "
            "They still hold unless the user changed them. Re-read them before anything that cannot be undone:")
    return "\n".join([head, *capped(rules, MAX_CHARS - len(head))]) + "\n"


def _payload() -> dict:
    if sys.stdin is None or sys.stdin.isatty():
        return {}
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    data = json.loads(raw) if raw.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("hook input is not a JSON object")
    return data


def _main(argv: list) -> str:
    mode = argv[0] if argv else ""
    payload = _payload()
    root = project_dir(payload)
    if mode == "capture":
        prompt = payload.get("prompt")
        if isinstance(prompt, str):
            capture(root, prompt)
        return ""
    if mode == "session-start":
        return session_text(root)
    return ""


def main(argv=None) -> int:
    try:
        out = _main(sys.argv[1:] if argv is None else argv)
        if out:
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(errors="replace")
            sys.stdout.write(out)
            sys.stdout.flush()
    except BaseException:  # noqa: BLE001 - a hook must never fail the session
        pass
    return 0


if __name__ == "__main__":
    try:
        main()
    finally:
        os._exit(0)  # exit 0 even if stdout is closed; nothing left to flush
