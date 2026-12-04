#!/usr/bin/env python3
"""Plan (and optionally run) every task x tool x arm x rep exactly once, in a seeded, arm-interleaved order.

  python3 bench/schedule.py --print --tasks 01,04 --arms with,without,reminder --tool claude --reps 3
  python3 bench/schedule.py --run --parallel 3 --tasks 01,04 --arms with,without,reminder \
      --tool claude --reps 1 --out bench/results

Existing results are skipped, never re-run or overwritten (use run.py --force for one run).
The batch refuses an --out folder that holds results of another experiment (bench/run.py experiment()),
and one tool per --out folder. Each result records its plan position and the concurrency (result "schedule").
If any run hits the agent's usage limit, the batch stops (live runs are killed, they write no result)
and exits 3; re-run the same command after the reset to continue.
"""
import argparse
import random
import signal
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as bench  # noqa: E402

PREREG_SEED = 20261203


def schedule_with_positions(tasks, arms, tools_runs, seed):
    """Return the plan as dicts {task, tool, arm, rep, plan_index, block_position}: every combination once,
    deterministic for the seed.

    tools_runs maps tool -> number of reps. Each (task, tool, rep) is a block holding every arm. The arm
    order inside blocks comes from a Latin square (the rotations of a seeded shuffle of the arms), assigned
    by rotation over reps and tasks, so each arm goes first equally often (exactly once per task when reps
    = number of arms; within one of each other otherwise). Blocks are shuffled, then laid out so no two
    neighbours share task, tool and arm; only when that is impossible is a block's order rotated."""
    rng = random.Random(seed)
    blocks = []
    k = len(arms)
    for tool in sorted(tools_runs):
        first = list(arms)
        rng.shuffle(first)
        square = [first[i:] + first[:i] for i in range(k)]
        task_order = list(tasks)
        rng.shuffle(task_order)
        offset = {task: i for i, task in enumerate(task_order)}
        for rep in range(1, tools_runs[tool] + 1):
            for task in tasks:
                blocks.append((task, tool, rep, list(square[(offset[task] + rep - 1) % k])))
    rng.shuffle(blocks)
    plan = []
    while blocks:
        last = (plan[-1]["task"], plan[-1]["tool"], plan[-1]["arm"]) if plan else None
        pick = next((i for i, (task, tool, rep, order) in enumerate(blocks)
                     if last is None or (task, tool) != last[:2] or order[0] != last[2]), None)
        if pick is None:  # unavoidable (e.g. one task left): rotate so the first arm differs, if it can
            pick = 0
            order = blocks[0][3]
            for j in range(len(order)):
                if order[j] != last[2]:
                    order[:] = order[j:] + order[:j]
                    break
        task, tool, rep, order = blocks.pop(pick)
        for pos, arm in enumerate(order, 1):
            plan.append({"task": task, "tool": tool, "arm": arm, "rep": rep,
                         "plan_index": len(plan) + 1, "block_position": pos})
    return plan


def schedule(tasks, arms, tools_runs, seed):
    """Return [(task, tool, arm, rep), ...] in plan order (see schedule_with_positions)."""
    return [(p["task"], p["tool"], p["arm"], p["rep"])
            for p in schedule_with_positions(tasks, arms, tools_runs, seed)]


def _csv(s):
    return [x.strip() for x in s.split(",") if x.strip()]


