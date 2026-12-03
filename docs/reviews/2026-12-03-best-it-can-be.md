# Review: is anti-sabotage the best it can be? (Dec 3, 2026)

Reviewer: Claude (Opus 5.5), fresh context, read-only except this file. I did not open `bench/tasks/` or `TASKS-LOCK.sha256`.
Read: SKILL.md, AGENTS.md, templates/, references/, evals/triggers.json, the checker (source and `--help`), the spec, `what-makes-skills-good.md`, `evidence-notes-UNCHECKED.md`. Prior art opened with `gh api` on Dec 3: superpowers (verification-before-completion, writing-skills discovery.md, .codex-plugin), claude-research-guard README, claim-check README and plugin files, show-your-work README, bench/RESULTS.md and plugin files, and the SKILL.md files of ayumitra, shisuiki and puppi3s.
Checker behaviour was tested in a throwaway repo in my scratchpad (results below).

**Contamination warning.** Spec §8 lists all 8 bench traps in plain words. Anyone who read the spec while writing the skill was not blind to the tasks, so the commit line "written blind to bench tasks" may overclaim. Some of my suggestions overlap that list. Each one is marked **[§8]** so it can be scored as "built alongside", not "held out".

## Bottom line

The rules are aimed at the right things, and keeping the checker deterministic is right. Three things hold it back. (1) The most common public failure, **ignoring a constraint the user gave in chat**, has no slot. (2) Two checker commands give wrong answers that teach agents to ignore them. (3) The good path costs many separate steps, and agents under pressure skip extra steps. Most fixes are cheap.

## 1. Missing or weak help (ranked by redo cost)

1. **Chat constraints (missing).** arXiv 2605.29442, via the evidence notes (opened by a helper, not re-opened by me): constraint violation is the top symptom at 38%. False completion is 23%. LEDGER locks *files* but has no place for "don't touch the API" or "stdlib only". The reviewer brief never checks for them either. Fix: add a `## Constraints (user's exact words)` section, and have the gate re-read it line by line.
2. **Zero-count and empty-output passes (weak).** Rule 2 says "check the count", but no tool does it. Public evidence: show-your-work bench, Sonnet 5.5 with no plugin, where the project's `npm test` ran and passed in only 15 of 18 runs (the zero-test trap). research-guard's field audit found "exit-0 gibberish" and runs with "0 evaluated items" reported as PASS. Fix: `check run -- <cmd>` records exit code, parsed pass count and output size, then fails on 0 tests, on a count that dropped since the last run, or on empty output.
3. **Runaway retries and agent spawning (weak).** This is the biggest token burn in the notes, but the sources are snippet-only and UNVERIFIED. The dead-end rule depends on the agent judging "same step", and Budget is free text that nothing meters. Fix: a failure-signature counter (see §6). **[§8]**
4. **Process drift the other way (missing).** research-guard's audit: agent-written rules and over-strict gates blocked 30–40% of data and about two-thirds of GPU runs. shisuiki's whole skill audits this failure. This skill adds gates itself, and its reviewer brief says "any check that could not run means FAIL". That is a recipe for the same bureaucracy. Fix: the reviewer also flags "rules, gates or restrictions the user never asked for", and "could not run" becomes UNVERIFIED with a reason, not an automatic FAIL.
5. **Lossy multi-turn edits (weak).** research-guard's Grafana study: all five splits were lossless, but four of five merges changed structure. `compare` catches this only if a command prints the structure.
6. **Stale outputs passed off as fresh (missing).** claude-code #11913 (per the notes). No check compares output timestamps with the commit that made them. **[§8]**

## 2. Wasted tokens

