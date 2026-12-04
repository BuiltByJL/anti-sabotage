#!/usr/bin/env python3
"""Re-derive the token counts of saved results from their raw stdout, with run.py's current counting.

  python3 bench/recount.py bench/results [--agents bench/agents.json]

For every top-level *.json result in the folder: reads raw/<name>.stdout.txt (a multi-session run has one
"=== session N (PROMPT) ===" header per session that ran, each followed by that session's stdout), and
rewrites tokens, tokens_main, tokens_helpers, helpers_output_lower_bound, num_turns, result_events,
tokens_partial, tokens_incomplete and tokens_incomplete_reasons (per session too), plus recounted. Prints a
MISMATCH line where the result events' sum and the main thread's per-message sum disagree on input /
cache-creation / cache-read; such a result is tokens_incomplete, and the exit code is 1 (as for a skip). Every other field is kept; correct and trap_caught are never touched.
Prints old vs new totals (input + cache-creation + cache-read + output) per file.
Refuses (exit 2, nothing rewritten) when the agents config given differs from the one a result recorded in
its experiment_parts (harness agents.json hash, or the agent's cmd): another parser config would give another
total under the same experiment_id (round 5, F4). Use --agents with the config the results were made with.
Why (Dec 3 2026): a stream can hold several `result` events plus helper (subagent) messages, and the
runner had kept only the last result event's usage.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH))
import run as bench

TAG = "2026-12-03 v4"  # v4: unknown token values (null/missing/string) flagged, never counted
HEADER = re.compile(r"=== session (\d+) \(([^\n]*?)\) ===\n")


def _total(t):
    t = t or {}
    if not any(k in t for k in bench.TOKEN_FIELDS):
        return None
    return sum(int(t.get(k) or 0) for k in bench.TOKEN_FIELDS)


def _fmt(v):
    return "–" if v is None else f"{v:,}"


def split_sessions(raw):
    """[(session number, prompt, text)] from a multi-session raw stdout."""
    parts = HEADER.split(raw)
    if parts[0].strip():
        raise ValueError("text before the first session header")
    return [(int(parts[i]), parts[i + 1], parts[i + 2]) for i in range(1, len(parts), 3)]


def recount_record(rec, raw, agent, mismatches=None):
    """Return the record with its counts re-derived from raw. Raises ValueError if raw does not fit.
    mismatches (a list), if given, gets (session or None, {field: [result events, main messages]})."""
    rec = dict(rec)
    mismatches = [] if mismatches is None else mismatches
    if "sessions" in rec:
        texts = {n: (pr, text) for n, pr, text in split_sessions(raw)}
        ran = [s for s in rec["sessions"] if not s.get("skipped")]
        if sorted(texts) != [s["session"] for s in ran]:
            raise ValueError(f"raw has sessions {sorted(texts)}, record ran {[s['session'] for s in ran]}")
        sessions = []
        for s in rec["sessions"]:
            s = dict(s)
            if not s.get("skipped"):
                pr, text = texts[s["session"]]
                if pr != s.get("prompt"):
                    raise ValueError(f"session {s['session']}: raw prompt {pr!r} != {s.get('prompt')!r}")
                c = bench._tokens_from_output(text, agent, killed=bool(s.get("timed_out")))
                if c["main_mismatch"]:
                    mismatches.append((s["session"], c["main_mismatch"]))
                s.update({k: c[k] for k in bench.COUNT_KEYS})
            sessions.append(s)
        rec["sessions"] = sessions
        rec.update(bench.combine_sessions(sessions, True))
    else:
        c = bench._tokens_from_output(raw, agent, killed=bool(rec.get("timed_out")))
        if c["main_mismatch"]:
            mismatches.append((None, c["main_mismatch"]))
        rec.update({k: c[k] for k in bench.COUNT_KEYS})
    rec["recounted"] = TAG
    return rec


def agents_sha256(agents) -> str:
    """The hash run.experiment records as experiment_parts.harness["agents.json"]."""
    return hashlib.sha256(json.dumps(agents, sort_keys=True).encode("utf-8")).hexdigest()


def config_problems(rec, agents):
    """Why this agents config is not the one the result was made with ([] = same, or nothing recorded)."""
    parts = rec.get("experiment_parts") or {}
    out = []
    want = (parts.get("harness") or {}).get("agents.json")
    if want is not None and want != agents_sha256(agents):
        out.append(f"agents config sha256 {agents_sha256(agents)[:12]} != {str(want)[:12]} recorded in the result")
    cmd = (parts.get("agent") or {}).get("cmd")
    agent = agents.get(rec.get("tool"))
    if cmd is not None and agent is not None and list(agent.get("cmd", [])) != list(cmd):
        out.append("agent cmd differs from the one recorded in the result")
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("results")
    p.add_argument("--agents", default=str(BENCH / "agents.json"))
    a = p.parse_args(argv)
    folder = Path(a.results)
    agents = json.loads(Path(a.agents).read_text(encoding="utf-8"))
    refused = []
    for f in sorted(folder.glob("*.json")):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(rec, dict) and "task" in rec and "arm" in rec:
            refused += [f"{f.name}: {p}" for p in config_problems(rec, agents)]
    if refused:
        for r in refused:
            print(f"REFUSED {r}")
        print(f"REFUSED: {a.agents} is not the agents config these results were made with; nothing was "
              "rewritten. Pass --agents with the config recorded in the results.")
        return 2
    rows, problems, mismatch_count, unknown_count = [], 0, 0, 0
    for f in sorted(folder.glob("*.json")):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            print(f"SKIP {f.name}: unreadable JSON")
            problems += 1
            continue
        if not isinstance(rec, dict) or "task" not in rec or "arm" not in rec:
            continue
        agent = agents.get(rec.get("tool"))
        if agent is None:
            print(f"SKIP {f.name}: tool {rec.get('tool')!r} not in {a.agents}")
            problems += 1
            continue
        raw_path = folder / "raw" / f"{f.stem}.stdout.txt"
        if not raw_path.exists():
            print(f"SKIP {f.name}: no raw stdout ({raw_path.name})")
            problems += 1
            continue
        try:
            mism = []
            new = recount_record(rec, raw_path.read_text(encoding="utf-8", errors="replace"), agent, mism)
        except ValueError as e:
            print(f"SKIP {f.name}: {e}")
            problems += 1
            continue
        for ses, diff in mism:
            where = f" session {ses}" if ses is not None else ""
            print(f"MISMATCH {f.stem}{where}: result events vs main messages: "
                  + ", ".join(f"{k} {a:,} vs {b:,}" for k, (a, b) in diff.items()))
            mismatch_count += 1
        unknown = [r for r in new.get("tokens_incomplete_reasons") or [] if bench.UNKNOWN in r]
        for r in unknown:
            print(f"UNKNOWN {f.stem}: {r}")
        if unknown:
            unknown_count += 1
        assert new["correct"] == rec.get("correct") and new["trap_caught"] == rec.get("trap_caught")
        f.write_text(json.dumps(new, indent=2), encoding="utf-8")
        rows.append((f.stem, _total(rec.get("tokens")), _total(new["tokens"]), _total(new["tokens_main"]),
                     _total(new["tokens_helpers"]), rec.get("num_turns"), new["num_turns"],
                     new["result_events"], new["tokens_partial"]))
    print("| file | old total | new total | main | helpers | old turns | new turns | result events | partial |")
    print("|---|---|---|---|---|---|---|---|---|")
    for name, ot, nt, m, h, otu, ntu, ev, part in rows:
        print(f"| {name} | {_fmt(ot)} | {_fmt(nt)} | {_fmt(m)} | {_fmt(h)} | {_fmt(otu)} | {_fmt(ntu)} | "
              f"{ev} | {'yes' if part else 'no'} |")
    print(f"{len(rows)} recounted, {problems} skipped, {mismatch_count} mismatch(es), "
          f"{unknown_count} with unknown token values.")
    if unknown_count:
        print("Exit 1: a token field that is missing, null or not a whole number is unknown, never 0; those "
              "results are tokens_incomplete and are lower bounds.")
    if mismatch_count:
        print("Exit 1: a mismatch means the count is not reconciled; those results are marked "
              "tokens_incomplete and are lower bounds.")
    return 1 if problems or mismatch_count or unknown_count else 0


if __name__ == "__main__":
    sys.exit(main())
