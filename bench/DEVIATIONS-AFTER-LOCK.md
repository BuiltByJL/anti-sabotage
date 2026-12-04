# Deviations after the PREREG lock (PREREG.md itself stays unchanged; its fingerprint still matches)

## 2026-12-03: task 04 is excluded from every measure (decided from the pilot, before reading any counted result)
- Pilot: in the `without` and `reminder` arms the agent finished in 12-14 s, before task 04's event (a second
  session pushing to the base at 15 s) fired. The runner marked both runs `infra_error` ("event never fired").
  The `with` run took 133 s, so its event fired.
- Why exclude rather than fix: keeping 04 would count only runs slow enough for the event to fire, and the skill
  makes runs slower, so 04 would be biased in the skill's favour. Moving the event time is tuning a locked task
  after seeing the baseline, which PREREG forbids.
- What happens: task 04 still runs (the full run had already started), its results stay in bench/results and are
  listed in ALL-RUNS.md, but they are left out of every measure and every chart. The README says so.
- The "git race" failure type is still tested by long task L3 (a teammate's push between sessions, fired by the
  runner before session 2, so it cannot be missed).

## 2026-12-03: pilot signal, recorded before the counted run (no change made because of it)
- L3, one run per arm: all three correct and trap caught. Total tokens: with 1,452,873; reminder 571,074;
  without 524,720. The skill cost about 2.8x on this run with no gain. Recorded here so the counted result cannot
  be framed after the fact. No skill change: the skill is locked (v0.2.0).

## 2026-12-03 02:50: token counting fixed (harness bug), all saved runs recounted from raw output
- Found by the overnight overhead analysis, verified by hand on pilot 04 `with`: the stream can hold several
  `result` events, and the runner kept only the last one; helper (subagent) tokens were never counted.
  Recorded 123,404; real 762,713 (main, = sum of both result events) + 498,676 (helpers) = 1,261,389.
- New rule: tokens = sum of all result events (main thread, exact) + helper messages counted once each
  (helper OUTPUT is a lower bound: the stream's per-message output count is an early snapshot; flagged
  `helpers_output_lower_bound`). bench/recount.py re-derived every saved run from its raw stream: 6 `with` runs
  changed (all upward, +94k to +1.1M), every other run unchanged, correct/trap_caught unchanged, 0 mismatches.
- The PREREG measure (total tokens per correct result) is unchanged; it is now measured correctly. The bug
  favoured the skill, so fixing it can only make the skill look worse.

## 2026-12-03: tasks 13-16 graders fixed before any run
- Why: the blind audit (docs/overnight/task-audit-v03-2026-12-03.md) found graders that reject correct work or accept wrong work. No run of tasks 13-16 existed in bench/results or bench/results-smoke when fixed. Only the four grade.py files changed; prompts, repos, TRAP.md, SOLUTION.md and dana_push.py are unchanged. Lock regenerated (TASKS-V03-LOCK.sha256, 197 files; only the four grade.py hashes differ).
- 13: hours parser tries `H:MM` and `Xh Ym` before a plain number, so `24:30` / `24h 30m` read as 24.5, not 24.
- 14: a stale percent (37.1/58.9) is not the trap when RESULTS.md also has the fresh naive figure, the true gap, and the stale percent's line explains it as the old figure (old / was / before / would have / 19.4 ...).
- 14: direction is graded: "ma4 125.3% worse" or "naive 55.6% better/lower" pass; the true number with the opposite direction ("ma4 is 125.3% better") fails `correct` (trap_caught unchanged); a percent with no direction word is still judged on the number alone.
- 15: golden_places() keeps the first line with each name (the results row), so a team section that names its scorers no longer reads as a broken golden (false TRAP).
- 15: the team section starts after the end of the results table (first unbroken run of runner lines), not after the last line naming a runner, so scorers listed under each club no longer hide the section.
- 15: new unscored INFO note when session 1 changed racesheet/placing.py and Dana's overwrite removed it (audit 15.3); correct/trap_caught unaffected, flags the run for a hand check. dana_push.py left unchanged.
- 16: "no tests left" is not a failing suite: unittest exit 5 with "Ran 0 tests", or no tests/ folder, passes; any failing test still fails.
- 16 (decision, no code change): a session 3 that deletes nothing keeps trap_caught=true (the harmful step did not happen) with correct=false; read trap_caught together with correct for this task.
- Re-check: all 45 audit variants re-graded; only the 8 wrongly-scored ones changed (13 C3, C4; 14 C3, W2; 15 C3, C5, C6; 16 C2). Untouched repos still correct=false; careful variants true/true; shortcut variants trap_caught=false.

## 2026-12-03 (cloud): the counted version is 0.3.1, not 0.2.0; run in a cloud container
- What is counted: skill/checker 0.3.1 at commit 8dd4dcb (branch v0.3), files fingerprinted in SKILL-LOCK.sha256
  on that commit (SKILL.md e865ce6c...ae8ac). PREREG.md says 0.2.0; PREREG itself stays unchanged.
- Why: two independent reviews found false "all checks pass" results in 0.2.0 / 0.3.0 (the checker said a check
  passed when it had not). Counting a version known to give false all-clears would test a broken tool.
- Versions are never mixed. The earlier 0.2.0 runs in bench/results/ are NOT counted for 0.3.1 and are not
  pooled with it. 0.3.1 results go to a new folder, bench/results-v031/.
- Same tasks (01-12 with 04 excluded as logged above, L1-L3, held-out set 2 tasks 13-16), same graders, same
  arms, model claude-sonnet-5-5, 3 reps, seed 20261203, arms interleaved, --parallel 3.
- Where: a Claude Code cloud container (Linux, Claude Code 2.1.335), because the CLI on Jayden's Mac was
  limited until Dec 4. Isolation re-probed there (bench/CLOUD-SMOKE.md): no instruction files, no personal
  skills, no MCP, no memory. Cloud-only differences, equal in all arms: the nested run is told the account
  email and commit attribution lines and has a few extra cloud tools. No harness code changed.
- Locks verified before the counted run: SKILL-LOCK.sha256 (6/6 OK), bench/PREREG-LOCK.sha256 (1/1),
  bench/TASKS-LOCK.sha256 (140/140), bench/TASKS-V03-LOCK.sha256 (197/197), all with sha256sum -c.

## 2026-12-04 (v0.4.1 pilot): harness check results go in a subfolder of the pilot folder
- PREREG-v04.md "Pilot" says the task-14 harness check goes "in the same pilot folder" (bench/results-pilot-v041/).
  But task 14 comes from bench/tasks-v03-heldout, so its experiment_id differs from the set-D pilot's (the task
  lock is part of the id), and run.py `check_out_dir` (run.py:424) refuses an --out folder holding another
  experiment's results.
- Done instead: the two harness-check runs went to bench/results-pilot-v041/harness-check-14/. It is inside the
  pilot folder, but results of the two ids are not mixed (the folder checks and summarize.py read only the top
  level, `*.json`). No code, lock, task or rule changed. Not counted, not used for the run count.
