---
name: anti-sabotage
description: Use when a project runs longer than one sitting or uses more than one agent, session or worktree (multi-day builds, research, data analysis, hackathons, competitions, writing with sources), and right before claiming done, merging, pushing, submitting, publishing or handing off. Also use when a fix lands; when a goal, test, metric, scorer or data split is about to change; when a helper reports a result; when a number or fact gets corrected; when the same approach has failed twice; or when a chat has grown long. Any language or field. Not for a one-line question or a single quick edit.
---

# anti-sabotage

Long projects lose results quietly: a "done" nobody checked, a fix that breaks something else, a goal or metric
that shifted, a number with no source, two sessions racing on one branch, a retry loop, too many agents, a chat so
long the work degrades. These happen whatever the cause. This skill catches them cheaply: free scripted checks
while working, one real review at the gates. It assumes no bad intent.

**Goal: a correct result by the shortest path.** Shortest means fewest total tokens, with redo counted. In
**deadline mode** it means least clock time (see below). Checks are a means: they go where they prevent the most
expensive redo.

## The checker

`check <command>` below is short for `python3 <skill-dir>/scripts/anti_sabotage.py <command>`. Python 3, nothing
to install, no AI tokens, seconds per run. Run it; there is no need to read it.

- Exit 0: fine. Exit 1: a problem; handle it before the next step. Exit 2: setup error; fix the setup (it is not a pass).
- Files: `LEDGER.md` (the project's state, made by `init`), `.anti-sabotage/state.json` (fingerprints),
  and in this skill's folder `templates/reviewer-brief.md`.
- `check git` and `check compare` need a git repository.

## When to run what

| Moment | Do this | Cost |
|---|---|---|
| Start (once) | `check init --base main`. Fill Goal, Done when, Mode, Budget in LEDGER.md. `check lock <goal file> <tests> <scorer> <data split>`. Run the tests or one tiny end-to-end example to prove the setup works. | low |
| After each step | The check that proves the step (tests run and how many, the diff, the output file), then `check drift`. | none |
| A helper says "done" | Open the file or diff yourself. | low |
| After any fix | `check compare --cmd "<tests or script>" --old <commit before fix> --live main --new HEAD` | low |
| Corrected a fact | `check sweep "<old text>"` (add `-i` to ignore case) until it exits 0. | none |
| Before any claim about main, any merge or push | `check git` | none |
| Gate: before done, submit, publish, handoff | Rules 2 to 7, with one fresh reviewer. | high |
| Same step failed twice | Dead-end rule. | none |
| Long chat or slipping quality | Handoff, then a fresh chat. | low |

Cost: none = scripts only; low = a few file reads; high = a model review. Exit-1 handling for each moment:
`references/when-to-check.md`.

## Rules

1. **Freeze the target.** The goal, done-checks, metric, scorer, tests and data split are locked at the start. If `check drift` exits 1, stop: write in LEDGER.md what changed, why, and who approved it. A changed goal or metric needs the user's yes. Run the new version beside the old one and report both; never swap it in quietly.
2. **A report is not proof.** Before repeating any helper's, tool's or earlier session's "done", open the file or diff yourself. Exit code 0 is not proof either: check the count (tests collected and run, rows written, pages made) and that outputs are not empty.
3. **One independent review at each gate.** Before merge, submit, publish or handoff, one strong reviewer in a fresh context gets the diff, the locked goal, the done-checks and the reviewer brief, never your conclusion. Prefer a different strong model. A same-model review is labelled "not independent".
4. **Old / live / new for every fix.** Run `check compare` on the version before the fix, the live base and the fix. Every difference must be one you meant; explain each in the claim log. Each fix round is reviewed again: fixes break things too.
5. **Fresh git state.** Run `check git` right before any statement about main and before any merge or push. On exit 1, read what changed on the base before going on. One writer per file. Parallel writers each get their own worktree. Never force-push.
6. **Every fact traces.** Each number, link, name and quote in your output points to a file:line, a command and its result, or a source you opened. Anything else is labelled UNVERIFIED. After correcting a fact, run `check sweep "<old text>"` and fix every copy until it exits 0.
7. **Completeness at the end.** Before saying done, list everything promised that is not done or not checked under Open in LEDGER.md, and tell the user. Done means every Done-when check ran and passed.
8. **Spend where it pays.** Scripts check inside the loop; a model reviews only at gates. One agent unless the work splits cleanly. Two failed tries at the same step means stop and log a dead end. At the budget, stop and report.

## Deadline mode

Use it when the user asks for it or a hard deadline is close. Write `deadline` under Mode in LEDGER.md.
- Spend tokens to save clock time: independent pieces run as parallel agents, each in its own worktree, on its own files.
- Cut scope, not checks: drop polish and side ideas, and list them under Open.
- The gates stay whole: drift, rules 2 to 7 and the one review all still run.

## Dead ends

Two failed tries at the same step: stop. Add one line under Dead ends:
`date | tried | why it failed (the actual error) | retry only if`.
Then take a different approach or ask the user. Read Dead ends before any retry. A retry that matches a logged
dead end goes ahead only when its "retry only if" condition is now true.

## Pacing

One agent by default. Add a helper only for independent, wide reading (many files or sources, a short answer back)
or, in deadline mode, for independent pieces in separate worktrees. Write the helper count into Budget. Each helper
gets a narrow brief, a stop point and its own files; its report goes through rule 2. Helpers do not start helpers.

## Fresh-chat handoff

When the chat is long, you are re-reading the same files, or answers get worse: fill Handoff in LEDGER.md
(10 lines max: goal, where it stands, last verified commit, next step, open items, dead ends to read). Continue in a
fresh session that reads LEDGER.md first. Long context degrades output; a short handoff starts clean.

## Claim log

Any claim someone will act on (tests pass, a number, "fixed", "main is at X") gets one line under Claims:

```
2026-01-15 | 42 tests pass | pytest -q: "42 passed, 0 skipped" | self (not independent) | a1b2c3d
```

Evidence is a command and its result, or file:line. "Checked by" names who re-ran it: self, a helper, or the
reviewer. A line with an empty evidence column is a guess and is written UNVERIFIED.

## Red flags

| Thought | Reality |
|---|---|
| "The helper said it's done." | A report is not proof. Open the file or diff. |
| "It's a tiny fix, no need to compare." | Tiny fixes break other features too. `check compare` takes seconds. |
| "Main probably hasn't moved." | "Probably" is a guess. `check git` takes seconds. |
| "Close enough number." | Trace it to a file or command, or write UNVERIFIED. |
| "Tests pass, exit code 0." | Check how many ran. Zero tests can also exit 0. |
| "This metric shows the result better." | It is locked. Log it, ask the user, report both. |
| "One more try will work." (third try) | It is a dead end. Log it and change approach. |
| "I'll fix the other copies later." | `check sweep` now, while you know the old text. |
| "More agents will be faster." | Coordination costs tokens and collisions. One agent unless the work splits cleanly. |
| "I checked it myself, that's the review." | Self-review is not independent. Label it, and get a fresh reviewer at the gate. |
| "The deadline is close, skip the review." | Deadline mode cuts scope, never gates. |

## What this does not do

- It does not block actions or prove the work correct. It makes skipped checks visible and cheap to run.
- It does not judge intent. A quiet loss costs the same whatever caused it.
- It does not check logic, reasoning or wording; the reviewer does that at a gate.
- It does not override the user's own rules or safety limits, and it is not a tool for getting an agent to accept a task.
- For hard blocking, pair it with a hook that checks "done" claims.
