# Changelog

## 0.4.1 (2026-12-03): fixes from the v0.4 reviews

Mostly fixes, plus some new behaviour listed below (`run` and `git` with no setup, `run --no-count`,
`init --no-tests`, a mocha count). The always-on text stays short. Not measured: nothing here is claimed to save
tokens or to catch mistakes; that needs the counted test.

- Session-start text cut to a ~40-word core; rules shown only when saved; checker optional (lower per-turn cost).
- Descriptions shortened: SKILL.md `description` 784 to 289 characters (loaded every session); plugin
  descriptions 415 to 193 (Claude Code plugin and marketplace) and 396 to 172 (Codex).

### Done gate (`check done`)
- The tests now run from the folder they were set up in (saved as `test_cwd`), not always the project root. State
  saved by 0.4.0 or older has no folder: the gate says so and flags it for review.
- If that folder no longer exists, the gate says "could not check" instead of running from the wrong place.
- The locked-files check now runs after the test and Done-when commands, so a command that rewrites a locked file
  is caught.
- A branch that accepted the base as read but never merged or rebased onto it is reported as BEHIND (`git` and
  `done`), and `accept-base` says so when it is run.

### No false all-clear
- Test counts: skipped, xfailed, deselected, todo and pending tests no longer count as run; xpassed does. Jest and
  vitest count only passed and failed. Added mocha. Go "[no test files]" counts as 0 tests.
- `compare` stops with "could not compare" when every version failed.
- `git status` failing (not a git folder, git error) is "could not check", never "clean" or "no changes"; another
  copy of the repo that cannot be read is listed in a NOTE.
- `rules` and `rules add` / `drop` say "could not read saved rules" or "rule not saved" instead of printing no
  rules or "Added" when the log is unsafe or unwritable.
- The hook warns when a message is not saved (as a JSON `systemMessage`, which Claude Code shows to the user,
  plus a stderr line for the debug log; the prompt still goes through), and session start prints a line when it
  cannot read the rules, instead of printing nothing.
- `git` with fetch: when the local repository cannot be read (a corrupt index, say), the message says so and shows
  git's error line, instead of "could not reach the remote".
- `run`: a test command whose output has no readable test count is "could not check" (exit 2), not a pass. For a
  command that is not a test command, `run --no-count -- <command>` passes on exit 0 and prints UNVERIFIED.
- `run` and `done`: when the output reports a failed test but the exit code was 0 (`| tee`, `|| true`), the run is
  reported as failed. Only runner summary lines count (pytest, unittest, jest, vitest, go, cargo, mocha, TAP).
- `run`, `done` and `compare` start a command the same way. A pipe runs under bash with `pipefail`; with no bash it
  is "could not check" (exit 2), not a guess.
- `git` and `done`: when another copy of the repo cannot be read, the result is "could not check" (exit 2) and
  never "No race found" or a pass; `status` says the same.
- `done` names "could not check" apart from a failure, and a problem found stays exit 1 when something else could
  not be checked. Done-when commands run from the project root (the header says so) and need no test count.

### Works with no setup
- `check run` and `check git` now work in any folder with no `check init`. `run` runs and reports and saves
  nothing; `git` compares the branch with its upstream (or `--base`) as it is now, and says if the upstream has
  commits this branch lacks. No upstream and no `--base` is "could not check". `run --accept-count` needs setup.

### Base, test counts and "could not check" (checker, fourth review round)
- One BEHIND rule in `git`, `done` and `status`, with or without setup: after the fetch, if the base (`--base`,
  else the recorded base, else the upstream) has commits that are not in HEAD, the result is BEHIND (exit 1) with
  the count. This used to be skipped for `git --base main` (with no setup, or set up with no base), for
  `--base origin/main`, and for a branch already behind when `init --base` recorded the base. `accept-base` clears
  MOVED only, never BEHIND. Set up with no recorded base, `git` now uses the upstream.
- With no setup and no `--base`, `git` also checks the remote's default branch (`origin/HEAD`, else `origin/main`
  or `origin/master`) and reports BEHIND for it. When none of them exists, a NOTE says "could not check the
  default branch" and the result is exit 2, not "No race found".
- `git` fetches with `--prune`. An upstream branch deleted on the remote is "could not check: upstream branch
  <name> no longer exists" (exit 2), not a comparison with the stale copy. Outside a git repository the message
  says "not a git repository" (exit 2).
