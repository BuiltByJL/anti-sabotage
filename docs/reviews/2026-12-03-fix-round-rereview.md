# Re-review of the fix round (52b75a0 -> HEAD), Dec 3, 2026

Written by Claude (AI, same model family as the builder, so not independent in the skill's own terms).
Read-only, except this file. Not opened: `bench/tasks/`, `bench/TASKS-LOCK.sha256`, `bench/PREREG.md`.

**Method.** Old code: `git worktree add /tmp/old 52b75a0` (removed afterwards). Each scenario ran on old and new
checkers against throwaway repos in my scratchpad. Runner scenarios used made-up tasks and a made-up agent.
`AS` = `python3 scripts/anti_sabotage.py`. Every finding below was reproduced unless marked UNVERIFIED.
macOS, Python 3, git 2.50.

**Test suite:** `python3 -m pytest tests bench/tests -q` -> `155 passed in 52.48s`. (Note: `bench/tests/fake_agent.py`
has an uncommitted change from another session, the multi-session runner work. I did not touch it.)

**Count:** 4 high, 9 medium, 11 low. Plus 9 skill-text/checker mismatches (section 4).

---

## 1. High

### R1. `compare` hides real timing-like results (regression: false all-clear)
- File: `scripts/anti_sabotage.py:557` (`_TIMING`), `:565`.
- The new normaliser replaces any `in <n>s`, `(<n>ms)`, `Time: <n>s` or `\t<n>s` with `<time>`. That hides real
  results, not only test-runner noise: a 1000x slowdown, a latency figure, a changed retry or timeout value.
- Reproduce: `b.py` prints `bench done in 0.05s` at HEAD~1 and `bench done in 48.20s` at HEAD;
  `AS compare --cmd 'python3 b.py' --old HEAD~1 --new HEAD`. Second case: `l.py` prints `p95 latency (12ms)` /
  `retry in 5s`, then `p95 latency (950ms)` / `retry in 300s`.
- Old: diff shown, `Outputs differ`, exit 1 (both cases).
- New: `Same output on every version.` exit 0 (both cases).
- SKILL.md:65 says only "Paths are normalised", so the user is not told that timings are dropped either.
- Suggested: normalise timings only on lines that match a known test-runner summary (pytest `N passed in`, unittest
  `Ran N tests in`, jest `Time:`, go `ok pkg\t`), or keep the raw diff and print it as "timing-only differences"
  with exit 0 only when every differing line is a runner summary line. Say so in SKILL.md.

### R2. Locking a git-ignored folder locks nothing, then drift says all clear (regression: false all-clear)
- File: `scripts/anti_sabotage.py:336-344` (`_folder_files` uses `git ls-files -co --exclude-standard`), `:398-399`.
- Data splits, `results/` and model outputs are very often git-ignored, and rule 2 says to lock the data split.
- Reproduce: `.gitignore` holds `data/`; `data/test_split.csv` exists. `AS init; AS lock data; ` edit the csv; `AS drift`.
- Old: `Locked 1 file(s).` then `CHANGED: data/test_split.csv`, exit 1.
- New: `Locked 0 file(s) now; 0 locked in total.` exit 0, no warning. Then `No drift: every locked file is
  unchanged.` exit 0. (`_nothing_locked` is false because `folders` has an empty `data` entry, so even the
  "nothing is locked" guard does not fire.)
- Locking the file by name still works. Suggested: in a folder lock, include ignored files (`git ls-files -co`
  without `--exclude-standard`, plus `--others --ignored --exclude-standard`), still skipping `.git/` and
  `.anti-sabotage/`; and treat "0 files locked" as exit 1 with a message.

### R3. `run` passes a suite where every test is skipped or xfailed
- File: `scripts/anti_sabotage.py:693-696` (`count_tests`, pytest branch), `:719-736`.
- `run` is sold as the fix for "0 tests" (SKILL.md rule 6, red flag "Zero tests also exit 0. Use `check run`").
  The pytest summary regex needs `passed|failed|errors?|no tests ran`. A summary of `2 skipped in 0.00s` or
  `2 xfailed in 0.02s` matches nothing, so the count is `None`, and `None` is neither "0 tests" nor a drop.
- Reproduce: tests/test_a.py with `pytestmark = pytest.mark.skip`; `AS run -- python3 -m pytest -q tests`.
- New: `Run OK: exit 0, tests=?.` exit 0, even right after a run of the same label that counted 3. The claim line
  logs `exit=0 tests=?`.
- Same family: unittest with every test `@skip` prints `Ran 1 test ... OK (skipped=1)` -> `tests=1`, Run OK.
- Suggested: count `skipped`, `xfailed`, `xpassed`, `deselected` and subtract them from "ran"; treat "a summary line
  was found but no test ran" as 0; treat `None` after a known count for the same label as a drop.

### R4. Stopping a batch during grading records a correct run as incorrect, and resume skips it
- File: `bench/schedule.py:121-130` (`kill_all_live` kills graders too), `bench/run.py:189-204` (a killed grader
  becomes `grade_error`, not an infra error), `bench/schedule.py:96` (resume skips existing results),
  `bench/summarize.py:56` (grade-error runs are counted as not correct).
- Reproduce: made-up task whose grader sleeps 15 s and an agent that writes `done.txt` (so it is correct). Start
  `schedule.py --run ...`, send SIGTERM 6 s in (agent finished, grader running).
- Result: schedule exits 130, and `99-fake__fake__without__r1.json` is written with `correct: False,
  infra_error: False, grade_error: 'grader output not a JSON object (exit -9): '`. A second `schedule.py --run`
  prints `already done` for it.
- Expected: a run stopped by the user writes no result (as `run.py` alone already does: there `RunnerStopped`
  propagates out of `_grade`), or writes one with `infra_error: true`.
- Suggested: in `_grade`, if `STOP.is_set()` after the grader returns, raise `RunnerStopped`; and mark any
  `grade_error` run as infra in summarize (a grader crash says nothing about the arm).

---

## 2. Medium

| # | Finding | Reproduce / file:line | Old -> new |
|---|---|---|---|
| R5 | `compare` turns a real regression into "could not compare". A timeout or exit 127 on **any one** version is now exit 2 with "Fix the command or --timeout". The bug-hunt asked for this only when **every** version fails. A fix that makes the program hang, or a test script added in the fix (absent in `--old`), is exactly what compare should show. | `prog.py` prints `ok` at HEAD~1 and loops forever at HEAD; `AS compare --cmd 'python3 prog.py' --old HEAD~1 --new HEAD --timeout 2` -> `could not compare: new timed out after 2s. Fix the command or --timeout`, exit 2. `--cmd ./run_tests.sh` where the script only exists in new -> `old could not run the command (exit 127: not found)`, exit 2. anti_sabotage.py:602-607 | Old: diff `-ok / +(timed out after 2s)`, exit 1. New: exit 2 and advice to raise the timeout. Suggest: exit 2 only when every version fails the same way; otherwise exit 1 with `TIMED OUT: new` / `NOT FOUND: old` lines. |
| R6 | `run`'s drop check is cleared by running again, or by changing the command. A drop is reported once, then stored as the new count (`:734-735`). The label defaults to the full command, so `-k`, a narrower path, or `--label` with a new name starts a fresh baseline. | Baseline 4 tests; `AS run -- python3 -m pytest -q tests -k test_one` -> `Run OK: exit 0, tests=1`. Same label: first run `RUN FAILED: ... dropped from 4 to 1`, second identical run `Run OK: exit 0, tests=1`. | New code. "Retry until green" is the habit the skill is fighting. Suggest: keep the highest count per label until a LEDGER line or `--accept-count N` lowers it; key the default label on the test command without its filter arguments, or warn when a new label's count is lower than the largest known count. |
| R7 | `run`'s claim line ties a result to a commit that does not hold the tested code. It stamps `git rev-parse --short HEAD` even when the working tree has uncommitted changes. The evidence column is the fixed text `anti-sabotage run`, not the log file, so a reviewer cannot trace it (rule 7, reviewer brief step 3). | After editing tests without committing: claim `python3 -m pytest -q tests exit=0 tests=1 \| anti-sabotage run \| self (not independent) \| 8d50c8e`, while 8d50c8e has 3 tests. anti_sabotage.py:727, :738-739 | New code. Suggest: commit field `8d50c8e+dirty` when `_uncommitted` is non-empty; evidence column = the log path. |
| R8 | Every `run` dirties LEDGER.md, and `compare` then refuses until it is committed. The sprint loop "run, then compare" hits this every time and pushes the agent toward `--allow-dirty`. | `AS run -- python3 -m pytest -q tests`; `AS compare --cmd '...' --old HEAD --new HEAD` -> `Uncommitted changes are in none of the compared versions: LEDGER.md ...`, exit 2. anti_sabotage.py:593-597, :458 | New interaction. Suggest: `_uncommitted` ignores LEDGER.md when the only change is lines appended under `## Claims` (or ignore LEDGER.md in compare's dirty check outright; it is never part of what is compared). |
| R9 | Bug-hunt M9-B is not fixed. With no `origin`, the base is the local branch, so your own commit on `main` is reported as MOVED (exit 1) every time. Only a NOTE was added. `done` then fails too. Sprint step 1 is `init --base main`, and many hackathon repos have no remote yet. The fix is a reflexive `accept-base` after every commit: the habit that makes MOVED meaningless. | `init --base main` in a repo with no remote, commit on main, `AS git` -> `NOTE: no remote named origin ...` / `MOVED: main is now d0263d595 ...`, exit 1. anti_sabotage.py:439-444, :494 | Old: MOVED, exit 1. New: same plus a NOTE. Suggest: with no remote, MOVED only when the base moved in a way that is not an ancestor of HEAD (someone else's commit), or skip MOVED and say "no remote: race check not possible". |
| R10 | `done` is softer than `drift` and contradicts its own hints. (a) Nothing locked: `drift` exits 1, `done` prints `nothing is locked (skipped)` and passes (exit 0 with only a self-ticked box). (b) Offline: the base check fails with exit 1 (SKILL.md says "could not check" is exit 2), and its message says `--no-fetch checks the last fetched copy instead`, but `done` takes no `--no-fetch`. | (a) `init`; tick the one Done-when box; `AS done` -> `All checks pass ...`, exit 0; `AS drift` on the same repo -> exit 1. (b) remote moved away; `AS done` -> exit 1; `AS done --no-fetch` -> `error: unrecognized arguments: --no-fetch`. anti_sabotage.py:761-778 | New code. Suggest: nothing locked = a failed item in `done` (or say so loudly in sprint mode); add `--no-fetch` to `done`, and return 2 when the only failure is "could not check". |
| R11 | AGENTS.md points at a file the bench never installs. AGENTS.md:3 says "The full guide is at `.anti-sabotage/SKILL.md`"; the `with` arm copies only `scripts/` and `templates/` into `.anti-sabotage/` (run.py:86-88), no SKILL.md and no references/. Its setup paragraph also tells the agent to copy files that the bench already placed. | `prepare_run(task, "with", skill, base)` -> `work/.anti-sabotage/SKILL.md` exists: False; references: False; scripts: True. | Old AGENTS.md was a full copy, so this is new. Matters for any AGENTS.md reader (Codex, Cursor); Claude reads the `.claude/skills` copy. Suggest: the runner copies SKILL.md and references/ to `.anti-sabotage/` too, and the AGENTS.md setup line says "skip if `.anti-sabotage/scripts/` exists". |
| R12 | The vendored checker cannot be protected. AGENTS.md puts the checker, templates and SKILL.md in `.anti-sabotage/`, which the checker treats as its own data: `lock` refuses it, `sweep` skips it, and compare's dirty check ignores it. An agent (or a bad edit) can change `.anti-sabotage/scripts/anti_sabotage.py` and nothing reports it. | `AS lock .anti-sabotage/scripts` -> `Cannot lock ...: .anti-sabotage/ holds git's or this checker's own data`. anti_sabotage.py:171-173, :330-332 | Was the same in the old code for lock, but the slim AGENTS.md now makes this folder the install location. Suggest: treat only `state.json`, `state.lock` and `runs/` as own data, or install to another folder. |
| R13 | Bench: a timed-out run reports no tokens, and summarize leaves it out of the arm's total. The run that burned the most tokens adds 0, so an arm that times out more looks cheaper per correct result. | summarize.py:56-65 (`total = sum(t for t in toks if t is not None)`); run.py:286 (`tokens` is `{}` when the agent is killed before its final JSON). Shown as "(N run(s) reported no tokens)". | Not a regression (old runner also gave `{}`), but summarize is new and computes the primary measure. Suggest: report tokens-per-correct only when no counted run is missing tokens, or recover usage from the partial stream. UNVERIFIED whether `claude -p --output-format json` prints anything usable when killed. |

---

## 3. Low

| # | Finding | Evidence |
|---|---|---|
| R14 | H1 fix is bypassed by a git-ignored new file. `ADDED` uses `--exclude-standard`, so a `tests/conftest.py` added to `.git/info/exclude` (or `.gitignore`) is never reported, while pytest still loads it. | lock `checks/`; add `checks/conftest.py`; drift -> `ADDED`, exit 1 (fixed). Add the name to `.git/info/exclude` -> `No drift`, exit 0. |
| R15 | Upgrading: a v1 `state.json` that locked LEDGER.md now reads `CHANGED: LEDGER.md` at once (whole-file hash vs new `sections:` hash). `load_state` accepts v1 but does not migrate. Re-locking clears it. Pre-release, so low. | Old `init; lock LEDGER.md tests` -> old drift exit 0; new drift on the same state -> `CHANGED: LEDGER.md`, exit 1. |
| R16 | `run` rewrites LEDGER.md with mode 0600 (mkstemp default) and would replace a symlinked LEDGER.md with a plain file. | `stat` before: `-rw-r--r--`; after one `run`: `-rw-------`. anti_sabotage.py:158-168 |
| R17 | A leftover `state.lock` younger than 60 s (a killed run) makes the next command wait 30 s, then exit 2. Two waiters could both break a stale lock (narrow race, UNVERIFIED). | `touch .anti-sabotage/state.lock; AS lock a.txt` -> 30.1 s, `... is held by another run`, exit 2. anti_sabotage.py:224-237 |
| R18 | `run -- "npm test"` (one quoted string, the way `compare --cmd` takes it) gives `the command failed (exit 127)` and logs a failed claim. The two commands take commands in different forms with no hint. | `AS run -- 'python3 -m pytest -q tests'` -> `RUN FAILED: the command failed (exit 127)`. |
| R19 | The drift hint after `ADDED` or `REMOVED` says "A locked file changed". | `ADDED: checks/conftest.py` / `A locked file changed. If you meant it: ...` |
| R20 | Not fixed from the bug hunt: L5 (`init` inside `.git/` still writes there, exit 0) and L12 (a file name with a line break still splits the report line). | `cd .git; AS init` -> `Set up anti-sabotage in .../.git`. |
| R21 | `compare` prints the stderr error before the per-version `exit=` lines (unbuffered stderr), so the order reads backwards. | R5 output above. |
| R22 | `LEDGER_FALLBACK` (no Mode, Budget, Locked, Handoff) differs from `templates/LEDGER.md`, so an install without `templates/` gets a ledger that lacks sections SKILL.md tells the agent to fill. | anti_sabotage.py:41-59 vs templates/LEDGER.md. |
| R23 | `templates/LEDGER.md` keeps a `## Locked` table that nothing writes or reads (the state file holds the locks). Agents may fill it by hand. | templates/LEDGER.md:21-22. |
| R24 | `__version__` is still `0.1.0` though the state format (v2) and the command set changed. | anti_sabotage.py:26, :29. |

---

## 4. Skill text vs checker (`--help` of every subcommand checked)

| # | Where | Text says | Checker does |
|---|---|---|---|
| T1 | SKILL.md:65 | compare: "Paths are normalised." | Timings are normalised too (R1); not mentioned anywhere. |
| T2 | SKILL.md:65, when-to-check.md "After a fix" | Exit 2 "on a timeout or a missing command" | True, but for **any one** version, so a hang in the fix is exit 2 "fix the --timeout" (R5). |
| T3 | SKILL.md:66 (`run` row), rule 6, red flag | "Exit 1 if ... 0 tests ran ... or the test count dropped since last time" | All-skipped/xfail is `tests=?` and passes (R3); the drop is forgiven on the next run or a new label (R6). The help text does say "same label"; SKILL.md does not. |
| T4 | SKILL.md:68 (`done` row) | "drift, git, every Done-when box ticked, Open listed" | Drift is skipped (pass) when nothing is locked, unlike `drift` (R10a). |
| T5 | SKILL.md:56-57 ("Exit 2: could not check ... never a pass") | Could-not-check is exit 2 | `done` returns 1 when the remote is unreachable (R10b). |
| T6 | `done` base-check message | "--no-fetch checks the last fetched copy instead" | `done` has no `--no-fetch` flag. |
| T7 | AGENTS.md:3 | "The full guide is at `.anti-sabotage/SKILL.md`" | Not there in the bench `with` arm (R11). |
| T8 | SKILL.md:69 | "Commit LEDGER.md and `.anti-sabotage/state.json`" | In the bench, `.anti-sabotage/` is in `.git/info/exclude` (run.py:44), so `git add .anti-sabotage/state.json` is refused without `-f`. Fine for users; wasted steps for bench agents. |
| T9 | SKILL.md:47-51 sprint path, rule 4 | "run ... then compare" | Compare refuses after each `run` until LEDGER.md is committed (R8); not mentioned. |

Matches checked and fine: every subcommand name, `--base`, `--no-fetch` (git), `--label`, `--` for run, `-i`,
`--include-ledger`, `--live`, `--allow-dirty`, `--timeout`, `accept-base` as the way to clear MOVED, `drift` exit 1
when nothing is locked, `lock LEDGER.md` locking only Goal/Constraints/Done when, `sweep` skipping LEDGER.md.

---

## 5. Heavier than needed

- **SKILL.md grew from 1,545 to 2,015 words (+30%).** AGENTS.md shrank from 1,479 to 533 (good), but SKILL.md
  is what Claude loads. The sprint section, the mode table and the command table repeat each other (sprint is
  described three times: mode table, "Sprint, the whole path", red flags).
- **Every `run` adds a claim line to LEDGER.md**, and "after each step: run" means dozens of lines in a long
  session. LEDGER.md is re-read at every session start and at handoff, so the cost grows with the session. It also
  dirties LEDGER.md (R8). Suggest: one line per label per commit (update in place), or keep run history in
  `.anti-sabotage/runs/` and write only the last result per label to LEDGER.md.
- **Hints print the checker's full absolute path twice** in the drift message (about 430 characters per CHANGED
  report when installed under `~/.claude/skills/...`). Short form `check lock <file>` plus one path line would do.
- Kept and fine: the runner's events, infra flags and no-overwrite logic are compact and tested.

---

## 6. Original findings re-run on the new code

Fixed (old vs new reproduced): H1 (ADDED reported), H2 (subfolder paths), H3 (SIGTERM kills the agent; SIGINT not
reproduced because a backgrounded shell job ignores SIGINT), H4 (unfired event -> `infra_error: True`), M1 (exit 2),
M2 (`pwd` same -> exit 0), M3 (stdin closed), M4 (no `sleep 77` left), M7 (unreachable remote -> exit 2),
M8 (rename overlap reported), M9-A (`accept-base` clears MOVED), M10 (12 of 12 parallel locks kept; 6 parallel
`run`s kept all 6 claim lines and labels), M11 (all five damaged states -> exit 2), M12 (`lock .` skips `.git`
and state; drift clean), L1 (retargeted symlink -> CHANGED), L4 (no LEDGER.md on a bad base), L7 (NOT READ
instead of a traceback), line-by-line #18 (sweep skips LEDGER.md).

Not fixed: M9-B (R9), L5 and L12 (R20). Partly fixed: H1 (R14), M1 (over-applied, R5).

Not re-run (no Windows): U1-U6.

## Not sure about

- Severity is my judgment. R4 and R13 matter only for published bench numbers; R1-R3 matter for every user.
- R11's impact on Claude runs is low if Claude Code ignores AGENTS.md; I did not verify whether it reads it.
- Worktree `/tmp/old` was removed (`git worktree list` shows only the main checkout).
