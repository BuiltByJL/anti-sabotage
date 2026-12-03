# Changelog

## 0.3.1 (2026-12-03): fixes from the fresh review

Source: docs/reviews/2026-12-03-v03-review.md. Each fix has a test in tests/test_v031.py that failed first.

### Fixed
- **B2** Done-when boxes and `init --run` holding shell operators (`| && ; > < $ ( )`) now run through the shell,
  so `python3 score.py | grep -q PASS` fails when score.py prints FAIL (it passed before). Plain commands run as before.
- **B11** A Done-when check that prints nothing (`test -f x`, `grep -q`) can pass on exit 0. `run` and the
  `init --run` test command still fail when they print nothing. (Done with B2: a `| grep -q` check is silent.)
- **B1** `lock` on a file whose fingerprint changed (or that was removed) records a "re-locked: <file>" alert, so
  the gate asks for a reviewer. Re-locking an unchanged file adds nothing.
- **B3** Only `done --final` (the irreversible gate) clears the reviewer signal and moves the diff-size baseline. A
  plain `done` mid-work keeps both, so a mid-work pass can no longer hide a drift or split a large change.
  Rule 8 (SKILL.md and AGENTS.md), the sprint line, the cheat sheet and when-to-check say `done --final`.
- **B8** New `check constraint "<the user's words>"`: appends the limit to Constraints and re-locks LEDGER.md with no
  alert (adding a limit only narrows the work). Refused (exit 1) if the ledger's locked part already drifted, so it
  cannot launder another change. Editing Constraints by hand is still drift. Rule 1 and the cheat sheet point to it.
- **B7** `init` fingerprints a plain-copy install in `.anti-sabotage/` (SKILL.md, scripts/, templates/,
  references/). While unchanged it is not counted in the diff size, `compare`'s uncommitted check or `+dirty`.
  Changed or added files count again. Chose this over the review's `info/exclude` fix so the copied checker stays
  visible to git and lockable (review R12 tests kept).
- **B9** Outside git, `init` snapshots the project files; `done` sizes the change from it (old plus new lines of each
  changed file: an upper bound, never under-counted). Folders over 20,000 files get no snapshot: size unknown,
  reviewer needed, as before.
- **Re-review N1 N2 N3 (+N4 text)** (docs/reviews/2026-12-03-v031-rereview.md): shell-mode commands run as
  `bash -o pipefail -c`, so `pytest -q | tail -3` with a failing test and `nosuchtool | tail -1` now fail (no bash:
  exit 2 "could not check"); `constraint` only appends, drops just the template placeholder lines, restores the file
  and exits 1 if any earlier line would be lost, and prints the earlier limits beside the new one. SKILL.md table
  gains the `constraint` row (init row shortened to stay within the 1,300-word body budget). Tests `test_n*` in tests/test_v031.py failed first.

### Changed tests
- `test_reviewer_needed_after_a_checker_failed_then_cleared_by_a_pass` now clears with `done --final` (B3).
- `test_reviewer_needed_when_the_diff_size_is_unknown` now removes the snapshot to reach the unknown case (B9).
- `constraint` added to the command list in test_portability.

### Skipped
- **B10** (base integration makes the diff large): measuring from the merge-base with the base would count the
  agent's own work as zero after its own push to the base (0.3.0 updates the base on an own push), a false
  "Reviewer: not needed". A safe fix needs commit attribution (B4). Left for after the locked test.
- **B4, B5, B6, B12, B13** and sections 2-3 of the review: not in this task's scope.

`__version__` and both plugin manifests 0.3.1. SKILL.md body still at most 1,300 words.

## 0.3.0 (2026-12-03): lighter

Why: a small overhead study (docs/v03-findings-task-free.md; 4 runs where the skill engaged, 3 where it did not,
every cell n = 1, so leads, not results) found the fresh reviewer at every gate was about 47% of the overhead and
changed no graded outcome in 4 of 4 runs; ledger bookkeeping was about a third; re-reading the skill at each session
start, `compare` on new behaviour, and a false "base moved" after the agent's own push cost turns for nothing. The
remote-state check before a push, `run` and `sweep` paid off or were cheap.