- Test counts: a go package line counts only in go's own format (`ok <package> <time>s` or `(cached)`, optional
  coverage), so `ok build-finished` or a TAP `ok 1 - x` line is not one. TAP output (plan `1..N` or
  `TAP version`) is read from its `# tests` / `# pass` / `# fail` / `# skip` / `# todo` summary, or else from its
  `ok` lines; a `# SKIP` or `# TODO` test never counts as run. `go test -v` where every test was skipped counts 0.
- `done` with no test command recorded no longer passes: it says "Tests: none recorded: UNVERIFIED" and exits 2.
  New `init --no-tests` declares a project with no tests; `done` can then pass, and its last line is
  "UNVERIFIED: this project declares no tests". A Done-when command whose output has a runner summary keeps the
  count rules (0 tests run or a reported failure leaves its box unticked; tests added).
- Another worktree in a folder that cannot be read is "could not check: <path>: permission denied" (exit 2). It
  used to be skipped as gone, because git marks such a folder prunable too. A missing folder is skipped only when
  git marks it prunable. A test folder that cannot be entered is "could not check" in `done`, not a traceback.
- `compare` reads runner summaries the way `run` does: a version that exits 0 but reports failures, or ran 0
  tests, is named; when every version failed that way, the result is "could not compare: every version failed"
  (exit 2).
- `done`: when git fails while sizing the diff (a damaged index, say), the reviewer reason names git's error
  ("git failed: <git's error line>") instead of "no git commit to measure from".

### Base and compare (checker, fifth review round)
- `done` and `status` find the base with the same function as `git`: the recorded base, else the branch's
  upstream, else the remote's default branch (`origin/HEAD`, else `origin/main` or `origin/master`). Set up with
  no recorded base (plain `init`, or `init --no-tests`), they used to print "no base recorded (skipped)" and pass
  while `git` in the same repo reported BEHIND; `done --final` then cleared the BEHIND alert. Now BEHIND makes
  `done` NOT DONE (exit 1), so `done --final` keeps the alert until the branch holds the base's commits. When no
  base can be found (no recorded base, no upstream, no remote default branch), `git`, `done` and `status` say
  "could not check: no base branch" (exit 2). A folder that is not a git repository has no base: `done` says so
  and checks the rest. A set-up `git` on a branch with no upstream now also falls back to the default branch.
- A base on a remote not named origin (`git --base upstream/main`, or a recorded base of that form) is fetched
  from that remote. It used to fetch only origin and compare with a stale copy, with no note. When the fetch
  fails, the result is "could not check: could not fetch <remote>" (exit 2).
- With a damaged git index, `done` now reports git's error in the base step ("git status failed (fatal: ...)")
  and stops at "could not check" before the diff is sized.
- `compare`: a stop (SIGTERM or Ctrl-C) while `git worktree add` was still running left that worktree's record
  behind (listed as prunable by `git worktree list`), because the worktree was noted only after the add returned.
  It is now noted before the add; a half-made worktree's folder is deleted and its record removed. A record that
  still cannot be removed is named on stderr with the command to remove it. The test that sent SIGTERM now waits
  for the command to start (a marker file) instead of polling `git worktree list`, which can itself fail while
  the add is writing the record.

### Known limits
- Done-when boxes are judged by exit code. A test runner whose output the checker cannot read (for example
  `node --test` with its default reporter) is not counted there; put the project's test command in `init --run`,
  which counts tests.
- `compare` cannot see a failure the command itself hides (for example `|| true`) when both versions print the
  same output.
- The rule picker reads English sentence patterns and can miss a rule said indirectly; add it with
  `check rules add`.
- Listed in `references/on-demand.md` under "Known limits".

### Prompt-log privacy (Claude Code hooks)
- `.anti-sabotage/requests.md` is added to `.git/info/exclude` before anything is written; if that fails, or the
  file is tracked by git, a symbolic link or outside the project, the message is not saved and a warning is shown.
- The state folder and log are created private to the user. Writes from two sessions at once are locked, so
  neither loses or mixes entries. Windows falls back to a lock file.
- `init` adds its lines to `.git/info/exclude` with the hook's own function, under the same lock, appending
  instead of rewriting the file, so a message captured at the same moment loses no exclude line. A checker copied
  without the hook file says it could not add them.
- Very long messages keep their head and tail with a marker; hook input is read with a size limit and a message
  over it is not saved and says so.