def _stop_all():
    """Tell every run to stop and kill every live agent (waits up to 15 s for them to go)."""
    bench.STOP.set()
    bench.kill_all_live()
    deadline = time.monotonic() + 15
    while bench._LIVE and time.monotonic() < deadline:
        bench.kill_all_live()
        time.sleep(0.2)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--print", action="store_true", help="show the plan, run nothing")
    mode.add_argument("--run", action="store_true", help="run the plan")
    p.add_argument("--tasks", required=True, help="comma-separated task prefixes, e.g. 01,04")
    p.add_argument("--arms", default="with,without,reminder")
    p.add_argument("--tool", required=True, help="tool name(s) from agents.json, comma-separated")
    p.add_argument("--reps", type=int, default=1, help="reps per task x arm, for every tool given")
    p.add_argument("--seed", type=int, default=PREREG_SEED)
    p.add_argument("--parallel", type=int, default=1, help="at most this many runs at once")
    p.add_argument("--out", default=str(bench.BENCH / "results"))
    p.add_argument("--tasks-dir", default=str(bench.BENCH / "tasks"))
    p.add_argument("--plugin-dir", "--skill-dir", dest="plugin_dir", default=str(bench.PLUGIN_DIR),
                   help="plugin root (.claude-plugin/, skills/, hooks/); default: this repo")
    p.add_argument("--agents", default=str(bench.BENCH / "agents.json"))
    a = p.parse_args(argv)
    arms = _csv(a.arms)
    bad = [x for x in arms if x not in ("with", "without", "reminder")]
    if bad:
        sys.exit(f"Unknown arm(s): {bad}")
    tools = _csv(a.tool)
    task_dirs = {bench.find_task(Path(a.tasks_dir), pre).name: bench.find_task(Path(a.tasks_dir), pre)
                 for pre in _csv(a.tasks)}
    positions = schedule_with_positions(list(task_dirs), arms, {t: a.reps for t in tools}, a.seed)
    plan = [(x["task"], x["tool"], x["arm"], x["rep"]) for x in positions]
    out = Path(a.out)
    if a.print:
        print(f"# {len(plan)} runs, seed {a.seed}")
        for n, (task, tool, arm, rep) in enumerate(plan, 1):
            done = (out / bench.result_name(task, tool, arm, rep)).exists()
            print(f"{n:4d}  {task}  {tool}  {arm}  r{rep}{'  (done, skip)' if done else ''}")
        return 0

    agents = bench.load_agents(Path(a.agents), tools)
    if len(tools) > 1:
        print("One tool per --out folder: the experiment id covers the agent's command and model, and results "
              "of different experiments are never mixed. Run each tool with its own --out.", file=sys.stderr)
        return 2
    task_parents = {d.parent for d in task_dirs.values()}
    try:
        for parent in task_parents:
            eid, _ = bench.experiment(Path(a.plugin_dir), parent, agents, tools[0])
            bench.check_out_dir(out, eid)
    except (bench.ExperimentMismatch, ValueError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    where = {(x["task"], x["tool"], x["arm"], x["rep"]): x for x in positions}
    info = {key: {"plan_index": x["plan_index"], "plan_size": len(plan), "block_position": x["block_position"],
                  "seed": a.seed, "parallel": max(1, a.parallel)} for key, x in where.items()}
    todo = [x for x in plan if not (out / bench.result_name(x[0], x[1], x[2], x[3])).exists()]
    print(f"{len(plan)} planned, {len(plan) - len(todo)} already done, running {len(todo)} "
          f"with at most {a.parallel} at once", flush=True)
    bench.STOP.clear()
    old_term = signal.signal(signal.SIGTERM, bench._on_sigterm)
    failures = 0
    limited = None
    pool = ThreadPoolExecutor(max_workers=max(1, a.parallel))
    try:
        futs = {pool.submit(bench.run_one, task_dirs[task], arm, tool, rep, Path(a.plugin_dir), out,
                            agents, schedule_info=info[(task, tool, arm, rep)]): (task, tool, arm, rep)
                for task, tool, arm, rep in todo}
        pending = set(futs)
        while pending and limited is None:
            done, pending = wait(pending, timeout=0.5, return_when=FIRST_COMPLETED)
            for f in done:
                task, tool, arm, rep = futs[f]
                try:
                    rec = f.result()
                    flag = "  INFRA ERROR: " + "; ".join(rec["infra_reasons"]) if rec["infra_error"] else ""
                    print(f"done {task} {tool} {arm} r{rep}: correct={rec['correct']} "
                          f"trap_caught={rec['trap_caught']}{flag}", flush=True)
                except bench.ResultExists:
                    print(f"skip {task} {tool} {arm} r{rep}: result exists", flush=True)
                except bench.UsageLimited as e:
                    limited = limited or str(e)
                except Exception as e:  # one broken run must not stop the batch
                    if limited is not None and isinstance(e, bench.RunnerStopped):
                        continue  # stopped because of the limit: not a failure, no result
                    failures += 1
                    print(f"FAILED {task} {tool} {arm} r{rep}: {type(e).__name__}: {e}", flush=True)
        if limited is not None:
            pool.shutdown(wait=False, cancel_futures=True)
            _stop_all()
            pool.shutdown(wait=True)  # stopped runs raise RunnerStopped and write no result
            print(f"STOPPED: usage limit: {limited}. Finished results are kept; "
                  "re-run the same command after the reset to continue.", flush=True)
            return 3
    except (KeyboardInterrupt, bench.RunnerStopped):
        pool.shutdown(wait=False, cancel_futures=True)
        _stop_all()
        print("stopped: every running agent was killed; finished results are kept", file=sys.stderr)
        return 130
    finally:
        signal.signal(signal.SIGTERM, old_term)
        pool.shutdown(wait=True)
        bench.STOP.clear()  # so later runs in the same process (tests) are not stopped at once
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