### What changed
1. **Conditional reviewer.** `done` is the gate. A fresh reviewer runs only at an irreversible gate (merge to a
   shared branch, publish, submit) and only when `done` prints "Reviewer: needed": a check failed since the last
   passing `done` (drift, MOVED or OVERLAP, a `run` with 0 tests, no count or a dropped/lowered count, or a failing
   test or Done-when check at a `done`; a test failing during normal work does not count), or the diff is large
   (over 300 changed lines or over 10 files since the last passing `done` or since `init`, uncommitted and new
   files counted, LEDGER.md not), or the size cannot be measured. One reviewer per handoff to a human, not per
   session or push.
2. **Narrow reviewer brief.** Deliverable against the request and Constraints only; no ledger review, no checker
   source, at most 4 tool calls; edge cases outside the request are listed but do not decide the verdict; no
   re-review when only bookkeeping changed.
3. **No false MOVED on your own push.** When the remote head only went forward and every commit on it is already in
   local history, `git`, `done` and `status` report OK and update the recorded base themselves. A rewound or
   force-pushed base, or anyone else's commit, is still MOVED.
4. **One-call setup.** `init --goal --constraint --done-when --lock --run --mode` writes and fills LEDGER.md, locks
   it and the paths, runs the tests once and prints a cheat sheet of at most 10 lines (the test output is shown only
   on failure). A missing lock path is refused before anything is written.
5. **One-call gate.** `done` = drift + fetch and base + the locked test command (`init --run`) + every Done-when box
   holding a `` `command` `` is run and ticked or unticked from that run + Open items + the reviewer decision.
6. **Ledger local by default.** `init` adds LEDGER.md and the checker's state (`state.json`, `state.lock`,
   `runs/`) to `.git/info/exclude`, so they are not committed or pushed; `--shared` keeps them visible to git.
   `sweep --include-ledger` still searches the local ledger. Claim lines are written by hand only for what `run`
   did not log.
7. **Real sprint mode.** No `compare`, no `drift` loop, no reviewer at a push; at most one reviewer, at the final
   submit, if `done` says needed. Session start in every mode is one `status` call (Mode, Goal, Constraints, Open,
   Dead ends, Handoff, drift, base), not a re-read of SKILL.md.
8. **Push rule in the always-loaded text.** The SKILL.md description and the top of AGENTS.md carry: "before any
   push or merge, fetch; if the base moved, integrate and re-test first." Rule 3 now says the same.

Also: SKILL.md body cut from 1,499 to 1,300 words (AGENTS.md grew from 543 to 615: it now carries the one-call setup and the push rule); new `status` command; `__version__` and plugin manifests 0.3.0;
SKILL-LOCK.sha256 regenerated for the new files.

### What protection is kept
- Rule 1, the user's limits in their exact words, re-read before each gate; `status` shows them at session start.
- Rule 2, the frozen target: locks, drift (now reported by `status` and `done` too), the user's yes for a new goal.
- Rule 6, a report is not proof: `run` still fails on 0 tests, empty output or a dropped count; `done` now re-runs
  every Done-when command itself instead of trusting a hand-ticked box (a hand-ticked box whose command fails is
  unticked).
- Rule 7, every fact traces; `sweep` unchanged.
- Rule 4, old / live / new `compare` for every fix, in default mode.
- The base check before a push or merge, which caught a real concurrent change both times one happened.
- The reviewer still runs, fresh and without the author's conclusion, whenever a check signalled trouble or the
  change is too large to judge from the scripts alone.

### What is weaker, on purpose
- A small, clean change now passes an irreversible gate with scripts only (no model review). The study saw no graded
  outcome change from those reviews; this is a small sample and could be wrong (UNVERIFIED at scale).
- Helper worktrees no longer see the ledger or locks through git by default; give helpers the Constraints in their
  brief, or use `init --shared`.
- The reviewer no longer re-runs the claim lines; `done` re-runs the Done-when commands instead.
