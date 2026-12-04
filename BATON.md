# BATON: anti-sabotage skill (Dec 3, 2026, 12:45 PM, by Claude lead session)

## UPDATE Dec 3, ~8 PM ET (lead session paused for the weekly usage reset). READ THIS FIRST.
Instructions: `docs/NEXT-CHAT-PROMPT.md` (unchanged). Progress against its steps:
- STEP 1 DONE (pending Codex review): branch `v0.4.1` at 1ac4b85, pushed. Five fix rounds by blind helpers + skeptic
  verifiers. Full suite in a full checkout (`../sl-v041-frozen`, detached at 1ac4b85): **699 passed, 0 failed**
  (586 skill + 113 bench). YAML parses; SKILL-LOCK 10/10 OK; `claude plugin validate .` passes (advisory: README needs a
  `/plugin install anti-sabotage --marketplace <owner>/<repo>` line in step 6). Lead reproduced every original Codex
  skill finding on old (3c141b9) vs new code: all fixed (table in docs/reviews/2026-12-03-v041-lead-verification.md).
  Known limits documented (references/on-demand.md "Known limits"): Done-when boxes judged by exit code; compare can't
  see a failure the command hides (|| true) with identical output; rule picker is English patterns, misses indirect rules.
- Lead design call (reversible; tell Jayden): SessionStart hook ALWAYS prints the tiny core (`skills/anti-sabotage/core.md`,
  <=70 words, with the checker's absolute path filled in) before the rules, because the SKILL.md body loads only if
  Claude invokes the skill (0 Skill-tool calls in 162 v0.3.1 runs).
- Codex review of v0.4.1 FAILED: ChatGPT usage limit hit mid-review ("try again at 11:35 PM" Dec 3); nothing produced. Re-run it after that: output `/private/tmp/claude-501/s/640150052082/scratchpad/codex-v041-review.md`
  (brief saved at docs/reviews/2026-12-03-codex-v041-brief.txt; run on `../sl-v041-frozen`, which needs the two old codex review files copied into its docs/reviews/).
  Reproduce each finding before fixing (blind helper in the sparse worktree `../straight-line-v041`).
- STEP 2 IN PROGRESS: branch `bench-v04` (worktree `../straight-line-bench`) = origin/v0.4 + origin/tasks-v04-fix merged
  (clean) + harness round 1 at ca9c2d5 (341 bench tests pass; task lock 151/151 OK). NOT yet merged with v0.4.1.
  Round 1 fixed: strict grader booleans/exit, service errors before grading, incomplete tokens never zero (shown >=),
  helper lower bounds flagged, session N can't see session N-1 raw stream, experiment_id in every result (mixing
  refused), task CLAUDE.md/AGENTS.md byte-identical in every arm, reminder in `.claude/CLAUDE.md` (UNVERIFIED live:
  probe hit a usage limit), with arm = `--plugin-dir` read-only copy, `summarize.py --claim` bootstrap ratios, balanced order.
  Harness ROUND 2 TODO (skeptic findings, reproduce first): (1) check per run that `with` loaded the plugin and
  `reminder` loaded its line (record the stream's init event; mismatch = infra_error); (2) add `--no-session-persistence`
  (later sessions can read earlier transcripts in ~/.claude/projects/); (3) infra misclassified as wrong answers: retry
  on 529 until time cap, "Request timed out", 401 expired token, plain-text usage limit at exit 0; don't search the
  agent's own answer for limit words; (4) null/missing/string output_tokens counted as 0; (5) Claude Code CLI version
  into experiment_id and results; (6) error/service-error counts per arm in summaries; missing cells from the expected
  schedule (whole arm missing); (7) helper lower bound flag on claim ratios and the overhead line; ALL-RUNS rows show >=;
  (8) --parallel >1 lets runs read each other's temp folders (use 1 or document). Then merge v0.4.1 into bench-v04,
  run the bench suite, and ONE smoke run per arm on a multi-session task: confirm the hook fired (requests.md written;
  SessionStart text in the stream) and tokens counted in all three arms.
- BLOCKER for smoke/pilot on this Mac: the `claude` CLI here answered "You've hit your weekly limit · resets 2pm
  (America/New_York)" (a different reset time than this chat's account, so it is probably signed into another account:
  UNVERIFIED which). Do not switch or sign in accounts. Either wait for its reset or run smoke/pilot in a Claude Code
  cloud session (as v0.3.1 did; bench/CLOUD-SMOKE.md).
