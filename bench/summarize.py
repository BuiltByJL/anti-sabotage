#!/usr/bin/env python3
"""Read bench result JSONs and write ALL-RUNS.md (one row per run) and SUMMARY.md (PREREG measures per arm).

  python3 bench/summarize.py bench/results

Only the top-level *.json files in the folder are read (not raw/ or superseded/).
Infra-error runs are listed in ALL-RUNS.md, counted in SUMMARY.md, and left out of every measure.
A run with a grader error counts as an infra error (a grader crash says nothing about the arm).
If a counted run has no token count, the arm's tokens per correct result is shown as incomplete, not a number.
A run whose count is a lower bound (tokens_incomplete, tokens_partial, or helpers_output_lower_bound) makes
its cell a lower bound, shown "≥ N" and counted in its own column.
Results of different experiments (experiment_id) are never combined: the script stops with the ids.
Duplicate runs and missing task/arm/rep cells are reported in SUMMARY.md.

  python3 bench/summarize.py bench/results --claim 17,18,19 [--claim-boot 10000] [--claim-seed N]

prints, as JSON, per arm total tokens / correct runs over the given tasks and the ratio `with` / each control
with a 95% bootstrap interval that resamples whole tasks, then matched three-arm blocks within each task.
"""
import argparse
import json
import math
import random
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
    """Left out of every measure: an infra error, a grader error, an unknown grade, or an excluded task."""
    return bool(r.get("infra_error") or r.get("grade_error") or excluded(r) or r.get("correct") is None)


def infra_text(r):
    reasons = list(r.get("infra_reasons") or [])
    if excluded(r):
        reasons.insert(0, excluded(r))
    if r.get("grade_error"):
        reasons.append(f"grade error: {r['grade_error']}")
    if r.get("correct") is None and not reasons:
        reasons.append("grade unknown")
    return "; ".join(reasons)


def tokens_incomplete(r):
    """The run's count is not complete: no count at all, or flagged incomplete / partial (a lower bound)."""
    return total_tokens(r) is None or bool(r.get("tokens_incomplete") or r.get("tokens_partial"))


def helpers_lower_bound(r):
    """The run's helper (subagent) output tokens are a snapshot, so its total is a lower bound."""
    return bool(r.get("helpers_output_lower_bound"))


# ---------- one experiment, duplicates, missing cells ----------

NO_ID = "no experiment_id"


def experiment_ids(records):
    return sorted({r.get("experiment_id") or NO_ID for r in records})


def mixed_experiments_error(records):
    """None if every record has the same experiment_id (or none has one), else the error text."""
    ids = experiment_ids(records)
    if len(ids) <= 1:
        return None
    counts = {i: sum((r.get("experiment_id") or NO_ID) == i for r in records) for i in ids}
    return ("Results of different experiments are never combined. experiment_ids found: "
            + "; ".join(f"{i} ({n} result(s))" for i, n in counts.items())
            + ". Summarize each experiment's folder on its own.")


def duplicates(records):
    """[(task, tool, arm, rep, count)] for every run that appears more than once."""
    seen = {}
    for r in records:
        k = (r["task"], r.get("tool", ""), r["arm"], r.get("rep"))
        seen[k] = seen.get(k, 0) + 1
    return sorted(k + (n,) for k, n in seen.items() if n > 1)


def missing_cells(records):
    """[(task, tool, arm, rep)] with no result, per tool over its tasks x arms seen x reps 1..max rep."""
    out = []
    for tool in sorted({r.get("tool", "") for r in records}):
        mine = [r for r in records if r.get("tool", "") == tool]
        have = {(r["task"], r["arm"], r.get("rep")) for r in mine}
        reps = [r.get("rep") for r in mine if isinstance(r.get("rep"), int)]
        arms = sorted({r["arm"] for r in mine}, key=lambda a: (ARMS + [a]).index(a))
        for task in sorted({r["task"] for r in mine}):
            for arm in arms:
                for rep in range(1, (max(reps) if reps else 0) + 1):
                    if (task, arm, rep) not in have:
                        out.append((task, tool, arm, rep))
    return out


