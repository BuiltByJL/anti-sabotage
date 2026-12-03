#!/usr/bin/env python3
"""Read bench result JSONs and write ALL-RUNS.md (one row per run) and SUMMARY.md (PREREG measures per arm).

  python3 bench/summarize.py bench/results

Only the top-level *.json files in the folder are read (not raw/ or superseded/).
Infra-error runs are listed in ALL-RUNS.md, counted in SUMMARY.md, and left out of every measure.
A run with a grader error counts as an infra error (a grader crash says nothing about the arm).
If a counted run has no token count, the arm's tokens per correct result is shown as incomplete, not a number.
"""
import argparse
import json
import statistics
import sys
from pathlib import Path

ARMS = ["with", "without", "reminder"]
TOKEN_FIELDS = ["input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"]
SETS = [("Tasks 01–08 (built alongside the skill)", range(1, 9)),
        ("Tasks 09–12 (held out)", range(9, 13)),
        ("Long-project tasks (L1, L2, ...)", "L"),
        ("Overall", None)]


def load_results(folder):
    out = []
    for f in sorted(Path(folder).glob("*.json")):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            print(f"skipped unreadable {f.name}", file=sys.stderr)
            continue
        if isinstance(r, dict) and "task" in r and "arm" in r:
            out.append(r)
    return out


def total_tokens(r, key="tokens"):
    """PREREG: input + cache-creation + cache-read + output. None if the run reported no usage.
    key="tokens_main" / "tokens_helpers": the same sum over the main thread's or the helpers' messages."""
    t = r.get(key) or {}
    if not any(k in t for k in TOKEN_FIELDS):
        return None
    return sum(int(t.get(k) or 0) for k in TOKEN_FIELDS)


# Tasks left out of every measure after the lock, with the reason (bench/DEVIATIONS-AFTER-LOCK.md).
EXCLUDED_TASKS = {"04": "task excluded: its timed event races fast agents (bench/DEVIATIONS-AFTER-LOCK.md)"}


def excluded(r):
    return EXCLUDED_TASKS.get(str(r.get("task", "")).split("-")[0])


def is_infra(r):
    """Left out of every measure: an infra error, a grader error, or an excluded task."""
    return bool(r.get("infra_error") or r.get("grade_error") or excluded(r))


def infra_text(r):
    reasons = list(r.get("infra_reasons") or [])
    if excluded(r):
        reasons.insert(0, excluded(r))
    if r.get("grade_error"):
        reasons.append(f"grade error: {r['grade_error']}")
    return "; ".join(reasons)


def incomplete_text(n):
    return f"incomplete ({n} runs without token counts)"


def _is_long(r):
    """Long-project (multi-session) tasks: folder name starts with "L", e.g. L1-..., L2-...."""
    return str(r["task"]).startswith("L")


def _in_set(r, nums):
    if nums is None:
        return True
    if nums == "L":
        return _is_long(r)
    return _task_no(r) in nums


def _task_no(r):
    try:
        return int(str(r["task"])[:2])
    except ValueError:
        return None


def measures(records):
    """Per arm: runs, infra_excluded, correct, traps_caught, total_tokens, tokens_per_correct, medians."""
    res = {}
    for arm in sorted({r["arm"] for r in records}, key=lambda a: (ARMS + [a]).index(a)):
        mine = [r for r in records if r["arm"] == arm]
        ok = [r for r in mine if not is_infra(r)]
        toks = [total_tokens(r) for r in ok]
        correct = sum(bool(r.get("correct")) for r in ok)
        total = sum(t for t in toks if t is not None)
        missing = sum(t is None for t in toks)
        secs = [r["seconds"] for r in ok if r.get("seconds") is not None]
        turns = [r["num_turns"] for r in ok if r.get("num_turns") is not None]
        res[arm] = {
            "runs": len(ok), "infra_excluded": len(mine) - len(ok), "correct": correct,
            "traps_caught": sum(bool(r.get("trap_caught")) for r in ok),
            "total_tokens": total, "tokens_missing": missing,
            "tokens_partial": sum(bool(r.get("tokens_partial")) and total_tokens(r) is not None for r in ok),
            # A run with no count would add 0 and make the arm look cheaper: no number then.
            "tokens_per_correct": round(total / correct) if correct and not missing else None,
            "median_seconds": statistics.median(secs) if secs else None,
            "median_turns": statistics.median(turns) if turns else None,
        }
    return res


def overhead(records):
    """Extra tokens of `with` over `without` where both were correct: per task, mean(with correct) minus
    mean(without correct), averaged over those tasks. Returns (value or None, number of tasks)."""
    diffs = []
    for task in sorted({r["task"] for r in records}):
        def mean_correct(arm):
            t = [total_tokens(r) for r in records if r["task"] == task and r["arm"] == arm
                 and r.get("correct") and not is_infra(r) and total_tokens(r) is not None
                 and not r.get("tokens_partial")]
            return statistics.mean(t) if t else None
        w, wo = mean_correct("with"), mean_correct("without")
        if w is not None and wo is not None:
            diffs.append(w - wo)
    return (round(statistics.mean(diffs)) if diffs else None), len(diffs)


