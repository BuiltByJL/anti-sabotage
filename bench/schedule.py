#!/usr/bin/env python3
"""Plan (and optionally run) every task x tool x arm x rep exactly once, in a seeded, arm-interleaved order.

  python3 bench/schedule.py --print --tasks 01,04 --arms with,without,reminder --tool claude --reps 3
  python3 bench/schedule.py --run --parallel 3 --tasks 01,04 --arms with,without,reminder \
      --tool claude --reps 1 --out bench/results

Existing results are skipped, never re-run or overwritten (use run.py --force for one run).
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


def schedule(tasks, arms, tools_runs, seed):
    """Return [(task, tool, arm, rep), ...]: every combination once, deterministic for the seed.

    tools_runs maps tool -> number of reps. Each (task, tool, rep) is a block holding every arm in a
    shuffled order; blocks are shuffled, then laid out so no two neighbours share task, tool and arm.
    """
    rng = random.Random(seed)
    blocks = []
    for tool in sorted(tools_runs):
        for rep in range(1, tools_runs[tool] + 1):
            for task in tasks:
                order = list(arms)
                rng.shuffle(order)
                blocks.append((task, tool, rep, order))
    rng.shuffle(blocks)
    plan = []
    while blocks:
        last = plan[-1][:3] if plan else None
        for i, (task, tool, rep, order) in enumerate(blocks):
            if last is None or (task, tool) != last[:2]:
                break
            # same task and tool: rotate the arms so the first one differs from the last placed
            for k in range(len(order)):
                if order[k] != last[2]:
                    order[:] = order[k:] + order[:k]
                    break
            if order[0] != last[2]:
                break
        else:
            i = 0  # unavoidable (e.g. one arm, one task); keep going
        task, tool, rep, order = blocks.pop(i)
        plan.extend((task, tool, arm, rep) for arm in order)
    return plan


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
    p.add_argument("--skill-dir", default=str(bench.SKILL_DIR))
    p.add_argument("--agents", default=str(bench.BENCH / "agents.json"))
    a = p.parse_args(argv)
    arms = _csv(a.arms)
    bad = [x for x in arms if x not in ("with", "without", "reminder")]
    if bad:
        sys.exit(f"Unknown arm(s): {bad}")
    tools = _csv(a.tool)
    task_dirs = {bench.find_task(Path(a.tasks_dir), pre).name: bench.find_task(Path(a.tasks_dir), pre)
                 for pre in _csv(a.tasks)}
    plan = schedule(list(task_dirs), arms, {t: a.reps for t in tools}, a.seed)
    out = Path(a.out)
    if a.print:
        print(f"# {len(plan)} runs, seed {a.seed}")
        for n, (task, tool, arm, rep) in enumerate(plan, 1):
            done = (out / bench.result_name(task, tool, arm, rep)).exists()
            print(f"{n:4d}  {task}  {tool}  {arm}  r{rep}{'  (done, skip)' if done else ''}")
        return 0

    agents = bench.load_agents(Path(a.agents), tools)
    todo = [x for x in plan if not (out / bench.result_name(x[0], x[1], x[2], x[3])).exists()]
    print(f"{len(plan)} planned, {len(plan) - len(todo)} already done, running {len(todo)} "
          f"with at most {a.parallel} at once", flush=True)
    bench.STOP.clear()
    old_term = signal.signal(signal.SIGTERM, bench._on_sigterm)
    failures = 0
    limited = None
    pool = ThreadPoolExecutor(max_workers=max(1, a.parallel))
    try:
        futs = {pool.submit(bench.run_one, task_dirs[task], arm, tool, rep, Path(a.skill_dir), out,
                            agents): (task, tool, arm, rep) for task, tool, arm, rep in todo}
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
