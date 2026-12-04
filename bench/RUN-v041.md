# Run record v0.4.1

## Pinned CLI version
- `claude --version` -> `2.1.336 (Claude Code)` (2026-12-04, cloud container, Linux x86-64, user root).
- How it was installed: not installed by this session. It came pre-installed in the Claude Code cloud container
  image as a native binary: `/opt/node22/bin/claude` is a link to `/opt/claude-code/bin/claude` (ELF x86-64,
  sha256 5d3404165dbce2799e52375361a3704151c927cdb1c7d2b42ec7847aa21f26da).
- The image also holds an older npm copy (`npm ls -g`: `@anthropic-ai/claude-code@2.1.42`); it is NOT the one
  on PATH and was not used.
- The counted run must show `2.1.336` in every result's `cli_version` (the harness puts it in the experiment id).
  Before the first counted run, run `claude --version` and `sha256sum "$(readlink -f "$(which claude)")"`; if the
  container's CLI is not 2.1.336, install exactly that version first (for example
  `npm install -g @anthropic-ai/claude-code@2.1.336` and put it first on PATH). UNVERIFIED: that this npm version
  exists and gives the same binary; check `claude --version` after installing.
- Model: claude-sonnet-5-5 (bench/agents.json `claude.cmd`).

## Run count for set D
Written 2026-12-04, before the first counted run. Never changes (PREREG-v04.md, "Pilot (not counted) and the run
count").
- **Runs per arm on set D (tasks 17-24): 3.**
- Why: the pilot (bench/PILOT-v041.md, bench/results-pilot-v041/) gave a median CV of 0.1170 (the lower of the two
  middle values of the 8 per-task CVs), which is <= 0.15 -> 3. The 8-run usage check does not apply.
- Sets A, B, L, C: 3 runs per arm, as the PREREG fixes whatever the pilot shows.

## Counted run commands
Written 2026-12-04 18:30 UTC, before the first counted run, on branch bench-v04 at 0025824. A resume uses
exactly these commands. Checked first with `--print` (same flags): exit 0 for all three.
Before: `shasum -a 256 -c bench/PREREG-v04-LOCK.sha256` 12/12 OK; `claude --version` -> `2.1.336 (Claude Code)`,
binary sha256 5d3404165dbce2799e52375361a3704151c927cdb1c7d2b42ec7847aa21f26da; matplotlib installed with pip.
Order: D first, then C, then A.

- D (72 planned runs = 8 tasks x 3 arms x 3 reps):
  `python3 bench/schedule.py --run --parallel 2 --tasks 17,18,19,20,21,22,23,24 --arms with,without,reminder --tool claude --reps 3 --seed 20261203 --tasks-dir bench/tasks-v04-heldout --out bench/results-v041-D`
- C (36 planned runs = 4 x 3 x 3):
  `python3 bench/schedule.py --run --parallel 2 --tasks 13,14,15,16 --arms with,without,reminder --tool claude --reps 3 --seed 20261203 --tasks-dir bench/tasks-v03-heldout --out bench/results-v041-C`
- A (sets A, B, L; 135 planned runs = 15 x 3 x 3; task 04 runs but the code excludes it):
  `python3 bench/schedule.py --run --parallel 2 --tasks 01,02,03,04,05,06,07,08,09,10,11,12,L1,L2,L3 --arms with,without,reminder --tool claude --reps 3 --seed 20261203 --tasks-dir bench/tasks --out bench/results-v041-A`

## Counted run: what happened
Wall times from `date +%s` around each schedule.py command; all three exited 0 (no usage limit).
- D: 72 of 72 runs, 1033 s. C: 36 of 36, 1126 s. A: 135 of 135, 1462 s.
- Every result: `cli_version` 2.1.336; one experiment_id per folder (checked over every top-level *.json).
- Infra or grade errors after all batches (summarize.py `is_infra`, `grade_error`, `tokens_incomplete`): only task
  04-base-moves, all 9 runs (3 blocks x 3 arms), "event second_session.py (due 15 s) never fired". None in C or D.

## Re-runs (PREREG "Infra or grade errors")
Re-run once, all three arms of every block with an error, one run at a time, 86 s in total:
`python3 bench/run.py --task 04 --arm <with|without|reminder> --tool claude --rep <1|2|3> --tasks-dir bench/tasks --out bench/results-v041-A --force`
(the old results moved to bench/results-v041-A/superseded/ as `.attempt1`). Result: all 9 failed again the same way
(every agent ended in 8-13 s, before the 15 s event), so the 3 blocks stay dropped. Task 04 is excluded from every
measure anyway (DEVIATIONS-AFTER-LOCK.md); claim.py lists the three blocks as "excluded task".