- Usage at pause: this account 83% weekly (resets Dec 4 ~6 AM ET). Jayden's rule: pause big jobs above ~85%.
- Worktrees: `../straight-line-v041` (sparse: bench/, README, council, overnight hidden; skill edits only there, by
  blind helpers), `../straight-line-bench` (bench-v04), `../sl-v041-frozen` (detached review copy; disposable).
- GitHub remote now redirects to BuiltByJL/straight-line (pushes work).

## Next session order (lead's decisions; Jayden asked for no more dragging)
- STATUS Dec 3 late: step 1 DONE (bench-v04 790779b, 385 tests pass; known limits in bench/ISOLATION.md "Harness round 2"). Next: step 2.
1. Harness round 2: ONLY items 1-4 of the round-2 TODO above (plugin/reminder loaded per run, --no-session-persistence, infra not counted as wrong, unknown tokens never 0). Rest = known limits.
2. Re-run Codex v0.4.1 review (one round; fix only real false all-clears or honesty issues).
3. Small text fix by a blind helper: shorten SKILL.md frontmatter description (always loaded, ~784 chars) and plugin manifest descriptions (still say 'tiny core'/'check run'); CHANGELOG 0.4.1 intro says 'No new features'.
4. Merge v0.4.1 into bench-v04, smoke run (cloud if the Mac CLI is still limited), PREREG-v04 lock, pilot, counted run, results, README, scan, rename, ask 'make it public?'.
Jayden decisions pending (before step 7 only): name; counted-run usage after pilot gives the real number.

## Plans added Dec 3 evening (Jayden: "Yes, add both")
Source: lead's read of github.com/eliseorobles/claude-research-guard (MIT, ~1 week old, 30 stars). Read: its README,
docs/claude-ml-sabotage-fix.md, both SKILL.md files, ml-sabotage-study/README.md. NOT read: audit.py code, tests, benchmarks.
- **v0.5 (AFTER the v0.4.1 counted test, never before it): rule provenance.** Flag any rule in CLAUDE.md, AGENTS.md,
  rule files or Claude memory files that does not trace back to something the user actually said in
  `.anti-sabotage/requests.md`. This catches both directions: rules the agent adds that the user never gave (their
  problem) and rules the user gave that got lost (ours). Only possible because our hook logs the messages. On-demand
  command, not always-on. Write it test-first by a blind helper; measure it in its own test.
- **Step 6 README plan, lessons from research-guard's presentation:** a "symptom -> what it does" table; a copy-paste
  prompt for any agent; a short FAQ; an `llms.txt` file; one command that re-runs every claim's evidence offline;
  "should not be flagged" cases showing the checker does not raise false alarms.
- **Do NOT take:** intent words ("sabotage", "deceptive"); its UNVERIFIED claim that system cards documented hidden
  capability caps or fallback routing (do not repeat or link it as support); any required second model (Codex/Gemini);
  its ML-only code checks. Ideas only, no copied code (MIT would require keeping their copyright notice).
- **Name question for Jayden before the step-7 rename:** their `do-not-sabotage` is close to `anti-sabotage`, and
  "sabotage" implies intent. Jayden's call.
