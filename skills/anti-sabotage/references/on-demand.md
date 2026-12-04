# On-demand checks

Read this only before a merge, a push to a shared branch, a submit or a publish, or when the user asks for these
checks. Small jobs run no setup. The always-on core is in SKILL.md. Standing rules: in Claude Code with the plugin
installed (hooks), the hooks save the user's messages to `.anti-sabotage/requests.md` and show recent rule-like
sentences at session start (capped); otherwise (Codex, Cursor, or a skill-only install) nothing is captured
automatically: the agent runs `check rules` at session start itself and records each new rule with
`check rules add "<the user's words>"`.

Long or shared work can lose results quietly, for example: a user's limit broken; the goal, metric or tests
drifting; two sessions racing on one branch; a fix breaking something else; retries or extra agents burning the
budget; a "done" nobody checked. These scripted checks look for those. They describe what happened, never intent.
They fit code, research, data and sourced writing.

## Rules

1. **Keep the user's limits.** Copy every limit the user gives (what not to change, scope, tools, style, deadlines) into Constraints, in their exact words, as soon as given: `check constraint "<words>"`. Re-read Constraints before each gate. A change that touches one needs the user's yes first.
2. **Freeze the target.** Lock the goal, Done when, tests, scorer, metric and data split at setup. If a check reports drift, stop: log what changed, why, and who approved it. A new goal or metric needs the user's yes; run it beside the old one and report both.
3. **Fetch before every push or merge.** Before any push, merge or statement about main: `check git` (it fetches). If the base moved, read what changed, integrate, re-test, then `check accept-base`. Your own pushes are not counted as moved. One writer per file; parallel writers each get a worktree. Never force-push.
4. **Old / live / new for every fix.** Run `check compare` on the version before the fix, the live base and the fix. Every difference must be one you meant; explain each under Claims.
5. **Spend where it pays.** Scripts check inside the loop. One agent unless the work splits cleanly; helpers start no helpers. Two failed tries at the same step: log a dead end and change approach. At the budget, stop and report.
6. **A report is not proof.** Before repeating a helper's, tool's or earlier session's "done", open the file or diff yourself. Run tests and scripts through `check run`, never bare: it fails when 0 tests ran, the output is empty or the count dropped.
7. **Every fact traces.** Each number, link, name and quote points to a file:line, a command and its result, or a source you opened; anything else is written UNVERIFIED. After a correction, `check sweep "<old text>"` until it exits 0.
8. **`done` is the gate; a reviewer only when it says so.** Before done: `check done`; at an irreversible gate (merge to a shared branch, publish, submit): `check done --final`, and a reviewer if it says needed: a check failed since the last passing `done --final`, or the diff is large (over 300 changed lines or 10 files). Then one reviewer in a fresh context (a helper agent in your current tool) with the reviewer brief, never your conclusion. One per handoff to a human, not per session or push. Each review, and each re-review, is another model call.

## The checker

`check <command>` means `python3 <skill-dir>/scripts/anti_sabotage.py <command>`: Python 3, nothing to install.
Exit 0: fine. Exit 1: a problem; handle it before the next step. Exit 2: could not check, or a
setup error; never a pass.

| Command | What it does |
|---|---|
| `init --base main --goal "<goal>" --constraint "<user's words>" --done-when "<cmd>" --lock <paths> --run "<test cmd>" --mode sprint` | One call: writes and locks LEDGER.md, locks the paths, runs the tests once, prints a short command list. `--constraint`, `--done-when` repeat. Ledger stays local unless `--shared`. |
| `constraint "<words>"` | Appends a user limit. |
| `rules`, `rules add "<words>"`, `rules drop <n> --user-said "<words>"` | The user's standing rules (in Claude Code with the plugin installed, from the hooks' message log) plus hand-added ones; add or drop one by hand. |
| `status` | Session start: Mode, Goal, Constraints, Open, Dead ends, Handoff, drift, base. |
| `run [--label NAME] -- <command...>` | Works with no setup. Exit 1 if it failed, its output reports a failed test (even at exit 0), it printed nothing, ran 0 tests, or fewer than the label's highest count (an intended cut: `--accept-count N`). Exit 2 if no test count can be read: could not check. Logs one claim line per label. |
| `git [--no-fetch]` | Works with no setup. Fetches; reports MOVED (someone else changed the base) or OVERLAP. |
| `accept-base` | Re-records the base after you read and integrated its changes. |
| `done [--final] [--no-fetch]` | The gate: drift, fetch and base, the `init --run` tests; runs each Done-when box's `command` and ticks it from the result. Says whether a reviewer is needed. |
| `lock <paths>`, `drift` | Lock more later; list locked files ADDED, REMOVED or CHANGED. |
| `compare --cmd "<cmd>" --old <ref> --live main --new HEAD` | Runs one command on each version; diffs the output. |
| `sweep "<old text>"` | Finds every copy of a corrected text (`-i` ignores case). |

