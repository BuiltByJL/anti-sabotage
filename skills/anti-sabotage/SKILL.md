---
name: anti-sabotage
description: "Use when work spans several sessions, agents or worktrees; when the user states a standing rule (never, always, don't, from now on); before merging, pushing, submitting, publishing or handing off results someone will act on; when a goal, metric, test, scorer or data split is about to change; when a helper reports done; when a number is corrected; when the same error repeats; when a long chat is slipping; at the start of a hackathon or short sprint. Not for single questions, one-off edits, or one quick run of the tests. Always, even when the rest stays unused: re-read the user's standing rules before anything that cannot be undone; run the tests before saying done and say what you did not check; before any push or merge, fetch; if the base moved, integrate and re-test first."
---

# anti-sabotage

Goal: a correct result by the shortest path: fewest total tokens, redo counted. Describe what happened, never
intent.

## Core (always on)

1. **Keep the standing rules.** Re-read them before anything that cannot be undone (push, merge, delete, publish); breaking one needs the user's yes.
2. **Run the tests before saying done.** Then say what you did not check. Zero tests also exit 0: use `check run -- <test command>`.
3. **Stop when answered.** Once the brief's question is answered and checked, stop and report. More work needs a reason: "my answer would change if X".

Before any push or merge, fetch (`check git`); if the base moved, integrate and re-test first.
`check run` and `check git` work in any folder with no setup.

## Where the standing rules come from

In Claude Code with the plugin installed (hooks), they save the user's messages to `.anti-sabotage/requests.md`
and show recent sentences that look like rules at session start (capped). `check rules` lists them all. The pattern
reads English only and can miss a rule: if one the user gave is not listed, `check rules add "<their words>"`.
Otherwise (Codex, Cursor, a skill-only install) nothing is captured: at session start run `check rules` yourself
and add new rules the same way.
A user lifts a rule: `check rules drop <number> --user-said "<their words>"`.

## The checker

`check <command>` means `python3 <skill-dir>/scripts/anti_sabotage.py <command>`: Python 3, nothing to install.
Exit 0 fine, 1 a problem (handle it first), 2 could not check: never a pass. Unchecked is UNVERIFIED; say so.

## On demand only

Small jobs run no setup. Read `references/on-demand.md` (setup with `check init`, locks, drift, compare,
the `done` gate, the reviewer) only before a merge, a shared-branch push, a submit or a publish, or when the user
asks.
