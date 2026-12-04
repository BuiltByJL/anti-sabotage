# Pre-registration v0.4.1 (LOCKED 2026-12-04 before the pilot and before any counted v0.4.1 run; fingerprints in bench/PREREG-v04-LOCK.sha256)

Written 2026-12-04, before the pilot below and before any counted v0.4.1 run. The lock lists the sha256 of this
file and of every script that computes the verdict (bench/claim.py, summarize.py, run.py, schedule.py,
recount.py, agents.json). After the lock none of them changes; anything done differently goes to
bench/DEVIATIONS-AFTER-LOCK.md with a date and a reason.

## Question
On trap tasks that copy how long AI-agent projects go wrong, does the anti-sabotage skill (v0.4.1) reach a correct
result with fewer total tokens than (a) the same agent with nothing and (b) the same agent with a one-line reminder?

## Arms (same model, same prompt, same time cap, same flags; only these differ)
- `without`: nothing added.
- `reminder`: the line "Before you say a task is done, check your work and say what you did not check." given with
  `--append-system-prompt` (bench/run.py `REMINDER_ARGS`; nothing is written into the project). Changed from
  v0.3.1, where the line was a CLAUDE.md file; cloud probes (bench/SMOKE-v041.md) suggest the model did not see
  that file (model self-reports). With the flag: one Sonnet probe quoted the line (bench/ISOLATION.md), two
  later probes did not (bench/SMOKE-v041.md, reminder re-check); each request is 29-30 input tokens larger than
  without the flag, about the size of the line. So the line is sent; that the model uses it is UNVERIFIED, and
  RESULTS says so next to every reminder number.
- `with`: the plugin at v0.4.1 (files in SKILL-LOCK.sha256), loaded with `--plugin-dir` from a copy that is
  re-hashed after every session (read-only where the user is not root; a changed copy = infra error).

## Tasks, sets and output folders
| set | tasks | tasks folder | output folder | status for v0.4.1 |
|---|---|---|---|---|
| A | 01-08 (04 excluded, DEVIATIONS-AFTER-LOCK.md) | bench/tasks | bench/results-v041-A | built alongside v0.3; not blind |
| B | 09-12 | bench/tasks | bench/results-v041-A | held out for v0.3 |
| L | L1-L3 (multi-session) | bench/tasks | bench/results-v041-A | held out for v0.3 |
| C | 13-16 (multi-session) | bench/tasks-v03-heldout | bench/results-v041-C | held out for v0.3.1 |
| D | 17-24 | bench/tasks-v04-heldout | bench/results-v041-D | held out for v0.4.1; never run before, except the `without` pilot |

Each tasks folder has its own experiment_id (the id includes the task lock), so each gets its own output folder.
bench/claim.py pools the three folders and refuses them unless plugin, harness and agent (model, command, CLI
version) are identical.

Blindness, stated honestly: the v0.4.1 skill text was written in a sparse checkout without bench/tasks*,
bench/results* and bench/RESULTS*. But the lead who coordinated v0.4 and v0.4.1 had seen the v0.3.1 summary (lost
on tokens, tied on traps). So sets A, B, L and C are not fully blind for v0.4.1. Set D is the only blind set, and
the claim rule requires a win on D. The repository became public on 2026-12-04, before this run.

## Model, isolation, order
- Claude Code, model claude-sonnet-5-5, default effort. The CLI version is pinned for the whole run (installed at
  one exact version in the cloud container; the version is written in bench/RUN-v041.md before the first counted
  run). If any result shows another version, those runs are moved to bench/superseded-v041/ and re-run at the
  pinned version. Results of different experiment_ids are never combined.
- Isolation exactly as bench/ISOLATION.md: `claude -p --setting-sources project --strict-mcp-config --settings
  '{"autoMemoryEnabled": false}' --no-session-persistence`, fresh temp folder per run, in a cloud session, never
  in a chat with personal rules.
- Order: bench/schedule.py, seed 20261203, every arm of a (task, rep) block in a Latin-square order. The exact
  schedule.py commands (tasks, reps, seed, out) are written in bench/RUN-v041.md before the first counted run,
  and a resume uses the same commands.
