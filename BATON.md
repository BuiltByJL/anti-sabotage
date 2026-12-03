# BATON: anti-sabotage skill (Dec 3, 2026, 12:45 PM, by Claude lead session)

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