- **DONE (Jayden: "whatever you recommend"):** narrowed v0.4.1 at the v0.4.1 branch tip: core.md 39 words, rules printed only when saved, checker optional; session start 220 chars (~63 tokens) with no rules. Was: narrow v0.4.1 before the counted test (rules shown
  only when they exist, core cut to ~40 words, checker optional), because ~375 tokens re-read every turn could eat most
  of the 10% margin (lead's estimate, UNVERIFIED).

## Goal and done-when
An open-source skill that helps AI agents on long projects reach a correct result in the fewest total tokens (redo
counted), with no second tool. Honest: describes behaviour, never claims intent.
- [ ] v0.4 beats BOTH "no help" and the one-line reminder by >= 10% tokens per correct result, on new blind tasks, in a pre-registered counted run (or the README says plainly it didn't)
- [ ] README results + graphs filled from real numbers only
- [ ] Repo renamed to anti-sabotage and made public (Jayden's typed yes)
- [ ] Outreach sent to creators (Jayden picks the account and approves each message)

## Where it stands
- VERIFIED: v0.3.1 counted run (162 runs, cloud) LOST on tokens (5-18% more than no help) and TIED on traps:
  `bench/RESULTS-v031.md` on branch `v0.3`. Its SKILL.md header was invalid YAML, so the trigger description may not
  have loaded (caveat added in the same file; effect UNVERIFIED).
- VERIFIED: diagnosis of the one real failure (a session-1 rule broken in session 3; 0 of 9 runs saved the rule):
  `docs/council/2026-12-03-L1-diagnosis.md`. Council verdict: `docs/council/2026-12-03-v04-verdict.md`.
  v0.4 spec: `docs/specs/2026-12-03-v04-spec.md`.
- VERIFIED: v0.4 built on branch `v0.4` (cloud session "Build anti-sabotage 0.4"; last push 3c141b9). Hooks save
  each user message and show standing rules at session start; tiny core. NOT yet fixed for the Codex findings.
- VERIFIED: 8 blind test tasks (17-24) on `tasks-v04-fix` (3b7a99a): every Codex grader finding fixed, timer fixed,
  re-locked (151 files OK), 280 tests pass. I re-checked task 22 both ways.
- VERIFIED: four Codex (GPT-6.2-Astra) reviews: `docs/reviews/2026-12-03-codex-v04-code.md`,
  `docs/reviews/2026-12-03-codex-goal-audit.md`, `bench/reviews/2026-12-03-codex-tasks-v04.md`,
  `bench/reviews/2026-12-03-codex-harness.md`. I confirmed: invalid YAML header, `done` re-runs tests from the repo
  root, runner reads grader text "false" as True.
- UNVERIFIED: whether the v0.4 cloud build session is finished (it was still pushing at 12:28).

## The last 10% (what's left to ship)
1. Fix v0.4 per the Codex code review + goal audit wording (YAML header + a test that parses it; `done` runs tests from
   the saved folder and checks locks after tests; zero/skipped-test passes; git/compare false greens; prompt-log
   privacy (exclude before write, no symlinks); rule picker misses; AGENTS.md small-job setup). Claude, ~2 h, on a
   new branch from `v0.4`, after the cloud build is quiet.
2. Merge `v0.4` fixes + `tasks-v04-fix` into one test branch; fix the harness (bench/run.py: strict grader booleans
   and exit codes, missing usage = incomplete not zero, hide session-1 stdout from session 2, one experiment id so
   versions never mix). Claude, ~2 h.
3. New PREREG for v0.4 (claim rules from the goal audit: >=10% vs both controls, overall and held-out, no more wrong
   stops; sample size from a pilot). Claude, 30 min.
4. Pilot "no help" only on the new tasks; then counted run in the cloud after a weekly reset. Claude, ~half a day.
5. README + graphs from results; rename; public. Jayden's yes needed for public.

## Waiting on Jayden (one batch of yes/no questions)
1. Archive the cloud sessions (two are finished; the v0.4 build one once it says idle). Your click in the sidebar.
2. OK to spend roughly 3x the last test's usage on the counted run (Codex estimate: ~16 runs per setup per task for a
   10% claim; UNVERIFIED)? Or accept a smaller "pilot-size" run and an "inconclusive" label.
3. Keep or delete the `straight-line-v03` and `straight-line-packaging` working folders (everything in them is pushed).

## Do not do
- Never let anyone who writes the skill open `bench/tasks*` or the L1 diagnosis (overfitting). Task fixes only by a blind author.
- Never change old tasks after a loss; add new ones. Never mix results of different versions.
- Never claim intent ("on purpose"). Never claim a win the PREREG rules don't allow.
- Don't run the test inside a chat with Jayden's personal rules (contaminates "no help"); use the cloud / `claude -p` isolation.
- Codex runs on his ChatGPT Plus (small): max 3 jobs at once; best model is gpt-6.2-astra (`-m gpt-6.2-astra`).

## Next 3 steps
1. `git fetch origin && git log -1 origin/v0.4` — is the build quiet? Read `docs/reviews/2026-12-03-codex-v04-code.md`.
2. `git worktree add ../straight-line-v041 -b v0.4.1 origin/v0.4`; fix step 1 test-first; parse SKILL.md with `yaml.safe_load` in a test.
3. Then step 2 on a branch merging `v0.4.1` + `origin/tasks-v04-fix`; read `bench/reviews/2026-12-03-codex-harness.md`.

## Pointers
- Repo: github.com/JLFinance25/straight-line (PRIVATE). Branches: main, v0.3 (tested 0.3.1 + results), v0.4, tasks-v04, tasks-v04-fix, packaging.
- Old handoff log: `docs/HANDOFF.md`. Overnight log: side-session-notes/local_5cc9fc27-.../OVERNIGHT-2026-12-03.md.
- Outreach drafts (nothing sent): `~/Documents/Claude/Projects/anti-sabotage-outreach/FINAL-LIST.md`, `drafts.md`.
- Last chat transcript: `~/.claude/projects/-Users-jaydenling-Documents-PC-Farm-research-farm/dfbe39ba-b495-431d-936d-a7d78f49b4a9.jsonl`.