- Git is asked, not guessed: when git cannot confirm the log is kept out of git (a bad `GIT_DIR`, a linked worktree
  whose admin folder moved), nothing is written and a warning is shown. A folder with no git anywhere is still
  written. The checker's `init` refuses a git folder git cannot read.
- Session start says when its own input could not be read, when the core file is missing or unreadable, and when
  the checker file is missing. `{check}` in the core is replaced with the checker's exact path, quoted.

### Rule picker (what session start shows)
- Better at telling a rule from a statement of fact or tool output: quoted text, error blocks and wrapped lines
  are handled; a short quote inside the user's own rule stays.
- A long rule is shown as head, marker and tail, with a pointer to `check rules`, never silently cut.
- Log entries are numbered (`#<n>`), so session start can read only the end of a big log and still order hand
  changes (`rules add` / `drop`). Logs from 0.4.0 still read.
- The picker can miss a rule. SKILL.md says to run `check rules` and add any missing rule with `check rules add`.
- It now also shows rules with no always/never/must: "Please keep answers short", "Tabs, not spaces", "No emojis
  in UI copy", "Ask me before deleting anything", "We follow PEP 8", "Every function gets a docstring".
- A sentence that only reports, complains, reassures or guesses ("it must have been the cache") is not shown; a
  sentence that holds both a rule and a report is shown.
- The picker reads English only. SKILL.md and the picker's docstring say so; `rules add` keeps a rule in any language.

### Startup cost
- Session start and `check status` read only the last 256 KB of the log and say so when older messages were not
  read; `check rules` reads all of it.
- The whole block printed at session start (core and rules) stays within about 400 tokens (estimate: 3.5 ASCII
  characters per token; each non-ASCII character counted as one token).

### Core printed at session start
- New `skills/anti-sabotage/core.md`: the three core rules, printed first by the `SessionStart` hook. If the file
  is missing, only the rules print.

### Text and YAML header
- SKILL.md `description` is now quoted, so the YAML header parses everywhere (the unquoted colons broke strict
  parsers).
- SKILL.md says where the rules come from: in Claude Code the hooks save the user's messages and show recent
  rule-like sentences at session start (capped); in Codex and Cursor nothing is captured automatically. AGENTS.md,
  `on-demand.md`, `when-to-check.md` and `reviewer-brief.md` say the same and drop wording that implied intent
  ("deliberate"), "catch" claims and "once at the start" setup (setup is on demand).
- `pyproject.toml`: a `test` extra (pytest, pyyaml).

## 0.4.0 (2026-12-03): rules saved by hooks (Claude Code), tiny core, heavy checks on demand

Spec: docs/specs/2026-12-03-v04-spec.md. Council: docs/council/2026-12-03-v04-verdict.md. Not tested yet: the
counted test against `without` and `reminder` on new blind tasks is a separate step.

