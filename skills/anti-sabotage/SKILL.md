---
name: anti-sabotage
description: Use when work spans several sessions, agents or worktrees; before merging, pushing, submitting, publishing or handing off results someone will act on; when a goal, metric, test, scorer or data split is about to change; when a helper reports done; when a number is corrected; when the same error repeats; when a long chat is slipping; or at the start of a hackathon or short sprint with a submit at the end. Not for single questions, one-off edits, or one quick run of the tests.
---

# anti-sabotage

Long or shared work loses results quietly, most often: a user's limit broken; the goal, metric or tests drifting;
two sessions racing on one branch; a fix breaking something else; retries or extra agents burning the budget; a
"done" nobody checked. Free scripted checks catch these while you work, and one real review at the end. It describes
what happened, never intent. It fits code, research, data and sourced writing; it does not stop an agent refusing
tasks.

**Goal: a correct result by the shortest path:** fewest total tokens, redo counted (deadline mode: least clock
time). Checks go only where they prevent the most expensive redo.

## Rules

1. **Keep the user's limits.** Copy every limit the user gives (what not to change, scope, tools, style, deadlines) into Constraints in LEDGER.md, in their exact words, as soon as it is given. Re-read Constraints before each gate. A change that touches one needs the user's yes first.
2. **Freeze the target.** Lock the goal, Done when, tests, scorer, metric and data split at the start. If `check drift` exits 1, stop: log what changed, why, and who approved it. A new goal or metric needs the user's yes; run it beside the old one and report both.
3. **Fresh git state.** Run `check git` right before any statement about main and before any merge or push. On MOVED, read what changed on the base, then `check accept-base`. One writer per file; parallel writers each get a worktree. Never force-push.
4. **Old / live / new for every fix.** Run `check compare` on the version before the fix, the live base and the fix. Every difference must be one you meant; explain each under Claims.
5. **Spend where it pays.** Scripts check inside the loop; a model reviews only at the gate. One agent unless the work splits cleanly; helpers start no helpers. Two failed tries at the same step: log a dead end and change approach. At the budget, stop and report.
6. **A report is not proof.** Before repeating a helper's, tool's or earlier session's "done", open the file or diff yourself. Run tests and scripts through `check run`, never bare: it fails when 0 tests ran, the output is empty or the count dropped.
7. **Every fact traces.** Each number, link, name and quote points to a file:line, a command and its result, or a source you opened; anything else is written UNVERIFIED. After a correction, `check sweep "<old text>"` until it exits 0.
8. **One gate, one fresh reviewer.** Before done, merge, submit or publish: `check done`, then one strong reviewer in a fresh context (a helper agent in your current tool; nothing to install) given the reviewer brief, never your conclusion. Note "same model" on the claim line; a different model is a bonus. A fix round gets one re-review of the changed lines.

## Modes (write one under Mode in LEDGER.md)

- `default`: multi-session or multi-agent work. Every rule, at every gate.
- `deadline`: a hard deadline is close on bigger work. Parallel agents, each in its own worktree on its own files.
  Cut scope, not checks: drop polish, list it under Open.
- `sprint`: a 1 to 3 hour task or a hackathon. Start as below; then only `run` to test, `git` before every push,
  and at the final submit `done`, one fresh review, at most one re-review. `compare` only when a fix touches code
  others use. Claims come from `run`; write none by hand.

A hackathon split across agents: `sprint deadline`. Unsure between sprint and default: pick sprint.

## The checker

`check <command>` means `python3 <skill-dir>/scripts/anti_sabotage.py <command>`: Python 3, nothing to install, no
need to read it. Exit 0: fine. Exit 1: a problem; handle it before the next step. Exit 2: could not check, or a setup error; never a pass.