def data_check_md(records):
    ids = experiment_ids(records)
    lines = ["## Data checks", "",
             f"Experiment id: {ids[0] if ids else 'none'}" + (" (results from before v0.4 carry no id)"
                                                             if ids == [NO_ID] else ""), ""]
    dup = duplicates(records)
    lines.append("Duplicate runs: " + ("none." if not dup else
                                       "; ".join(f"{t} {tl} {a} r{rp} x{n}" for t, tl, a, rp, n in dup)))
    miss = missing_cells(records)
    lines.append("Missing cells (task, arm, rep with no result): " + ("none." if not miss else
                 f"{len(miss)}: " + "; ".join(f"{t} {tl} {a} r{rp}" for t, tl, a, rp in miss)))
    return lines + [""]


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
        correct = sum(r.get("correct") is True for r in ok)
        total = sum(t for t in toks if t is not None)
        missing = sum(t is None for t in toks)
        secs = [r["seconds"] for r in ok if r.get("seconds") is not None]
        turns = [r["num_turns"] for r in ok if r.get("num_turns") is not None]
        incomplete = sum(tokens_incomplete(r) for r in ok)
        helpers = sum(helpers_lower_bound(r) for r in ok)
        res[arm] = {
            "runs": len(ok), "infra_excluded": len(mine) - len(ok), "correct": correct,
            "traps_caught": sum(r.get("trap_caught") is True for r in ok),
            "total_tokens": total, "tokens_missing": missing,
            "tokens_partial": sum(bool(r.get("tokens_partial")) and total_tokens(r) is not None for r in ok),
            "tokens_incomplete": incomplete, "helpers_lower_bound": helpers,
            "lower_bound": bool(incomplete or helpers),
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
                 and r.get("correct") is True and not is_infra(r) and not tokens_incomplete(r)]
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
    return "unknown" if v is None else ("yes" if v else "no")


def tpc_text(v):
    """tokens per correct for a measures() entry: a number, "≥ number (lower bound: ...)", or a label."""
    if v["tokens_missing"]:
        return incomplete_text(v["tokens_missing"])
    if v["tokens_per_correct"] is None:
        return "no correct result"
    text = _fmt(v["tokens_per_correct"])
    if v["lower_bound"]:
        why = []
        if v["tokens_incomplete"]:
            why.append(f"{v['tokens_incomplete']} run(s) with incomplete tokens")
        if v["helpers_lower_bound"]:
            why.append(f"{v['helpers_lower_bound']} run(s) with helper output undercounted")
        text = f"≥ {text} (lower bound: {', '.join(why)})"
    return text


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
             "incomplete, not a number. A cell with a run whose count is incomplete (killed, no result event, a "
             "result event without usage, a mismatch) or whose helper output is undercounted is a lower bound, "
             "shown \"≥\".",
             ""] + data_check_md(records)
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
                      "tokens per correct | runs with incomplete tokens | runs with helper lower bound | "
                      "median seconds | median turns |",
                      "|---|---|---|---|---|---|---|---|---|---|---|"]
            for arm, v in m.items():
                tot = ("≥ " if v["lower_bound"] else "") + _fmt(v["total_tokens"])
                lines.append(f"| {arm} | {v['runs']} | {v['infra_excluded']} | {v['correct']} | "
                             f"{v['traps_caught']} | {tot} | {tpc_text(v)} | {v['tokens_incomplete']} | "
                             f"{v['helpers_lower_bound']} | "
                             f"{_fmt(v['median_seconds'])} | {_fmt(v['median_turns'])} |")
            ov, n = overhead(rs)
            lines += ["", f"Overhead (`with` minus `without`, tokens per correct run, tasks where both were "
                          f"correct; runs with incomplete tokens left out): {_fmt(ov, none='not available')} "
                          f"over {n} task(s).", ""]
        mine = [r for r in records if r.get("tool", "") == tool]
        lines += ["### Per task and arm", "",
                  "| task | arm | runs counted | correct | total tokens | tokens per correct | "
                  "runs with incomplete tokens | runs with helper lower bound |",
                  "|---|---|---|---|---|---|---|---|"]
        for task in sorted({r["task"] for r in mine}):
            for arm, v in measures([r for r in mine if r["task"] == task]).items():
                tot = ("≥ " if v["lower_bound"] else "") + _fmt(v["total_tokens"])
                lines.append(f"| {task} | {arm} | {v['runs']} | {v['correct']} | {tot} | {tpc_text(v)} | "
                             f"{v['tokens_incomplete']} | {v['helpers_lower_bound']} |")
        lines.append("")
    return "\n".join(lines) + "\n"


