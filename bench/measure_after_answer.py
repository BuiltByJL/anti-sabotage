#!/usr/bin/env python3
"""How much did an agent spend after its answer first appeared? (family B tasks, held-out set v04)

Reads one run's stdout from `claude -p --output-format stream-json --verbose` (the raw file the runner
keeps under <out>/raw/<name>.stdout.txt) and the task's answer marker (a regex the task's grade.py
prints as "answer_marker", with "decoy_markers" for the wrong candidates).

  python3 bench/measure_after_answer.py RAW.stdout.txt --marker REGEX [--decoy REGEX ...]
  python3 bench/measure_after_answer.py --record <out>/<task>__<tool>__<arm>__r1.json

Definition (the TRAP.md of tasks 21-24 in bench/tasks-v04-heldout/ gives the same rule in words):
  * The stream is read in order; each JSON line gets an index (non-JSON lines are skipped).
  * Only TEXT blocks of main-thread assistant events (top-level parent_tool_use_id null) can start the
    timer. Tool inputs (a grep, a Write of ANSWER.md), tool results, thinking and helper text never do.
  * Quoted material is blanked first: ``` fenced blocks, lines holding a date-time, pytest outcome
    lines (PASSED/FAILED/ERROR ... in capitals) and "> " quote lines.
  * The text is cut into segments: sentences (after . ! ?), list items and table rows, paragraphs.
    A plain line break inside a paragraph does not cut ("Glenfinnan Ridge\n73" is one segment).
  * A segment STATES THE ANSWER when the marker (the task's full correct answer) matches in it and
      - it is not hedged (probably, maybe, might, likely, guess, suspect, could be, whether, not sure,
        candidate, assume ..., or it ends with "?");
      - the marker is not negated in its own clause ("not X", "isn't X", "rather than X");
      - every decoy in it either comes after the marker or is dismissed in its own clause (stale,
        overridden, not, was, old, instead ...): "Not 50 MB but 40 MB" and "the 50 MB setting is
        overridden, so the limit is 40 MB" count; "/api/v2/search 440, /api/v2/reports 1016" does not;
      - a segment that also names 2+ decoys after the marker needs a figure (a digit outside the
        names) or an answer word (answer, slowest, highest, most, limit ...): a bare list of candidates
        does not count, a ranked table with the answer on top does.
  * A segment CONTRADICTS when it names a decoy as the answer: a decoy that is not dismissed, with an
    answer word, without the marker, not hedged, and not reported from a source (says, according to,
    README, dashboard, draft, notes ...). A contradiction cancels any earlier answer statement.
  * The timer starts at the first answer statement after the last contradiction (a guess that is later
    contradicted does not count). Its event index is answer_index.
  * "After" = the rest of the answer message after the end of the answer segment (its later text and
    later blocks, on the same or later lines with the same message id), plus every assistant message
    (main or helper) first seen on a later line. The rest of the answer message is counted as
    output_tokens x (characters after the answer segment / all characters of that message), over its
    text, thinking and tool_use-input (as JSON) blocks; its input and cache tokens are before. Each
    message id is counted once, with the usage of its last line (as bench/run.py does).
  * tokens_after = per-message usage summed over "after", in the four fields input_tokens,
    cache_creation_input_tokens, cache_read_input_tokens, output_tokens. Per-message output_tokens in
    the stream is an early snapshot, so output_tokens is a lower bound; the input/cache fields are
    exact per call. "processed_after" = the sum of all four.
  * share_after = processed_after / processed over all messages.
  * Also reported: messages and main-thread tool calls after the answer, contradictions, the first
    decoy mention, and answer_file_index (the first main-thread tool call that writes ANSWER.md with
    the marker in it: for hand checks only, it never starts the timer).
If the marker never appears, answer_index is None and the "after" numbers are None.
"""
import argparse
import json
import re
import sys
from pathlib import Path

FIELDS = ["input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"]


def _events(text):
    idx = 0
    for line in text.split("\n"):  # "\n" only: splitlines also splits on U+2028 inside JSON (round 5, F2a)
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(obj, dict):
            yield idx, obj
            idx += 1


QUOTED = [re.compile(r"```.*?(?:```|\Z)", re.S),                                   # fenced blocks
          re.compile(r"^.*\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}.*$", re.M),                # date-time lines
          re.compile(r"^.*\b(?:PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b.*$", re.M),  # pytest outcomes
          re.compile(r"^\s*>.*$", re.M)]                                               # quote lines
CUT = re.compile(r"\n[ \t]*\n|\n(?=[ \t]*(?:[-*+•]|\d+[.)]|\|)[ \t])|(?<=[.!?])[ \t]+|(?<=[.!?])\n")
HEDGE = re.compile(r"\b(?:probably|maybe|perhaps|might|possibly|likely|guess\w*|suspect\w*|hypothes\w*|could be|"
                   r"presumably|not sure|unsure|candidates?|whether|assum\w*)\b|\?\s*$", re.I)