| Command | What it does |
|---|---|
| `init --base main` | Creates LEDGER.md and `.anti-sabotage/state.json`, records the base commit. No `--base` outside git. |
| `lock <files or folders>` | Records fingerprints. A folder includes its git-ignored files (tool caches such as `__pycache__` are skipped). `lock LEDGER.md` locks only Goal, Constraints and Done when. Locking 0 files is exit 1. |
| `drift` | Lists locked files ADDED, REMOVED or CHANGED. Exit 1 also when nothing is locked. |
| `run [--label NAME] -- <command...>` | Command unquoted after `--`. Exit 1 if it failed, printed nothing, ran 0 tests (skipped and xfailed don't count), gave no readable count after a known one, or ran fewer than the label's highest count (after a deliberate cut: `run --accept-count N -- <command...>`). Warns when a new label runs fewer tests than a similar command. One claim line per label in LEDGER.md, updated in place (commit "+dirty" if uncommitted); history in `.anti-sabotage/runs/`. |
| `git [--no-fetch]` | Has someone else changed the base (MOVED), or overlapped your changes? With no remote, your own commits on the base are fine. Exit 2 if the remote can't be reached. |
| `accept-base` | Re-records the base after you read its changes. The only way to clear MOVED. |
| `compare --cmd "<cmd>" --old <ref> --live main --new HEAD` | Runs one command on each version in temporary worktrees and diffs the output. Paths are normalised; timings only on test-runner summary lines. Ignores uncommitted LEDGER.md. A version that times out or lacks the command shows TIMED OUT or NOT FOUND: exit 1. Exit 2 only when every version fails the same way. |
| `sweep "<old text>"` | Finds every copy of a corrected text. `-i` ignores case. Skips LEDGER.md (`--include-ledger` to search it). |
| `done [--no-fetch]` | The gate checklist: drift (fails if nothing is locked), git, every Done-when box ticked, Open listed. Exit 2 when it could only fail to check. Prints that a fresh reviewer is still required. |

Only `state.json`, `state.lock` and `runs/` in `.anti-sabotage/` are the checker's data; anything else there (a
copied `scripts/`) can be locked. Commit LEDGER.md. Committing `.anti-sabotage/state.json` is recommended (helper
worktrees then see the locks) but optional.

## When to run what

- **Start (once):** `init`; fill Goal, Constraints, Done when, Mode, Budget; `lock LEDGER.md <tests> <scorer> <data
  split>`; `run` the tests once to prove the setup works.
- **Each session start:** read LEDGER.md (Constraints, Handoff, Open, Dead ends); `drift`; `git`.
- **After each step:** `run` the check that proves it, then `drift`.
- The other moments are in the rules above. Detail and exit-1 handling: `references/when-to-check.md`.

## Dead ends

Two failed tries at the same step: stop, add `date | tried | why it failed (the actual error) | retry only if`
under Dead ends, then change approach or ask the user. Read Dead ends before any retry; a matching retry goes ahead
only when its "retry only if" is now true.

## Helpers

Only for independent, wide reading (many sources, a short answer back) or deadline-mode pieces in separate
worktrees. Write the count into Budget. Each gets a narrow brief, a stop point, its own files and Constraints.

## Claims and handoff

Write any claim someone will act on that `run` did not log (a number, "fixed", "main is at X") as one line under
Claims. "Checked by" names who re-ran it: self, a helper, or the reviewer. No evidence: write UNVERIFIED.

```
2026-01-15 | 1,240 responses, not 1,420 | data/survey.csv: 1,240 rows (wc -l minus header) | self (not independent) | a1b2c3d
```

Long chat, re-reading the same files, or worse answers: fill Handoff in LEDGER.md (10 lines max: goal, state, last
verified commit, next step, open items, dead ends to read), then continue in a fresh session (no review needed).

## Red flags

| Thought | Reality |
|---|---|
| "The user said not to touch it, but changing it is cleaner." | It is a constraint. Ask first; log the yes. |
| "This metric shows the result better." | It is locked. Log it, ask the user, report both. |
| "It exited 2, the network is flaky, go ahead." | Exit 2 is not a pass. Fix it or say it is unchecked. |
| "Tests pass, exit code 0." | Zero tests also exit 0. Use `check run`. |
| "It's a short task, skip all this." | Use sprint mode. |
| "Another rule or gate would make this safer." | Unasked process costs tokens on every step. Add only what the user or this skill asks for. |
| "I checked it myself, that's the review." | Self-review is not independent. Label it; the gate still needs a fresh reviewer. |

## What this does not do

It does not block actions (pair it with a hook), prove work correct, or check logic and wording (the reviewer
does). It never overrides the user's own rules or safety limits. False "tests pass" claims are rare (none in one
public benchmark of 162 runs); most of the saving is in constraints, drift, races and regressions.