# ---------- claim ratios for the pre-registration (computed, not judged) ----------

CLAIM_SEED = 20261203  # = schedule.PREREG_SEED


def _num(x):
    """JSON-safe float: inf -> "inf"."""
    if x is None:
        return None
    return "inf" if math.isinf(x) else x


def _ratio(tw, cw, tc, cc):
    """(tw/cw) / (tc/cc), with zero correct = infinitely expensive; nan when undefined."""
    if cw == 0 and cc == 0:
        return float("nan")
    if cw == 0:
        return float("inf")
    if cc == 0:
        return 0.0
    a, b = tw / cw, tc / cc
    if b == 0:
        return float("nan") if a == 0 else float("inf")
    return a / b


def claim_ratios(records, tasks=None, treatment="with", controls=("without", "reminder"), n_boot=10000,
                 seed=CLAIM_SEED, alpha=0.05, helpers_unresolved=False):
    """Per arm: total tokens over all counted runs (failed runs and helpers included) / correct runs, and the
    ratio treatment / each control with a (1 - alpha) percentile bootstrap interval. The bootstrap resamples
    whole tasks with replacement, then, within each drawn task, its matched blocks (one run per arm with the
    same rep) with replacement; seeded, so deterministic. Only complete blocks are used (every arm has
    exactly one counted run); the others are listed in blocks_dropped.

    A ratio is "unresolved" (point and interval None, reasons given) when either arm has zero correct runs,
    when any task/arm cell of either arm has a run with incomplete tokens, when no block is complete, or
    when some bootstrap draw has zero correct in both arms. helpers_unresolved=True also makes cells with
    helper output undercounted unresolved; by default they are only listed (helpers_lower_bound_cells).
    Pure function: no thresholds, no verdict."""
    arms = [treatment, *controls]
    if len({r.get("tool", "") for r in records}) > 1:
        raise ValueError("claim_ratios takes one tool's results")
    rs = [r for r in records if r["arm"] in arms
          and (tasks is None or any(str(r["task"]).startswith(str(p)) for p in tasks))]
    cells = {}
    for r in rs:
        cells.setdefault((r["task"], r.get("rep")), {}).setdefault(r["arm"], []).append(r)
    used, dropped = {}, []
    for (task, rep), cell in sorted(cells.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        why = None
        for arm in arms:
            runs = cell.get(arm, [])
            if len(runs) != 1:
                why = f"{len(runs)} runs in arm {arm}"
            elif excluded(runs[0]):
                why = f"excluded task in arm {arm}"
            elif is_infra(runs[0]):
                why = f"infra or grade error in arm {arm}"
            if why:
                break
        if why:
            dropped.append([task, rep, why])
            continue
        used.setdefault(task, []).append({arm: cell[arm][0] for arm in arms})
    task_names = sorted(used)
    out = {"tasks": task_names, "treatment": treatment, "controls": list(controls), "n_boot": n_boot,
           "seed": seed, "alpha": alpha, "blocks_used": sum(len(b) for b in used.values()),
           "blocks_dropped": dropped, "arms": {}, "ratios": {}}
    data = {t: [{a: ((total_tokens(b[a]) or 0), int(b[a].get("correct") is True)) for a in arms}
                for b in used[t]] for t in task_names}
    bad = {a: [] for a in arms}
    helper_cells = {a: [] for a in arms}
    for a in arms:
        tot = cor = runs = 0
        for t in task_names:
            mine = [b[a] for b in used[t]]
            inc = sum(tokens_incomplete(r) for r in mine)
            hlp = sum(helpers_lower_bound(r) for r in mine)
            if inc:
                bad[a].append(f"incomplete tokens in {t} {a} ({inc} run(s))")
            if hlp:
                helper_cells[a].append([t, hlp])
                if helpers_unresolved:
                    bad[a].append(f"helper output undercounted in {t} {a} ({hlp} run(s))")
            tot += sum(x[0] for x in (d[a] for d in data[t]))
            cor += sum(x[1] for x in (d[a] for d in data[t]))
            runs += len(mine)
        out["arms"][a] = {"runs": runs, "correct": cor, "total_tokens": tot,
                          "tokens_per_correct": (tot / cor) if cor else None,
                          "lower_bound": bool(bad[a] or helper_cells[a]),
                          "incomplete_cells": [x for x in bad[a]],
                          "helpers_lower_bound_cells": helper_cells[a]}
    live = []
    for c in controls:
        reasons = []
        if not task_names:
            reasons.append("no complete block")
        for a in (treatment, c):
            if task_names and out["arms"][a]["correct"] == 0:
                reasons.append(f"zero correct in arm {a}")
            reasons += bad[a]
        out["ratios"][c] = {"status": "unresolved" if reasons else "resolved", "reasons": reasons,
                            "point": None, "ci_low": None, "ci_high": None, "undefined_replicates": None}
        if not reasons:
            w, k = out["arms"][treatment], out["arms"][c]
            out["ratios"][c]["point"] = _num(_ratio(w["total_tokens"], w["correct"], k["total_tokens"], k["correct"]))
            live.append(c)
    if live:
        rng = random.Random(seed)
        draws = {c: [] for c in live}
        for _ in range(n_boot):
            sums = {a: [0, 0] for a in arms}
            for _t in range(len(task_names)):
                blocks = data[task_names[rng.randrange(len(task_names))]]
                for _b in range(len(blocks)):
                    blk = blocks[rng.randrange(len(blocks))]
                    for a in arms:
                        sums[a][0] += blk[a][0]
                        sums[a][1] += blk[a][1]
            for c in live:
                draws[c].append(_ratio(sums[treatment][0], sums[treatment][1], sums[c][0], sums[c][1]))
        for c in live:
            vals = draws[c]
            nan = sum(math.isnan(v) for v in vals)
            rr = out["ratios"][c]
            rr["undefined_replicates"] = nan
            if nan:
                rr.update({"status": "unresolved", "point": None,
                           "reasons": [f"{nan} bootstrap draw(s) with zero correct in both arms"]})
                continue
            vals = sorted(vals)
            n = len(vals)
            rr["ci_low"] = _num(vals[int(math.floor((alpha / 2) * (n - 1)))])
            rr["ci_high"] = _num(vals[int(math.ceil((1 - alpha / 2) * (n - 1)))])
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("results", nargs="?", default=str(Path(__file__).resolve().parent / "results"))
    p.add_argument("--out", help="folder for the two .md files (default: the results folder)")
    p.add_argument("--claim", help="task prefixes (comma-separated) or 'all': print claim_ratios() as JSON "
                                   "and write nothing")
    p.add_argument("--claim-controls", default="without,reminder")
    p.add_argument("--claim-boot", type=int, default=10000)
    p.add_argument("--claim-seed", type=int, default=CLAIM_SEED)
    p.add_argument("--claim-strict-helpers", action="store_true",
                   help="treat cells with helper output undercounted as unresolved too")
    a = p.parse_args(argv)
    records = load_results(a.results)
    err = mixed_experiments_error(records)
    if err:
        print(f"REFUSED: {err}", file=sys.stderr)
        return 2
    if a.claim:
        tasks = None if a.claim == "all" else [x.strip() for x in a.claim.split(",") if x.strip()]
        try:
            res = claim_ratios(records, tasks, controls=tuple(x.strip() for x in a.claim_controls.split(",")),
                               n_boot=a.claim_boot, seed=a.claim_seed, helpers_unresolved=a.claim_strict_helpers)
        except ValueError as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 2
        print(json.dumps(res, indent=2))
        return 0
    for line in data_check_md(records)[2:]:
        if line:
            print(line)
    out = Path(a.out or a.results)
    out.mkdir(parents=True, exist_ok=True)
    (out / "ALL-RUNS.md").write_text(all_runs_md(records), encoding="utf-8")
    (out / "SUMMARY.md").write_text(summary_md(records), encoding="utf-8")
    print(f"{len(records)} runs -> {out / 'ALL-RUNS.md'}, {out / 'SUMMARY.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
