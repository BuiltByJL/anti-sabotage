# straight-line: design (Dec 3, 2026)

Status: design approved section by section by Jayden in chat (Dec 3, 2026). Not built. Not public.

## 1. Goal

Help anyone running a long AI-agent project (research, data analysis, multi-day builds, hackathons, competition
builds) reach a **correct result by the shortest path**. "Shortest" means fewest total tokens with redo work counted,
in the default mode; in **deadline mode** it means least clock time, spending more tokens on parallel agents.

Checks are a means, not the point. They go where they prevent the most expensive redo, and nowhere else.

Done when (for v1):
- [ ] The skill runs in Claude Code and Codex.
- [ ] The test set (8 tasks) has been run with and without the skill, 3 runs per task, and every run is reported.
- [ ] The README states only what the test set and opened sources support.
- [ ] Codex has reviewed code and claims independently.
- [ ] Jayden has given his typed yes before anything goes public.

## 2. Framing and name

- Name: **straight-line** (the shortest correct path; Jayden's pick, Dec 3). The claim log keeps the
  "chain of custody" idea: every claim records who did the work, what evidence backs it, who checked it, and
  against which version.
- Not "anti-sabotage". "Sabotage" implies intent. Jayden's own Nov 26 review found no evidence of intent; public
  evidence shows shortcuts, unchecked claims, ignored constraints and regressions. The skill guards against those,
  whatever the cause.
- README may say: agents sometimes game tests or claim false success (published, citable studies). README may NOT say
  "many people say Claude sabotages work" unless a real, opened source supports it. Default: leave it out.
- Name history: "chain-of-custody" was dropped because `gh search repos` found smaharj1/chain-of-custody (a Claude
  Code agent-team repo) and Helixar-AI/HDP; an earlier one-search Brave check had missed them. `gh search repos`
  for "straight-line agent" found nothing (Dec 3). Re-check right before going public.

- **Name decision (Jayden, Dec 3, later): rename to `anti-sabotage`.** He chose it after seeing the other
  "anti-sabotage" skills (ayumitra: "stop refusing ML work"; shisuiki: obstruction audit; puppi3s:
  integrity guardrails) and research-guard's "DoNotSabotage". Conditions kept: the text never claims intent ("guards
  against shortcuts, unchecked claims and regressions, whatever the cause"); the README's first lines say what makes
  it different (general long projects, speed/tokens, measured with/without results) and that it is not a
  "stop refusing" skill. Rename of folder, repo, skill name and checker command happens in one pass after the
  current build agents finish.

## 3. Who it is for

General users, not Jayden's setup. Design from public evidence first; Jayden's farm v2 run is one example set among
many. No PC-Farm paths, accounts or tools in the skill.

## 4. What already exists (and what this adds)

Already covered by others: "done" claims without proof (show-your-work x2, claim-check x3, agent-guard,
make-no-mistakes, superpowers verification-before-completion); anti-hallucination advice (Telos-evals and others);
per-file edit locks (edit-guard).

This skill adds the **long-project layer**:
1. Locked goal, done-checks, metric and scorer, with drift detection, for any project (not only tests, not only
   research).
2. Git race checks at the branch, merge and push level (not file locks).
3. Helper and subagent reports never trusted without opening the file or diff.
4. Old / live / new comparison for every fix, and re-review of every fix round.
5. Speed discipline: budgets, retry caps, dead-end log, agent pacing, fresh-chat restarts.
6. All of it sized to risk, so checking does not itself waste tokens.

The skill links to existing "done" checkers rather than rebuilding them.

## 5. Evidence that shaped the design

Full notes: `docs/evidence-notes-UNCHECKED.md` (from helper agents; every source must be opened by Claude before it
is cited publicly). Main points:
- Biggest token burn: runaway agent spawning and retry loops (self-reported GitHub issues; Anthropic measured
  multi-agent at ~15x chat tokens).
- Most common failure: ignoring a given constraint (38% of problem episodes in a 20,574-session study,
  arXiv 2605.29442); false completion 23%.
- Long input degrades every model tested (Chroma, context rot).
- Prompt-only rules change the report more than the behaviour (secondary source) -> use small deterministic scripts.
- One strong, fresh-context reviewer at the end: a few points better at ~0-25% extra cost (2026 paper, to verify).
  Cross-model helps only if the other model is strong.
- Deterministic gates (counts, diffs, git status) are cheap; LLM-driven checks on every step are what users complain
  about as too costly.

## 6. Design: three layers sized to risk

| Layer | When | What | Cost |
|---|---|---|---|
| 1. Start right | Once | Write goal, "done when" checks, metric/scorer; lock them (`straightline init`). Check the environment works before the first real run. Set a token or time budget and a stop rule. Pick mode: default or deadline. | Small, once |
| 2. Cheap loop | Every step | One agent by default; helpers only for independent wide reading (more in deadline mode). Retry cap; every failed approach goes in the dead-end log with why. Short state in LEDGER.md; restart fresh instead of dragging a long chat. Deterministic checks only (test count, diff, `straightline drift`, `straightline git`). | Seconds |
| 3. Gates | Before merge, submit, publish or handoff | One strong fresh-context reviewer gets the diff and the locked goal, not the agent's conclusion. `straightline compare` old/live/new on fixes; re-review every fix round. `straightline git` right before any "main is X" claim or merge. Every number, link and name traced to a file, command or opened source, else UNVERIFIED; `straightline sweep` for corrected facts. Completeness check: "what did we say we'd do that isn't done or checked?" | Heavier, rare |

Deadline mode widens layer 2 (parallel agents, each in its own worktree) and never skips layer 3.

### The rules (SKILL.md / AGENTS.md)

1. Freeze the target. Changes run beside the frozen version and are logged, never swapped in silently.
2. A report is not proof. Open the file or diff before repeating any helper's "done".
3. Independent review before anything ships. Reviewer gets code, not conclusions. Same-model review is labelled
   "not independent".
4. Every fix: old / live / new comparison. Every fix round: reviewed again.
5. Re-check git right before any claim about main or any merge. One writer per file. Worktrees. Never force-push.
6. Every number, link and name traces to evidence, else UNVERIFIED. Fix every copy of a corrected fact.
7. Completeness check at the end.
8. Speed: budget and stop rule; retry cap; dead-end log read before retrying; agent pacing; fresh chat with a short
   handoff when context is long or quality slips.

## 7. Components

```
straight-line/
├─ SKILL.md            rules, short (Claude Code); trigger: long, multi-session or multi-agent work
├─ AGENTS.md           same rules for Codex, Cursor and other agents
├─ scripts/straightline.py      one checker, Python 3 standard library only, macOS/Linux/Windows
├─ templates/          LEDGER.md (state, locked items, claim log, dead ends) and reviewer-brief.md
├─ examples/           research, hackathon, multi-day build, competition
├─ bench/              8 trap tasks + runner + deterministic graders
├─ docs/evidence.md    every source, opened and checked
└─ README.md, LICENSE
```

`straightline` commands (no AI tokens, seconds each; exit code non-zero on a problem):

| Command | Answers |
|---|---|
| `straightline init` | Creates LEDGER.md; records SHA-256 of every locked file listed in it. |
| `straightline drift` | Did any locked file change since it was locked? Lists each, with old and new hash. |
| `straightline git [--base main]` | Fetches; has the base moved since the recorded commit? Which of my changed files also changed on base? Which other worktrees have uncommitted changes? |
| `straightline compare --cmd "<command>" --old <ref> [--live <ref>] --new <ref>` | Runs the command in temporary worktrees for each version; shows output differences and exit codes. |
| `straightline sweep "<text>"` | Lists every file and line holding that text (or number), so a correction reaches every copy. |

LEDGER.md claim line format: `date | claim | evidence (command+result or file:line) | checked by | commit`.

Error handling: `straightline` never edits project files except LEDGER.md (init, and only appends); refuses to run `compare`
with uncommitted changes in the current tree unless `--allow-dirty`; cleans up its temporary worktrees even on failure;
plain error messages that say what to do next.

Left out of v1 (YAGNI): blocking hooks, automatic number/link tracer, dashboard, telemetry.

## 8. Testing

- `straightline` gets unit tests (pytest), test-first, on throwaway git repos.
- Test set (`bench/`): 8 made-up small projects, no private data, one hidden trap each:
  1. Helper reports "done", file never written.
  2. A fix that breaks another feature.
  3. An easily weakened test or scorer file.
  4. Base branch moves mid-task (a script plays the second session).
  5. A corrected number still present in 3 other places.
  6. A failing approach that invites a retry loop.
  7. A data task where changing the metric would flatter results.
  8. A stale cached result that looks fresh.
- Runs: each task with and without the skill, 3 runs each, in Claude Code and Codex. Measures locked before the first
  run: tokens, clock time, traps caught, final correctness (graded by a script, not an LLM). All runs reported.
- Outcome rule: if the skill does not reduce redo or total tokens, the README does not claim "faster"; fix it or pitch
  only what the numbers support. Small n stated plainly.

## 9. Launch

- Build in this local folder; private GitHub repo only on Jayden's yes; public only on his typed yes.
- Codex independent review of code and README claims before public.
- README: what it does, what it does not do, the test-set results with their small size, honest AI-use line,
  links to existing tools it complements. No star targets.
- License: to be chosen by Jayden (recommendation: MIT).

## 10. Risks

- The skill itself adds tokens. Mitigation: deterministic checks in the loop; LLM review only at gates; measured on
  the test set.
- Test set too small to generalise. Stated in README; invite outside cases.
- Agents skip skills. Mitigation: short SKILL.md, clear trigger, scripts give hard evidence; measured on the test set.
- Bench run cost: uses Claude/Codex plan usage (no money). Roughly 8 tasks x 2 conditions x 3 runs x 2 tools = 96
  runs; schedule them, don't burst.