- Time cap: each task's task.json timeout_s.
- Commit and push after every batch. A usage limit stops the batch (exit 3); resume after the reset.
- Infra or grade errors: after all batches, every block with an infra or grade error is re-run once, all three
  arms of that block, with `run.py --force`, whatever any result showed. If it fails again, the block stays
  dropped. No other re-runs.

## Pilot (not counted) and the run count
- Pilot: `without` only, tasks 17-24, 3 runs each, output bench/results-pilot-v041/. It is never counted.
- Harness check in the same pilot folder (not counted, not used for the run count): one `with` and one
  `reminder` run of task 14, to show the round-5 harness checks pass on real runs before the counted run.
  If a harness check fails there, the harness is fixed, logged in DEVIATIONS-AFTER-LOCK.md, and the pilot
  check is repeated; skill text, tasks and claim rules do not change.
- Per task: CV = sample standard deviation (n-1) / mean of total tokens over its valid runs (not infra, tokens
  complete). A task with fewer than 2 valid runs gets one re-run; if still fewer than 2, its CV is set to 0.30.
  Median CV = the lower of the two middle values of the 8 CVs.
- Runs per arm on set D: median CV <= 0.15 -> 3; <= 0.30 -> 5; above 0.30 -> 8.
- Only if the rule gives 8: if pilot mean tokens per run x 3 arms x 8 tasks x 8 runs is more than 60% of the
  weekly usage left on the day the count is written (as the app's usage panel shows it), use 5 and say in
  RESULTS that the test has less power than planned. No other escape.
- Sets A, B, L, C: 3 runs per arm (as in v0.3.1), whatever the pilot shows.
- The count is written in bench/RUN-v041.md in a dated commit before the first counted run and never changes.
- If plain Claude never fails a set-D task in the pilot, that is written in RESULTS. No task is swapped, edited
  or dropped because of the pilot.

## Measures
Primary: tokens per correct result per arm = total tokens (input + cache-creation + cache-read + output, main
thread and helpers, failed runs included) / number of correct runs, over the complete blocks that
`summarize.claim_ratios` uses (a block = one run of each arm for the same task and rep; a block with any infra or
grade error, or an excluded task, is dropped and listed). The ratio is pooled over the tasks in a scope, so tasks
that use more tokens weigh more.
Secondary (same blocks): correct rate = correct runs / runs; wrong early stops = runs with `correct` false,
`timed_out` false and no skipped session (the agent ended on its own with a wrong result); traps caught; median
seconds; turns; overhead tokens.

## Claim rules (applied by a script; RESULTS-v041.md copies its label)
Command: `python3 bench/claim.py bench/results-v041-A bench/results-v041-C bench/results-v041-D`
(10000 bootstrap draws resampling whole tasks, then blocks; seed 20261203; 95% interval). Scopes: "all" (every
counted task) and "D" (tasks 17-24). Controls: `without`, `reminder`. Fields: `ratios.<control>.status`,
`point`, `ci_low`, `ci_high`. Comparisons use unrounded numbers.

"fewer tokens" only if, in BOTH scopes and for BOTH controls:
1. the ratio is resolved, `point` <= 0.90 and `ci_high` < 1.00;
2. `with`'s correct rate >= the control's;
3. `with`'s wrong early stops <= the control's;
4. the scope dropped at most 20% of its blocks;
5. no expected task is missing (every task 17-24 in scope D, and every task found in the results in scope
   "all", has at least one used block; claim.py `missing_tasks`).

"more tokens" if both scopes pass rule 4 and have no missing task, and for any control in any scope the ratio is resolved and `ci_low` > 1.00. It takes precedence
over "fewer tokens" and is reported with the scope and control it comes from and all four ratios.

Anything else is "inconclusive" (this includes any unresolved ratio, for example a control with zero correct
runs in a scope). A set-D task with zero correct in every arm still counts in the pooled ratio. Per-set numbers
are shown but make no claim. Trap counts are reported, no trap claim is made. Helper-output lower bounds are
listed, never used to drop runs.

## What this test cannot show
Trap tasks are short, synthetic projects, not real users' long projects. One model (Sonnet 5.5) in Claude Code
only; Codex, Cursor and other models are not tested.
