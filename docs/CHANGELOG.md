# Changelog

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
