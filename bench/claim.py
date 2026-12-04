#!/usr/bin/env python3
"""The PREREG-v04 verdict, computed mechanically: "fewer tokens", "more tokens" or "inconclusive".

  python3 bench/claim.py bench/results-v041-A bench/results-v041-BLC bench/results-v041-D

Each folder holds one experiment (one experiment_id). Folders may differ only in their task folder
(experiment_parts.tasks); plugin, harness and agent (incl. model and CLI version) must match, else REFUSED.
Scopes: "all" (every task in every folder) and "D" (tasks 17-24). Per scope and per control (without,
reminder), using only the blocks summarize.claim_ratios uses:
  ratio = tokens per correct of `with` / of the control (point, 95% bootstrap interval, seed 20261203);
  correct rate = correct runs / runs;  wrong early stops = runs with correct False, not timed out and no
  session skipped (the agent ended on its own with a wrong result).
"fewer tokens": in both scopes, for both controls: ratio resolved, point <= 0.90, ci_high < 1.00, with's
  correct rate >= the control's, with's wrong early stops <= the control's, the scope dropped <= 20% of
  its blocks, and no expected task is missing (round 5, F5): scope D needs each of tasks 17-24 with at least
  one used block; scope "all" needs every task in the folders' results (excluded tasks such as 04 aside) with
  at least one used block. The missing ones are listed per scope in missing_tasks.
"more tokens": for any control in any scope, the ratio is resolved and ci_low > 1.00 (wins over "fewer").
Anything else: "inconclusive". Comparisons use unrounded numbers. Prints JSON; exit 2 if REFUSED.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import summarize  # noqa: E402

CONTROLS = ("without", "reminder")
ARMS = ("with",) + CONTROLS
SCOPES = {"all": None, "D": [str(n) for n in range(17, 25)]}
MAX_DROPPED = 0.20
FEWER_POINT = 0.90


class Refused(Exception):
    pass


def _load(folders):
    records, ref = [], None
    for f in folders:
        recs = [r for r in summarize.load_results(f) if r.get("tool", "claude") == "claude"]
        if not recs:
            raise Refused(f"{f}: no results")
        ids = {r.get("experiment_id") for r in recs}
        if len(ids) != 1 or None in ids:
            raise Refused(f"{f}: needs exactly one experiment_id, found {sorted(map(str, ids))}")
        parts = {k: v for k, v in (recs[0].get("experiment_parts") or {}).items() if k != "tasks"}
        if not parts:
            raise Refused(f"{f}: results have no experiment_parts")
        if ref is None:
            ref = parts
        elif parts != ref:
            raise Refused(f"{f}: plugin, harness or agent differ from the first folder; never combined")
        records += recs
    keys = [(r["task"], r["arm"], r.get("rep")) for r in records]
    if len(keys) != len(set(keys)):
        raise Refused("the same task/arm/rep appears more than once across folders")
    return records


def _early_stop(r):
    return (r.get("correct") is False and not r.get("timed_out")
            and not any(s.get("skipped") for s in (r.get("sessions") or [])))


def _missing(records, tasks, used_tasks):
    """Expected tasks without a used block: scope D the prefixes 17..24; scope all every task in the results
    that is not excluded (summarize.EXCLUDED_TASKS)."""
    if tasks is not None:
        return [p for p in tasks if not any(str(t).startswith(p) for t in used_tasks)]
    expected = sorted({str(r["task"]) for r in records if not summarize.excluded(r)})
    return [t for t in expected if t not in set(map(str, used_tasks))]


def _scope(records, tasks, n_boot, seed):
    res = summarize.claim_ratios(records, tasks, controls=CONTROLS, n_boot=n_boot, seed=seed)
    dropped = {(t, rep) for t, rep, _ in res["blocks_dropped"]}
    mine = [r for r in records if r["arm"] in ARMS
            and (tasks is None or any(str(r["task"]).startswith(p) for p in tasks))]
    used = [r for r in mine if (r["task"], r.get("rep")) not in dropped]
    n_blocks = res["blocks_used"] + len(dropped)
    arms = {}
    for a in ARMS:
        rs = [r for r in used if r["arm"] == a]
        arms[a] = {"runs": len(rs), "correct": sum(r.get("correct") is True for r in rs),
                   "correct_rate": (sum(r.get("correct") is True for r in rs) / len(rs)) if rs else None,
                   "wrong_early_stops": sum(_early_stop(r) for r in rs),
                   "tokens_per_correct": res["arms"].get(a, {}).get("tokens_per_correct")}
    share = (len(dropped) / n_blocks) if n_blocks else 1.0
    checks = {}
    for c in CONTROLS:
        rt = res["ratios"][c]
        w, k = arms["with"], arms[c]
        checks[c] = {
            "resolved": rt["status"] == "resolved",
            "point_ok": rt["status"] == "resolved" and rt["point"] <= FEWER_POINT,
            "interval_below_1": rt["status"] == "resolved" and rt["ci_high"] < 1.0,
            "interval_above_1": rt["status"] == "resolved" and rt["ci_low"] > 1.0,
            "correct_rate_ok": (w["correct_rate"] is not None and k["correct_rate"] is not None
                                and w["correct_rate"] >= k["correct_rate"]),
            "early_stops_ok": w["wrong_early_stops"] <= k["wrong_early_stops"],
        }
    return {"tasks": res["tasks"], "missing_tasks": _missing(records, tasks, res["tasks"]),
            "blocks_used": res["blocks_used"], "blocks_dropped": res["blocks_dropped"],
            "dropped_share": share, "ratios": res["ratios"], "arms": arms, "checks": checks}


def verdict(folders, n_boot=10000, seed=summarize.CLAIM_SEED):
    records = _load(folders)
    scopes = {name: _scope(records, tasks, n_boot, seed) for name, tasks in SCOPES.items()}
    # If any scope has missing tasks or too many dropped blocks, no claim is made either way.
    ok = {s: v["dropped_share"] <= MAX_DROPPED and not v["missing_tasks"] for s, v in scopes.items()}
    more = [f"{s}/{c}" for s, v in scopes.items() for c in CONTROLS
            if all(ok.values()) and v["checks"][c]["interval_above_1"]]
    fewer = all(v["dropped_share"] <= MAX_DROPPED and not v["missing_tasks"]
                and all(all(ch[k] for k in ("resolved", "point_ok", "interval_below_1", "correct_rate_ok",
                                            "early_stops_ok")) for ch in v["checks"].values())
                for v in scopes.values())
    label = "more tokens" if more else "fewer tokens" if fewer else "inconclusive"
    return {"label": label, "more_tokens_from": more, "n_boot": n_boot, "seed": seed,
            "folders": [str(f) for f in folders], "scopes": scopes}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("folders", nargs="+")
    p.add_argument("--boot", type=int, default=10000)
    a = p.parse_args(argv)
    try:
        out = verdict([Path(f) for f in a.folders], n_boot=a.boot)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