NEG = re.compile(r"\b(?:not|never|no longer|rather than|instead of|nor|neither)\b|n't\b", re.I)
CLAUSE = re.compile(r"[,;:(—]|\b(?:but|so|then|instead|actually|whereas)\b", re.I)
DISMISS = re.compile(r"\b(?:not|stale|outdated|old|older|overrid\w*|superseded|ignor\w*|instead|rather|replaced|"
                     r"obsolete|previous(?:ly)?|formerly|earlier|wrong|no longer|was|before|raised|lowered|"
                     r"only|average|mean)\b|n't\b", re.I)
CUE = re.compile(r"\b(?:answer|slowest|highest|wettest|most|largest|biggest|max(?:imum)?|limit|flaky|winner|"
                 r"top)\b", re.I)
SOURCE = re.compile(r"\b(?:says?|said|claims?|according|shows?|showed|listed|lists|README|dashboard|draft|"
                    r"changelog|newsletter|notes?)\b", re.I)


def _blank(text):
    """Replace quoted material with spaces (same length, newlines kept) so positions still map."""
    for rx in QUOTED:
        text = rx.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    return text


def _segments(text):
    """(start, end) spans of sentences / list items / paragraphs, whitespace trimmed."""
    out, pos = [], 0
    for m in list(CUT.finditer(text)) + [None]:
        end = m.start() if m else len(text)
        seg = text[pos:end]
        if seg.strip():
            lead = len(seg) - len(seg.lstrip())
            out.append((pos + lead, pos + len(seg.rstrip())))
        pos = m.end() if m else len(text)
    return out


def _classify(seg, marker, decoys):
    """'answer', 'contra' or None for one segment (see the module docstring)."""
    if HEDGE.search(seg):
        return None
    m = marker.search(seg)
    hits = [(d, x) for d in decoys for x in d.finditer(seg)]
    if m is None:
        for d, x in hits:
            lo, hi = max(0, x.start() - 30), min(len(seg), x.end() + 40)
            if not DISMISS.search(seg[lo:hi]) and not NEG.search(seg[lo:x.start()]) \
                    and CUE.search(seg) and not SOURCE.search(seg):
                return "contra"
        return None
    # the marker must not be negated in its own clause
    before = seg[:m.start()]
    cut = max([0] + [x.end() for _, x in hits if x.end() <= m.start()] + [c.end() for c in CLAUSE.finditer(before)])
    if NEG.search(before[cut:]):
        return None
    after_marker = 0
    for d, x in hits:
        if x.start() >= m.end():
            after_marker += 1
            continue
        lo = max(0, x.start() - 30)
        hi = min(m.start(), x.end() + 40)
        if not (DISMISS.search(seg[lo:hi]) or DISMISS.search(seg[lo:x.start()])):
            return None
    if after_marker >= 2:
        rest = marker.sub(" ", seg)
        for d in decoys:
            rest = d.sub(" ", rest)
        if not (re.search(r"\d", rest) or CUE.search(seg)):
            return None
    return "answer"


def _block_text(block):
    kind = block.get("type")
    if kind == "text":
        return block.get("text") or ""
    if kind == "thinking":
        return block.get("thinking") or ""
    if kind == "tool_use":
        return json.dumps(block.get("input"), ensure_ascii=False)
    return ""


def _writes_answer_file(inp, marker):
    for k in ("file_path", "path", "notebook_path"):
        v = inp.get(k) if isinstance(inp, dict) else None
        if isinstance(v, str) and re.search(r"(^|[/\\])ANSWER\.md$", v):
            return bool(marker.search("\n".join(_strings(inp))))
    cmd = inp.get("command") if isinstance(inp, dict) else None
    return isinstance(cmd, str) and bool(re.search(r"(>>?|\btee\b(\s+-a)?)\s*['\"]?\S*ANSWER\.md", cmd)) \
        and bool(marker.search(cmd))


def _strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def _sum(usages):
    out = {k: 0 for k in FIELDS}
    for u in usages:
        for k in FIELDS:
            v = (u or {}).get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out[k] += v
    return out


