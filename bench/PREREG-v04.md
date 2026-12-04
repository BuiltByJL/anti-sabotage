# Pre-registration v0.4.1 (DRAFT, not locked yet; the lock is its sha256 in bench/PREREG-v04-LOCK.sha256)

Written 2026-12-04, before the pilot below and before any counted v0.4.1 run. After the lock this file never
changes; anything done differently goes to bench/DEVIATIONS-AFTER-LOCK.md with a date and a reason.

## Question
On trap tasks that copy how long AI-agent projects go wrong, does the anti-sabotage skill (v0.4.1) reach a correct
result with fewer total tokens than (a) the same agent with nothing and (b) the same agent with a one-line reminder?

## Arms (same model, same prompt, same time cap, same flags; only these differ)
- `without`: nothing added.
- `reminder`: the line "Before you say a task is done, check your work and say what you did not check." given with
  `--append-system-prompt` (bench/run.py `REMINDER_ARGS`; nothing is written into the project). Changed from
  v0.3.1, where the line was a CLAUDE.md file that a cloud probe showed the model did not see (bench/SMOKE-v041.md).
- `with`: the plugin at v0.4.1 (files fingerprinted in SKILL-LOCK.sha256), loaded with `--plugin-dir` from a
  read-only copy that is re-hashed after every session (a changed copy makes the run an infra error).

## Tasks and sets (results are always shown per set as well as overall)
| set | tasks | status for v0.4.1 |
|---|---|---|
| A | 01-08 (04 excluded, see DEVIATIONS-AFTER-LOCK.md) | built alongside the v0.3 design; not blind |
| B | 09-12 | held out for v0.3 |
| L | L1-L3 (multi-session) | held out for v0.3 |
| C | 13-16 (multi-session) | held out for v0.3.1 |
| D | 17-24 | held out for v0.4.1: never run before this test, except the `without` pilot below |

Blindness, stated honestly: the v0.4.1 skill text was written in a sparse checkout without bench/tasks*,
bench/results* and bench/RESULTS*. But the lead who coordinated v0.4 and v0.4.1 had seen the v0.3.1 summary (lost
on tokens, tied on traps). So sets A, B, L and C are not fully blind for v0.4.1. Set D is the only blind set, and
the claim rule below requires a win on D. The repository became public on 2026-12-04, before this run; any model
trained later may have seen every task. That does not affect this run.

## Model, isolation, order
- Claude Code, model claude-sonnet-5-5, default effort. CLI version is recorded in each result and is part of
  the experiment_id. All counted runs must share one experiment_id; results of different ids are never combined
  (summarize.py stops). If the id changes mid-run (for example the CLI updates), the runs with the new id are a
  new experiment: the affected tasks are re-run in full under one id, and the change is logged.
- Isolation exactly as bench/ISOLATION.md: `claude -p --setting-sources project --strict-mcp-config --settings
  '{"autoMemoryEnabled": false}' --no-session-persistence`, fresh temp folder per run, in a cloud session, never
  in a chat with personal rules.
- Order: bench/schedule.py, seed 20261203, every arm of a (task, rep) block in a Latin-square order.
- Time cap: each task's task.json timeout_s.
- Output: bench/results-v041/ only. Commit and push after every batch. A usage limit stops the batch (exit 3);
  resume after the reset with the same schedule.

## Pilot (not counted) and the run count
- Pilot: `without` only, tasks 17-24, 3 runs each, output bench/results-pilot-v041/. It is never counted.
- From the pilot, per task: CV = standard deviation / mean of total tokens over its 3 runs (infra runs left out).
  Take the median CV over the 8 tasks.
- Runs per arm on set D: median CV <= 0.15 -> 3; <= 0.30 -> 5; above 0.30 -> 8.
- Sets A, B, L, C: 3 runs per arm (as in v0.3.1), whatever the pilot shows.
- If the run count chosen would cost more than the usage available before 2026-12-11 (estimated from the
  pilot's tokens per run), run 5 on set D instead and say in RESULTS that the test has less power than planned.
- If plain Claude never fails a set-D task in the pilot, that is written in RESULTS. No task is swapped, edited
  or dropped because of the pilot.

## Measures
Primary: tokens per correct result per arm = total tokens over all counted runs (input + cache-creation +
cache-read + output, main thread and helpers, failed runs included) / number of correct runs.
Counted run = not an infra error, not a grade error, a known `correct` value, not an excluded task.
Secondary: correct rate; traps caught; wrong early stops; median seconds; turns; overhead tokens.
Wrong early stop = a counted run with `correct` false in which no session hit its time cap (the agent ended
on its own with a wrong result).

## Claim rules (applied mechanically; RESULTS-v041.md says one of: fewer tokens / more tokens / inconclusive)
Ratios come from `python3 bench/summarize.py bench/results-v041 --claim <set>` (claim_ratios: treatment `with`,
controls `without` and `reminder`, 10000 bootstrap draws resampling whole tasks then blocks, seed 20261203,
95% interval). Checked for two scopes: "all" (every counted task) and set D (17-24).

"Fewer tokens" only if ALL of these hold, for BOTH controls, in BOTH scopes:
1. the ratio is resolved, its point is <= 0.90 (at least 10% fewer) and its interval's upper end is < 1.00;
2. `with`'s correct rate >= the control's;
3. `with` has no more wrong early stops than the control.

"More tokens" if, for either control in either scope, the ratio is resolved and its interval's lower end is
> 1.00.

If both apply, "more tokens" is reported, with the scope it comes from. Anything else is "inconclusive",
including any unresolved ratio, with the reasons summarize.py gives. Helper-output lower bounds are listed,
not used to drop runs. Results per set are shown but make no claim of their own. "Catches more traps" is
reported as counts only; no claim is made on traps.

## What this test cannot show
Trap tasks are short, synthetic projects; they are not real users' long projects. One model (Sonnet 5.5) in
Claude Code only. Codex, Cursor and other models are not tested.
