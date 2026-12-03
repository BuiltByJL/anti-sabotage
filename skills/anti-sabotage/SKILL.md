---
name: anti-sabotage
description: "Use when work spans several sessions, agents or worktrees; when the user states a standing rule (never, always, don't, from now on); before merging, pushing, submitting, publishing or handing off results someone will act on; when a goal, metric, test, scorer or data split is about to change; when a helper reports done; when a number is corrected; when the same error repeats; when a long chat is slipping; at the start of a hackathon or short sprint. Not for single questions, one-off edits, or one quick run of the tests. Always, even when the rest stays unused: re-read the user's standing rules before anything that cannot be undone; run the tests before saying done and say what you did not check; before any push or merge, fetch; if the base moved, integrate and re-test first."
---

# anti-sabotage

Goal: a correct result by the shortest path: fewest total tokens, redo counted. Describe what happened, never
intent.

## Core (always on)

1. **Keep the standing rules.** They hold until the user changes them. Re-read them before anything that cannot be undone (push, merge, delete, publish); breaking one needs the user's yes.
2. **Run the tests before saying done.** Then say what you did not check. Zero tests also exit 0: use `check run -- <test command>`.
3. **Stop when answered.** Once the question in the brief is answered and checked, stop and report. More work needs a one-line reason: "my answer would change if X".

Before any push or merge, fetch (`check git`); if the base moved, integrate and re-test first.

## Where the standing rules come from

In Claude Code, the plugin's hooks save the user's messages to `.anti-sabotage/requests.md` and show recent
sentences that look like rules at session start (capped). `check rules` lists them all; the pattern can miss a
rule, so if one the user gave is not listed, `check rules add "<their words>"`. In Codex or Cursor nothing is
captured automatically: run `check rules` yourself, and record each new rule with `check rules add`.
A user lifts a rule: `check rules drop <number> --user-said "<their words>"`.

## The checker

`check <command>` means `python3 <skill-dir>/scripts/anti_sabotage.py <command>`: Python 3, nothing to install.
Exit 0 fine, 1 a problem (handle it first), 2 could not check: never a pass. Unchecked is UNVERIFIED; say so.

## On demand only

Small jobs run no setup. Read `references/on-demand.md` (locks, drift, git race check, old/live/new compare, the
`done` gate, the reviewer) only before a merge, a push to a shared branch, a submit or a publish, or when the
user asks.