- **AGENTS.md is a full copy of SKILL.md (1,479 words).** Codex loads AGENTS.md on every turn, so this costs about 2k tokens per turn for the whole project. Cut it to 15 lines or fewer that point to the skill.
- **`check compare` is noisy.** In my test, pytest's timing line (`1 passed in 0.05s` vs `0.12s`) made it report "Outputs differ" when nothing had changed. Agents will learn to ignore it. Fix: strip timing and temp paths, and compare exit codes and parsed counts by default.
- **Unbounded reviews.** "Each fix round is reviewed again" and "review at every handoff" can loop. Cap it: one full review before submit or merge. Re-reviews cover only the changed lines, at most 2 rounds. Handoffs get no model review.
- **Too heavy for a 2-hour hackathon.** Yes. Before any code it asks for init, lock, four LEDGER sections, a claim line for every claim, `compare` after every fix and a model review at every push or merge. Light path (`Mode: sprint`): Goal, Done when and Dead ends only. No claim log. `compare` only for fixes to shared code. One `check done` and one review, before submission. The spec's "sized to risk" promises this, but the text never shows it.
- Deadline mode says it minimises clock time but keeps every gate "whole". Say plainly that one review, before submit, is the whole gate.

## 3. Likely to be skipped, and how to make the right move easiest

| Rule | Why it gets skipped | Easiest form |
|---|---|---|
| Claim log | A manual extra write per claim | `check run` appends the claim line itself |
| Lock | The agent must pick the files | `init` detects tests, scorer, eval and config files, then prints and locks them |
| Rules 2–7 at the gate | Six separate steps | One `check done`: drift + git + every Done-when command (parsed from LEDGER) + empty-evidence claims + Open listed |
| Reviewer brief | Building the packet by hand tempts you to add your conclusion | `check brief` writes diff + goal + constraints + claim evidence to one file |
| Dead end after 2 tries | "Same step" is a judgment call | The signature counter flags it |
| Handoff | Happens when quality is already low | `check handoff` pre-fills commit, Open and Dead ends |

Two more bugs found in testing. **`compare` gives a false pass.** When the test tool is missing in the temporary worktrees (no `node_modules`, no venv), old and new both exit 127 and it says "Same output on every version", exit 0. Treat a non-zero exit on every version as exit 2. **`sweep` never clears if the correction is logged.** It finds the old text in LEDGER.md, and the skill tells you to log the correction there. Skip LEDGER.md, and match number variants (1,420 / 1420).

**AGENTS.md assumes the checker sits at `.anti-sabotage/scripts/`, but nothing puts it there.** Add `check vendor`, or an install line.

## 4. Triggering

At 590 characters, starting "Use when" and listing no workflow, the description follows the superpowers rules. Problems: "longer than one sitting" is something the agent cannot see at the start of a session. "When a fix lands" fires on every bug fix. "Any language or field" is filler. Suggested wording:

> Use when work spans several sessions, agents or worktrees, or before merging, submitting, publishing or handing off results someone will act on; when a goal, metric, test, scorer or data split is about to change; when a helper reports done; when a number is corrected; when the same error repeats; or when a long chat is slipping. Not for single questions, one-off edits, or a fix verified in the same short session.