## Modes (`--mode`, written under Mode in LEDGER.md)

- `default`: multi-session or multi-agent work. Every rule.
- `deadline`: a hard deadline on bigger work. Parallel agents, each in its own worktree. Cut scope, not checks.
- `sprint`: a 1 to 3 hour task or a hackathon. One `init`; then only `check run`, `check git` before every push,
  `check done --final` at the end. No `compare`, no `drift` loop, no reviewer at a push: a reviewer only at the final submit,
  if `done` says needed. Write no claims by hand.

A hackathon split across agents: `sprint deadline`. Unsure between sprint and default: pick sprint.

## When to run what

- **Setup (once, at the first gate or when the user asks):** one `check init` call. No need to open the templates
  or `--help`.
- **Each session start, once set up:** `check status` (it also lists the standing rules), not a re-read of this file.
- **After each step:** `check run` the check that proves it (default mode: also `check drift`).
- Other moments: the rules above. Exit-1 handling: `references/when-to-check.md`.

## Reviewer

Give it `templates/reviewer-brief.md`, the diff, Goal, Constraints and Done when. It judges the deliverable
against the request and limits only: not the ledger, not the checker; at most 4 tool calls. Note "same model" on
its claim line. After a FAIL: fix, then a re-review of the changed deliverable lines; none when only bookkeeping
changed. More re-reviews when the user asks or `done` says needed again; each review is another model call.

## Dead ends

Two failed tries at the same step: stop, add `date | tried | why it failed (the actual error) | retry only if`
under Dead ends, then change approach or ask the user. Read Dead ends before any retry; a matching retry goes
ahead only when its "retry only if" is now true.

## Helpers

Only for independent, wide reading or deadline-mode pieces in separate worktrees. Count them in Budget. Each
gets a narrow brief, a stop point, its own files and Constraints.

## Claims and handoff

`run` logs test results. Write a claim line only for what it did not log and someone will act on (a number,
"fixed"); "checked by" names who re-ran it. No evidence: UNVERIFIED.

```
2026-01-15 | 1,240 responses, not 1,420 | data/survey.csv: 1,240 rows (wc -l minus header) | self (not independent) | a1b2c3d
```

Long chat or worse answers: fill Handoff in LEDGER.md (10 lines max: goal, state, last verified commit, next
step, open items), then continue in a fresh session that starts with `check status`.

## Red flags

| Thought | Reality |
|---|---|
| "The user said not to touch it, but changing it is cleaner." | It is a constraint. Ask first; log the yes. |
| "This metric shows the result better." | It is locked. Log it, ask the user, report both. |
| "It exited 2, the network is flaky, go ahead." | Exit 2 is not a pass. Fix it or say it is unchecked. |
| "Tests pass, exit code 0." | Zero tests also exit 0. Use `check run`. |
| "Another rule, gate or review would make this safer." | Unasked process costs tokens on every step. Add only what the user or this skill asks for. |

## What this does not do

It does not block actions, prove work correct, or check logic and wording. In Claude Code with the plugin
installed, its hooks only save messages and show rule-like sentences; in Codex, Cursor or a skill-only install
there are no hooks. It never
overrides the user's own rules or safety limits.

## Known limits

- **Done-when boxes are judged by exit code.** `done` does not count tests in a box's command, and it cannot read
  the output of every test runner (for example `node --test` with its default reporter). Put the project's test
  command in `init --run`: that one is counted.
- **`compare` sees only what the command shows.** A failure the command itself hides (for example `|| true`) is
  not seen when both versions print the same output.
- **The rule picker reads English sentence patterns.** It can miss a rule said indirectly. Add a missed rule with
  `check rules add "<their words>"`.