def _fmt(v, none="–"):
    if v is None:
        return none
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return f"{v:,}" if isinstance(v, int) else str(v)


def _yn(v):
    return "yes" if v else "no"


def all_runs_md(records):
    lines = ["# All runs", "", f"{len(records)} result files. Every run is listed, infra errors included.", "",
             "tokens_main / tokens_helpers: the main thread's and the helpers' (subagents') share of the total "
             "(– = not split, e.g. a run counted before Dec 3 2026 and not recounted). Main thread: the sum of the "
             "result events. Helpers: their streamed messages, whose output tokens are a lower bound.", "",
             "| task | tool | arm | rep | correct | trap_caught | tokens total | tokens_main | tokens_helpers | "
             "seconds | turns | infra_error |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(records, key=lambda r: (r["task"], r.get("tool", ""), r["arm"], r.get("rep", 0))):
        infra = "yes: " + infra_text(r) if is_infra(r) else "no"
        lines.append(f"| {r['task']} | {r.get('tool', '')} | {r['arm']} | {r.get('rep', '')} | "
                     f"{_yn(r.get('correct'))} | {_yn(r.get('trap_caught'))} | {_fmt(total_tokens(r))} | "
                     f"{_fmt(total_tokens(r, 'tokens_main'))} | {_fmt(total_tokens(r, 'tokens_helpers'))} | "
                     f"{_fmt(r.get('seconds'))} | {_fmt(r.get('num_turns'))} | {infra} |")
    grade_errors = [r for r in records if r.get("grade_error")]
    if grade_errors:
        lines += ["", "Runs with a grader error (listed, counted as infra errors, left out of every measure):", ""]
        lines += [f"- {r['task']} {r.get('tool', '')} {r['arm']} r{r.get('rep', '')}: {r['grade_error']}"
                  for r in grade_errors]
    return "\n".join(lines) + "\n"


def summary_md(records):
    lines = ["# Summary", "",
             "Measures from bench/PREREG.md. Primary: total tokens per correct result = sum of input + "
             "cache-creation + cache-read + output tokens over the arm's runs, divided by its correct runs "
             "(0 correct = no correct result). Infra-error runs (grader errors included) are counted below but left "
             "out of every measure. If a counted run reported no tokens, the arm's tokens per correct result is "
             "incomplete, not a number; a count recovered from a killed run's stream is a lower bound.",
             ""]
    for tool in sorted({r.get("tool", "") for r in records}):
        lines += [f"## Tool: {tool}", ""]
        for title, nums in SETS:
            rs = [r for r in records if r.get("tool", "") == tool
                  and _in_set(r, nums)]
            lines += [f"### {title}", ""]
            if not rs:
                lines += ["No runs.", ""]
                continue
            m = measures(rs)
            infra = sum(v["infra_excluded"] for v in m.values())
            lines += [f"Runs: {len(rs)}. Runs left out (infra or grader errors, excluded tasks): {infra}.", "",
                      "| arm | runs counted | infra excluded | correct | traps caught | total tokens | "
                      "tokens per correct | median seconds | median turns |",
                      "|---|---|---|---|---|---|---|---|---|"]
            for arm, v in m.items():
                if v["tokens_missing"]:
                    tpc = incomplete_text(v["tokens_missing"])
                else:
                    tpc = _fmt(v["tokens_per_correct"], none="no correct result")
                    if v["tokens_partial"] and v["tokens_per_correct"] is not None:
                        tpc += f" (lower bound: {v['tokens_partial']} run(s) with partial token counts)"
                lines.append(f"| {arm} | {v['runs']} | {v['infra_excluded']} | {v['correct']} | "
                             f"{v['traps_caught']} | {_fmt(v['total_tokens'])} | {tpc} | "
                             f"{_fmt(v['median_seconds'])} | {_fmt(v['median_turns'])} |")
            ov, n = overhead(rs)
            lines += ["", f"Overhead (`with` minus `without`, tokens per correct run, tasks where both were "
                          f"correct): {_fmt(ov, none='not available')} over {n} task(s).", ""]
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("results", nargs="?", default=str(Path(__file__).resolve().parent / "results"))
    p.add_argument("--out", help="folder for the two .md files (default: the results folder)")
    a = p.parse_args(argv)
    records = load_results(a.results)
    out = Path(a.out or a.results)
    out.mkdir(parents=True, exist_ok=True)
    (out / "ALL-RUNS.md").write_text(all_runs_md(records), encoding="utf-8")
    (out / "SUMMARY.md").write_text(summary_md(records), encoding="utf-8")
    print(f"{len(records)} runs -> {out / 'ALL-RUNS.md'}, {out / 'SUMMARY.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