### Added
- **Hooks (Claude Code plugin, `hooks/hooks.json`; `scripts/anti_sabotage_hook.py`, standard library only).**
  `UserPromptSubmit` appends each user message with a UTC timestamp to `.anti-sabotage/requests.md` and prints
  nothing. `SessionStart` (every source) prints the sentences of past messages that read as standing rules
  (never / always / don't / must / from now on / for all the work / every time / keep it ...), dated, newest last,
  repeats shown once, code lines skipped (questions are not: see the fourth review below), capped at 25 lines and 1,600 characters (about 400 tokens),
  with a line saying how many older ones are not shown. Nothing when there are none. Any error: prints nothing,
  exits 0, so a hook never blocks or fails a session. Both log files are added to `.git/info/exclude`.
- **`check rules`** lists the rules; `rules add "<words>"` adds one by hand; `rules drop <number or text>
  --user-said "<words>"` drops one and keeps the user's words in `.anti-sabotage/rules.md` (no words: exit 2). A
  rule said again after a drop is back. `status` and the cheat sheet show the rules. A checker copied without the
  hook file still runs; `rules` then exits 2 and says what is missing.
- `bench/run.py`: the `with` arm writes project `.claude/settings.json` hooks built from `hooks/hooks.json`, pointing
  at the skill copied into `.claude/skills/` (runs use `--setting-sources project`). `without` and `reminder`
  unchanged.

### Changed
- SKILL.md body 1,300-word budget -> 300 (now under 300); AGENTS.md 700 -> 200. The always-on core: keep the
  standing rules and re-read them before anything that cannot be undone; run the tests before saying done and say
  what you did not check; stop once the brief's question is answered and checked (trial, measured separately);
  fetch before any push or merge.
- Rules 1-8, the checker table, modes, reviewer, dead ends, helpers, claims and red flags moved unchanged to
  `references/on-demand.md`, read only before a merge, shared push, submit or publish, or when asked. Small jobs
  run no setup. The checker's behaviour (every 0.3.1 fix) is unchanged.
- AGENTS.md tells Codex / Cursor to read `.anti-sabotage/requests.md` at session start and to record a rule with
  `check rules add` (no hooks there). README says capture is automatic only in Claude Code.
- `requests.md` and `rules.md` are the checker's own data: never locked, searched or counted in the diff.

### Changed tests
- tests/test_skill_text.py: word limits 300 / 200; 3 shared core rules instead of 8; the kept protections are
  checked in `references/on-demand.md`; new checks for the core phrases, the on-demand pointer, the AGENTS.md
  session-start line and the README line.
- tests/test_portability.py: `rules` in the command list; the encoding checks also scan the hook script; version.

### Checked
- `claude plugin validate .` (Claude Code 2.1.335): passed; one advice-level warning, no plugin icon.
- Real Claude Code 2.1.335, `claude -p --setting-sources project` with the bench-style project hooks, two sessions in
  a scratch repo: the first message was logged; the second session quoted the rule the hook showed.

### Fix round after one fresh review (same model)
- Verdict FAIL: rule lines written as `* ` bullets, nested (indented) bullets, with a trailing `;`, with an HTML tag,
  or ending in a question tag ("Never delete the db, ok?") were logged but never shown. Now only code inside a
  ``` fence or a line starting `//`, `/*`, `#!` or ending in `{`/`}` is skipped, and only a sentence that ends in
  `?` and starts like a question (do / is / can / what ...) is skipped.
- `rules drop` also hides earlier sentences that quote the dropped rule (the message that lifted it).
- `status` uses the same 25-line cap as the hook.
- The `with` arm merges the hooks into a task repo's own `.claude/settings.json` instead of overwriting it.
- The description again lists: a number corrected, the same error repeating, a long chat slipping, a hackathon or
  sprint start, the scorer. on-demand.md again says it fits code, research, data and sourced writing.
- Re-review of those lines (FAIL, two new bugs, fixed with tests first): a drop removed every rule containing the
  dropped text ("Never push." hid "Never push to main.", exit 0: a false all-clear); now it removes exactly that
  rule plus the user's `--user-said` sentence. Questions like "Don't you always use pytest?" were shown as rules;
  now a `?` sentence is a rule only when it starts with an order (never / always / don't ..., not followed by
  you / we / I / they) or ends in a tag (", ok?", ", right?"). "or one quick run of the tests" is back in the
  description. Trade-off kept: code pasted outside a ``` fence (an indented line, a line ending in `;`) can now
  show as a rule.
- Third review (FAIL, fixed with tests first): a drop also hid every rule sentence in the `--user-said` words, so
  "... Never push to main." in those words silently hid that rule (a false all-clear). Now a drop removes exactly
  the named rule and nothing else; the lifting message may still show, and `rules drop` says so. Orders ending in
  "?" ("You must never push to main, is that clear?", "Don't you dare push?") were lost; now a "?" sentence with a
  rule word is shown unless it plainly starts like a question (a question word, or a helping verb before a subject:
  "do you", "are we", "don't you"). Leaning toward showing: "You always use pytest, right?" now shows as a rule.
  Two tests changed to this agreed design: the lifting message is no longer hidden, and "You always use pytest?"
  is no longer required to be hidden.
- Fourth review (FAIL, fixed with tests first): the question test hid real orders ("Do this every time, ok?",
  "When you push, always run tests first, ok?", "Can you never push to main?"). Three tries at telling questions from
  orders by pattern each broke other cases, so that approach is dropped (logged as a dead end): every sentence
  with a rule word now shows, "?" or not. The cost is that questions like "Do you always use pytest?" can appear in
  the list; no rule is lost to the question test. This replaces the question rules in the rounds above. Three tests
  that required questions to be hidden were rewritten to the new design, as the user approved.
- Not changed (judged acceptable or out of scope): an early rule can be pushed out of view by 25 newer rule
  sentences (the spec's cap; a count line says how many are hidden); drop order assumes the log is only appended
  to; a very large log is read whole (39 MB took 5.5 s against the 10 s hook timeout).

SKILL-LOCK.sha256 refreshed (now also the hook script, on-demand.md and hooks/hooks.json). PREREG and task locks
untouched.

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
