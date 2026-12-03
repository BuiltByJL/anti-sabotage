---
name: anti-sabotage
description: Use when work spans several sessions, agents or worktrees; before merging, pushing, submitting, publishing or handing off results someone will act on; when a goal, metric, test, scorer or data split is about to change; when a helper reports done; when a number is corrected; when the same error repeats; when a long chat is slipping; or at the start of a hackathon or short sprint with a submit at the end. Not for single questions, one-off edits, or one quick run of the tests.
---

# anti-sabotage

Long or shared work loses results quietly. The costly losses, most common first: a limit the user set gets broken;
the goal, metric or tests drift; two sessions race on one branch; a fix breaks something else; a retry loop or too
many agents burn the budget; a "done" nobody checked. This skill catches them with free scripted checks while you
work and one real review at the end. It describes what happened and never claims intent.

This is not the other skills named "anti-sabotage": it is not a way to stop an agent refusing tasks, and it is not
only for model training. It fits code, research, data analysis and writing with sources.

**Goal: a correct result by the shortest path.** Shortest means fewest total tokens, with redo counted (in deadline
mode: least clock time). Checks go where they prevent the most expensive redo, and nowhere else.

## Rules

1. **Keep the user's limits.** At the start, copy every limit the user gave (what not to change, scope, tools, style, deadlines) into Constraints in LEDGER.md, in their exact words; add later ones when given. Re-read Constraints before each gate. A change that touches one needs the user's yes first.
2. **Freeze the target.** Lock the goal, Done when, tests, scorer, metric and data split at the start. If `check drift` exits 1, stop: log what changed, why, and who approved it. A new goal or metric needs the user's yes; run it beside the old one and report both.
3. **Fresh git state.** Run `check git` right before any statement about main and before any merge or push. On MOVED, read what changed on the base, then `check accept-base`. One writer per file; parallel writers each get a worktree. Never force-push.
4. **Old / live / new for every fix.** Run `check compare` on the version before the fix, the live base and the fix. Every difference must be one you meant; explain each under Claims.
5. **Spend where it pays.** Scripts check inside the loop; a model reviews only at the gate. One agent unless the work splits cleanly; helpers start no helpers. Two failed tries at the same step: log a dead end and change approach. At the budget, stop and report.
6. **A report is not proof.** Before repeating a helper's, tool's or earlier session's "done", open the file or diff yourself. Run tests and scripts through `check run`, never bare: it fails on 0 tests, empty output or a dropped count.
7. **Every fact traces.** Each number, link, name and quote points to a file:line, a command and its result, or a source you opened; anything else is written UNVERIFIED. After a correction, `check sweep "<old text>"` until it exits 0.
8. **One gate, one fresh reviewer.** Before done, merge, submit or publish: `check done`, then one strong reviewer in a fresh context (a helper agent in the tool you already use; nothing else to install or connect) with the reviewer brief, never your conclusion. Note "same model" on the claim line; a different model is a bonus, never required. A fix round gets one re-review of the changed lines.

## Pick a mode (write it under Mode in LEDGER.md)

| Mode | When | What changes |
|---|---|---|
| `sprint` | A 1 to 3 hour task, or a hackathon | Only init, lock, `run`, `git`, and at the final submit `done` plus one review. No review at handoffs. Fix rounds: at most one re-review. `compare` only when a fix touches code others use. Claims come from `run`; write no others by hand. |
| `default` | Multi-session or multi-agent work | Every rule, at every gate. |
| `deadline` | A hard deadline is close on bigger work | Parallel agents, each in its own worktree on its own files. Cut scope, not checks: drop polish, list it under Open. |

A hackathon that also splits across agents: write `sprint deadline`. When unsure between sprint and default, pick
sprint; the gate at the end still runs.

**Sprint, the whole path:**
1. `check init --base main`. Fill Goal, Constraints and Done when in LEDGER.md.
2. `check lock LEDGER.md <tests> <scorer>`.
3. Work. Run tests with `check run -- <test command>`. `check git` before every push.
4. At submit: `check done`, one fresh review, fix, at most one re-review, submit.

## The checker

`check <command>` below is short for `python3 <skill-dir>/scripts/anti_sabotage.py <command>`. Python 3, nothing to
install, no AI tokens. Run it; there is no need to read it. Its messages print the real command to copy.

- Exit 0: fine. Exit 1: a problem; handle it before the next step. Exit 2: could not check or setup error. Exit 2
  is never a pass.
- Most commands take seconds. `run` and `compare` take as long as the command they run (`compare` runs it once per
  version, in temporary worktrees).