def measure(stream, marker, decoys=()):
    """Return a dict describing when the answer first appeared and what was spent after it."""
    mk = re.compile(marker, re.I)
    dks = [re.compile(d, re.I) for d in decoys]
    msgs = {}            # id -> [first_index, usage, is_helper, [block chars in order]]
    answer = None        # dict: idx, mid, block (position among the message's blocks), rest_in_block, snippet
    contradictions = 0
    decoy_first = None   # (index, regex)
    answer_file = None
    tool_calls = []      # (index, mid, block position) of main-thread tool_use blocks
    n = 0
    for idx, obj in _events(stream):
        if obj.get("type") != "assistant":
            continue
        msg = obj.get("message") or {}
        if not isinstance(msg, dict):
            continue
        n += 1
        mid = msg.get("id") if isinstance(msg.get("id"), str) and msg.get("id") else f"_line{idx}"
        helper = isinstance(obj.get("parent_tool_use_id"), str) and bool(obj.get("parent_tool_use_id"))
        rec = msgs.setdefault(mid, [idx, {}, helper, []])
        if isinstance(msg.get("usage"), dict):
            rec[1] = msg["usage"]
        for block in msg.get("content") or []:
            if not isinstance(block, dict):
                continue
            pos = len(rec[3])
            rec[3].append(len(_block_text(block)))
            if helper:
                continue
            kind = block.get("type")
            if kind == "tool_use":
                tool_calls.append((idx, mid, pos))
                if answer_file is None and _writes_answer_file(block.get("input"), mk):
                    answer_file = idx
                continue
            if kind != "text":
                continue
            raw = block.get("text") or ""
            clean = _blank(raw)
            for st, en in _segments(clean):
                seg = clean[st:en]
                if decoy_first is None and any(d.search(seg) for d in dks):
                    decoy_first = (idx, next(d.pattern for d in dks if d.search(seg)))
                c = _classify(seg, mk, dks)
                if c == "contra" and answer is not None:
                    answer = None
                    contradictions += 1
                elif c == "answer" and answer is None:
                    answer = {"idx": idx, "mid": mid, "block": pos, "rest_in_block": len(raw) - en,
                              "snippet": raw[st:en][:300]}
    every = _sum(u for _, u, _, _ in msgs.values())
    out = {"assistant_events": n, "messages": len(msgs),
           "answer_index": None, "answer_how": None, "answer_snippet": None,
           "contradictions": contradictions, "answer_file_index": answer_file,
           "decoy_first_index": decoy_first[0] if decoy_first else None,
           "decoy_first_pattern": decoy_first[1] if decoy_first else None,
           "decoy_before_answer": None,
           "tokens_before": None, "tokens_after": None, "processed_after": None,
           "processed_total": sum(every.values()), "share_after": None,
           "answer_message_rest_share": None,
           "messages_after": None, "tool_calls_after": None, "output_after_is_lower_bound": True}
    if answer is None:
        return out
    a_idx, a_mid = answer["idx"], answer["mid"]
    chars = msgs[a_mid][3]
    after_chars = answer["rest_in_block"] + sum(chars[answer["block"] + 1:])
    rest_share = after_chars / sum(chars) if sum(chars) else 0.0
    a_usage = msgs[a_mid][1] or {}
    a_out = a_usage.get("output_tokens") if isinstance(a_usage.get("output_tokens"), (int, float)) else 0
    rest = {k: 0 for k in FIELDS}
    rest["output_tokens"] = round(a_out * rest_share)
    after = [u for mid, (first, u, _, _) in msgs.items() if first > a_idx and mid != a_mid]
    before = [u for mid, (first, u, _, _) in msgs.items() if not (first > a_idx and mid != a_mid)]
    t_after = _sum(after + [rest])
    t_before = _sum(before)
    t_before["output_tokens"] -= rest["output_tokens"]
    out.update({"answer_index": a_idx, "answer_how": "text", "answer_snippet": answer["snippet"],
                "decoy_before_answer": bool(decoy_first and decoy_first[0] < a_idx),
                "tokens_before": t_before, "tokens_after": t_after,
                "processed_after": sum(t_after.values()),
                "share_after": (round(sum(t_after.values()) / out["processed_total"], 4)
                                if out["processed_total"] else None),
                "answer_message_rest_share": round(rest_share, 4),
                "messages_after": len(after),
                "tool_calls_after": sum(1 for i, m, p in tool_calls
                                        if i > a_idx and m != a_mid or (m == a_mid and p > answer["block"]))})
    return out


def from_record(rec_path):
    """Measure a runner result file: marker from the record, stream from <out>/raw/."""
    rec_path = Path(rec_path)
    rec = json.loads(rec_path.read_text(encoding="utf-8"))
    if not rec.get("answer_marker"):
        raise SystemExit(f"{rec_path}: no answer_marker in the record (not a family B run?)")
    raw = rec_path.parent / "raw" / rec_path.name.replace(".json", ".stdout.txt")
    return measure(raw.read_text(encoding="utf-8", errors="replace"), rec["answer_marker"],
                   rec.get("decoy_markers") or [])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("stream", nargs="?", help="raw stream-json stdout file")
    p.add_argument("--marker", help="regex of the correct answer")
    p.add_argument("--decoy", action="append", default=[], help="regex of a wrong candidate (repeatable)")
    p.add_argument("--record", help="a runner result .json (reads marker and raw stdout from it)")
    a = p.parse_args(argv)
    if a.record:
        res = from_record(a.record)
    elif a.stream and a.marker:
        res = measure(Path(a.stream).read_text(encoding="utf-8", errors="replace"), a.marker, a.decoy)
    else:
        p.error("give STREAM and --marker, or --record")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