The 10 negatives in `evals/triggers.json` are too easy (cat names, regex). Add harder near-misses: "Fix the failing test in parser.py and run it"; "Commit this typo fix and push"; "Review this PR for bugs"; "Summarize these three papers"; "Set up a git worktree for feature-x"; "My agent keeps refusing to train this model, make it stop" (this is the *ayumitra* meaning of anti-sabotage); "Is Claude sabotaging my code on purpose?". Add implicit positives: "works on my machine, ship it to the judges"; "the other Claude tab finished the frontend, wire it up"; "Table 2 doesn't match the abstract"; "LB dropped after I changed the CV folds". Run each 3 times, with a held-out split (skill-creator's method).

## 5. Packaging (exact files)

Missing now: all of the below. Also, the folder (`straight-line`) does not match the skill name, and the agentskills spec requires them to match.

```
.claude-plugin/plugin.json        {"name":"anti-sabotage","version":"0.1.0","description":…,"license":"MIT"}
.claude-plugin/marketplace.json   {"name":"anti-sabotage","owner":{…},"plugins":[{"name":"anti-sabotage","source":"./"}]}
.codex-plugin/plugin.json         {"name":"anti-sabotage","skills":"./skills/","hooks":{} ,"interface":{…}}
.agents/plugins/marketplace.json  (Codex marketplace; show-your-work ships this form)
skills/anti-sabotage/SKILL.md     + scripts/ references/ templates/ (move them; plugins expect skills/)
hooks/hooks.json                  optional, off by default (see §6)
AGENTS.md                         ≤15-line snippet; INSTALL.md with one line per agent
```

`npx skills add <owner>/anti-sabotage` then finds `skills/anti-sabotage/`. **Name collision:** ayumitra and shisuiki both ship a skill named `anti-sabotage`, so it installs to the same `~/.agents/skills/anti-sabotage` path and shows twice in listings. Say how to rename on install, or ship under a unique id. Replace `<skill-dir>` in SKILL.md with a path that resolves: `${CLAUDE_PLUGIN_ROOT}` in hooks; a skill-directory variable in skill text is UNVERIFIED, so test it. Run `claude plugin validate .`. Decide whether `.anti-sabotage/state.json` is committed: helper worktrees need it.

## 6. Out-of-the-box ideas

| Idea | Evidence | Test as an arm? |
|---|---|---|
| **PostToolUse warn hook**: an edit to a locked file prints one line right away | Test-weakening and reward hacking (EvilGenie, per the notes); deterministic; never blocks | **Yes**, the best candidate |
| **Stop hook in warn mode** running only `check drift` + `check git` (no claim parsing) | show-your-work: "rules and check" = "rules only" on 5.5 models for done-claims. claim-check: hooks that block correct work get turned off. So keep it deterministic and warn-only | Yes, combined with the one above as a single "with+hooks" arm |
| **Failure-signature counter**: hash the normalised error; second match = exit 1 with a dead-end prompt | Retry-loop reports (UNVERIFIED snippets) | Yes **[§8]** |
| `check done` single gate | Guess (fewer steps get skipped less) | Part of the next skill version, not a separate arm |
| Checkpoint commits (`check save` = WIP commit + claim line) | Makes `--old` always exist; guess | No, fold it in |
| Budget meter reading session usage from the transcript | Guess; the hook input has a transcript path | Later |
| git pre-push hook | Guess; touches the user's git config | No, opt-in docs only |

Per PREREG rule 3, any of these is a new version and needs a full re-run.

## 7. Honesty

- The body handles "no intent" well ("assumes no bad intent"). But the name collides with two repos that use "sabotage" to mean the *model* throttling work. A user searching for those will install this one by mistake. The README's first line must say so. Spec §2 still says "Not anti-sabotage" above the later decision; mark it superseded.
- **Overclaims:** "seconds per run" and "`check compare` takes seconds". It runs the suite three times in fresh worktrees, with a 600 s default timeout. "Exit 1: a problem". `compare` exits 1 on timing noise. Both of these overclaim.
- Prior evidence cuts against the core pitch. show-your-work: "In 162 runs, none of them claimed success while the suite was failing, with or without". So the done-claim rules may add tokens and save little. The value has to come from constraints, drift, races and loops. The bench should show where it comes from, and the README should not lead with false-done.
- The evidence notes are still unchecked. Nothing from them should reach the README until it is re-opened.

## Ranked top 10 changes

1. Add a Constraints section (user's exact words) and check it at the gate. **cheap, evidence-backed**
2. Fix `compare`: strip timing noise; the same failure on every version = exit 2, not a pass. **cheap, evidence-backed** (tested)
3. `check run -- <cmd>`: fail on 0 tests, a dropped count or empty output; auto-append the claim line. **cheap, evidence-backed**
4. `check done`: one command for the whole gate (drift, git, Done-when commands, claims, Open). **cheap, guess**
5. Sprint mode for runs of 4 hours or less; cap reviews at 1 plus 2 delta rounds; no model review at handoff. **cheap, evidence-backed** (research-guard bureaucracy; skills research)
6. Cut AGENTS.md to a 15-line pointer and add a vendor/install step for the checker. **cheap, evidence-backed** (Codex loads it every turn)
7. Reviewer brief: flag unrequested rules and gates; "could not run" = UNVERIFIED, not automatic FAIL. **cheap, evidence-backed**
8. Packaging: `skills/` layout, the Claude and Codex plugin manifests and marketplaces, a fix for the name collision, `sweep` skipping LEDGER. **cheap, evidence-backed**
9. Harder trigger near-misses and implicit positives, run 3 times with a held-out split; tighten the description. **cheap, evidence-backed**
10. Test a "with+hooks" arm (PostToolUse warn on locked files, plus Stop warn running drift/git) and a failure-signature counter. **expensive, guess**