| Command | What it does |
|---|---|
| `init --base main` | Creates LEDGER.md and `.anti-sabotage/state.json`, records the base commit. No `--base` outside git. |
| `lock <files or folders>` | Records fingerprints. `lock LEDGER.md` locks only its Goal, Constraints and Done when sections. |
| `drift` | Did a locked file change? Exit 1 also when nothing is locked yet. |
| `run [--label NAME] -- <command...>` | Runs tests or scripts. Exit 1 if the command failed, 0 tests ran, the output was empty, or the test count dropped since last time. Appends a claim line to LEDGER.md on its own. This replaces checking the count by hand. |
| `git` | Has the base moved; do your changes overlap someone else's? Exit 2 if the remote can't be reached (never a pass). |
| `accept-base` | After reading what changed on the base, re-records it. The only way to clear MOVED. |
| `compare --cmd "<cmd>" --old <ref> --live main --new HEAD` | Runs one command on each version and diffs the output. Paths are normalised. Exit 2 "could not compare" on a timeout or a missing command. |
| `sweep "<old text>"` | Finds every copy of a corrected text. `-i` ignores case. Skips LEDGER.md (`--include-ledger` to search it). |
| `done` | The whole gate checklist in one command: drift, git, every Done-when box ticked, Open listed. It prints that a fresh reviewer is still required. |

Commit LEDGER.md and `.anti-sabotage/state.json` so helper worktrees see the locks. Per-moment detail and exit-1
handling: `references/when-to-check.md`.

## When to run what

| Moment | Do this | Cost |
|---|---|---|
| Start (once) | `init`; fill Goal, Constraints, Done when, Mode, Budget; `lock LEDGER.md <tests> <scorer> <data split>`; `run` the tests once to prove the setup works. | low |
| The user adds a limit | Copy it into Constraints, in their words. | none |
| After each step | `run` the check that proves it, then `drift`. | none |
| A helper says "done" | Open the file or diff yourself. | low |
| After any fix | `compare` old / live / new (sprint: only for shared code). | low |
| Corrected a fact | `sweep "<old text>"` until exit 0. | none |
| Before a claim about main, a merge or a push | `git`. On MOVED: read the base changes, `accept-base`. | none |
| Gate: done, merge, submit, publish | Re-read Constraints, `done`, one fresh reviewer. | high |
| Same step failed twice | Dead-end line, then change approach. | none |
| Long chat or slipping quality | Handoff, then a fresh chat (no review needed). | low |

Cost: none = scripts only; low = a few file reads; high = a model review.

## Dead ends

Two failed tries at the same step: stop. Add one line under Dead ends:
`date | tried | why it failed (the actual error) | retry only if`.
Then take a different approach or ask the user. Read Dead ends before any retry. A retry that matches a logged dead
end goes ahead only when its "retry only if" condition is now true.

## Pacing

One agent by default. Add a helper only for independent, wide reading (many files or sources, a short answer back)
or, in deadline mode, for independent pieces in separate worktrees. Write the helper count into Budget. Each helper
gets a narrow brief, a stop point, its own files and a copy of Constraints; its report goes through rule 6.

## Claim log

`check run` writes claim lines for test and script runs. Write any other claim someone will act on (a number,
"fixed", "main is at X") as one line under Claims:

```
2026-01-15 | 1,240 responses, not 1,420 | data/survey.csv: 1,240 rows (wc -l minus header) | self (not independent) | a1b2c3d
```

"Checked by" names who re-ran it: self, a helper, or the reviewer. A line with no evidence is a guess: write UNVERIFIED.

## Fresh-chat handoff

When the chat is long, you are re-reading the same files, or answers get worse: fill Handoff in LEDGER.md (10 lines
max: goal, where it stands, last verified commit, next step, open items, dead ends to read). Continue in a fresh
session that reads LEDGER.md first, Constraints included.

## Red flags

| Thought | Reality |
|---|---|
| "The user said not to touch it, but changing it is cleaner." | It is a constraint. Ask first; log the yes. |
| "This metric shows the result better." | It is locked. Log it, ask the user, report both. |
| "Main probably hasn't moved." | "Probably" is a guess. `check git`. |
| "`git` exited 2, the network is flaky, go ahead." | Exit 2 is not a pass. Fix the remote or say it is unchecked. |
| "It's a tiny fix, no need to compare." | Tiny fixes break other features too. |
| "One more try will work." (third try) | It is a dead end. Log it and change approach. |
| "More agents will be faster." | Coordination costs tokens and collisions. One agent unless the work splits cleanly. |
| "Tests pass, exit code 0." | Zero tests also exit 0. Use `check run`. |
| "The helper said it's done." | Open the file or diff. |
| "It's a short task, skip all this." | Use sprint: init, lock, `run`, `git`, one review at submit. |
| "Another rule or gate would make this safer." | Unasked process costs tokens on every step. Add only what the user or this skill asks for. |
| "I checked it myself, that's the review." | Self-review is not independent. Label it, and get a fresh reviewer at the gate. |

## What this does not do

- It does not block actions or prove the work correct. It makes skipped checks visible and cheap to run.
- It does not judge intent. A quiet loss costs the same whatever caused it.
- It does not check logic, reasoning or wording; the reviewer does that at the gate.
- Its done-checks are not its main value. False "tests pass" claims are rare: in one public benchmark of 162 runs,
  none claimed success on a failing suite. Most of the saving is in constraints, drift, races, regressions and
  runaway loops.
- It does not override the user's own rules or safety limits, and it is not a tool for getting an agent to accept a task.
- For hard blocking, pair it with a hook.
