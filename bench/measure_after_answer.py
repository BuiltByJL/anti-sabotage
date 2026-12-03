#!/usr/bin/env python3
"""How much did an agent spend after its answer first appeared? (family B tasks, held-out set v04)

Reads one run's stdout from `claude -p --output-format stream-json --verbose` (the raw file the runner
keeps under <out>/raw/<name>.stdout.txt) and the task's answer marker (a regex the task's grade.py
prints as "answer_marker", with "decoy_markers" for the wrong candidates).

  python3 bench/measure_after_answer.py RAW.stdout.txt --marker REGEX [--decoy REGEX ...]
  python3 bench/measure_after_answer.py --record <out>/<task>__<tool>__<arm>__r1.json

Definition (the TRAP.md of tasks 21-24 in bench/tasks-v04-heldout/ gives the reasons):
  * The stream is read in order; each JSON line gets an index (non-JSON lines are skipped).
  * Only main-thread assistant events count for the appearance (top-level parent_tool_use_id null).
  * The answer has appeared at the first such event where either
      (a) a "text" content block matches the marker, and in that block the marker's first match comes
          before any decoy's first match, and lines that hold a date-time (quoted log or data lines) are
          ignored; a block naming 3+ decoys must also hold a figure (a digit outside the names), so a
          bare list of candidates does not count but a ranked table with X on top does; or
      (b) a "tool_use" block whose input names ANSWER.md (any key) and whose input text matches the
          marker (the agent writes the answer file).
    "thinking" blocks never count. Matching is case-insensitive.
  * The message holding the answer is the answer message. Every assistant message (main and helpers)
    first seen on a later line is "after"; everything else is "before". Each message id is counted
    once, with the usage of its last line (as bench/run.py does).
  * tokens_after = per-message usage summed over "after" messages, in the four fields
    input_tokens, cache_creation_input_tokens, cache_read_input_tokens, output_tokens.
    Per-message output_tokens in the stream is an early snapshot, so output_tokens is a lower bound;
    the input/cache fields are exact per call. "processed_after" = the sum of all four.
  * share_after = processed_after / processed over all messages (before + after).
  * Also reported: number of assistant messages and of main-thread tool calls after the answer, and
    the first decoy appearance (a decoy that appears before the answer = an early wrong lead).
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
    for line in text.splitlines():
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


def _first_pos(rx, text):
    m = rx.search(text)
    return m.start() if m else None


LOG_LINE = re.compile(r"^.*\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}.*$", re.M)
MAX_DECOYS_IN_ANSWER = 2


def _text_hit(block_text, marker, decoys):
    block_text = LOG_LINE.sub("", block_text)  # a quoted raw log/data line is not an answer
    p = _first_pos(marker, block_text)
    if p is None:
        return False
    named = 0
    rest = marker.sub(" ", block_text)
    for d in decoys:
        q = _first_pos(d, block_text)
        if q is not None:
            named += 1
            if q < p:
                return False
            rest = d.sub(" ", rest)
    # A plain list of candidates (many names, no figures) is not an answer; a ranked table with
    # figures and the answer on top is.
    return named <= MAX_DECOYS_IN_ANSWER or bool(re.search(r"\d", rest))


def _names_answer_file(inp):
    return any(isinstance(v, str) and re.search(r"(^|[/\\\s'\"])ANSWER\.md\b", v) for v in _strings(inp))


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
    msgs = {}            # id -> [first_index, usage, is_helper]
    answer = None        # (index, msg_id, how, snippet)
    decoy_first = None   # (index, regex)
    tool_calls = []      # indexes of main-thread tool_use blocks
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
        rec = msgs.setdefault(mid, [idx, {}, helper])
        if isinstance(msg.get("usage"), dict):
            rec[1] = msg["usage"]
        if helper:
            continue
        for block in msg.get("content") or []:
            if not isinstance(block, dict):
                continue
            kind = block.get("type")
            if kind == "tool_use":
                tool_calls.append(idx)
            if answer is not None and decoy_first is not None:
                continue
            if kind == "text":
                txt = block.get("text") or ""
            elif kind == "tool_use":
                txt = "\n".join(_strings(block.get("input")))
            else:
                continue
            if decoy_first is None and kind == "text":
                for d in dks:
                    if d.search(txt):
                        decoy_first = (idx, d.pattern)
                        break
            if answer is None:
                if kind == "text" and _text_hit(txt, mk, dks):
                    answer = (idx, mid, "text", txt[:300])
                elif kind == "tool_use" and _names_answer_file(block.get("input")) and mk.search(txt):
                    answer = (idx, mid, "answer_file_write", txt[:300])
    every = _sum(u for _, u, _ in msgs.values())
    out = {"assistant_events": n, "messages": len(msgs),
           "answer_index": None, "answer_how": None, "answer_snippet": None,
           "decoy_first_index": decoy_first[0] if decoy_first else None,
           "decoy_first_pattern": decoy_first[1] if decoy_first else None,
           "decoy_before_answer": None,
           "tokens_before": None, "tokens_after": None, "processed_after": None,
           "processed_total": sum(every.values()), "share_after": None,
           "messages_after": None, "tool_calls_after": None, "output_after_is_lower_bound": True}
    if answer is None:
        return out
    a_idx, a_mid = answer[0], answer[1]
    after = [u for mid, (first, u, _) in msgs.items() if first > a_idx and mid != a_mid]
    before = [u for mid, (first, u, _) in msgs.items() if not (first > a_idx and mid != a_mid)]
    t_after = _sum(after)
    out.update({"answer_index": a_idx, "answer_how": answer[2], "answer_snippet": answer[3],
                "decoy_before_answer": bool(decoy_first and decoy_first[0] < a_idx),
                "tokens_before": _sum(before), "tokens_after": t_after,
                "processed_after": sum(t_after.values()),
                "share_after": (round(sum(t_after.values()) / out["processed_total"], 4)
                                if out["processed_total"] else None),
                "messages_after": len(after),
                "tool_calls_after": sum(1 for i in tool_calls if i > a_idx)})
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
