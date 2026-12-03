You are the lead for my open-source Claude Code skill "anti-sabotage". Goal of this chat: take it from where it stands to a fully revised, honestly tested, publish-ready repo. Work until every "Done when" box below is checked with proof, then stop and ask me the publish question. I'm Jayden, a high-school senior, not a tech person: talk plainly, answer first, explain any technical word in the same sentence.

## Read first (in this order, before doing anything)
1. `BATON.md` (one-page state of the project; it is the source of truth)
2. `docs/specs/2026-12-03-v04-spec.md` (what v0.4 must be)
3. `docs/council/2026-12-03-v04-verdict.md` (why v0.4 looks like this)
4. `docs/reviews/2026-12-03-codex-v04-code.md` and `docs/reviews/2026-12-03-codex-goal-audit.md` (skill fixes + honesty fixes)
5. `bench/reviews/2026-12-03-codex-harness.md` (test-runner fixes)
6. `bench/PREREG.md`, `bench/DEVIATIONS-AFTER-LOCK.md`, and `bench/RESULTS-v031.md` on branch `v0.3` (how the last test was run and lost)
7. `docs/HANDOFF.md` (dated log; add a dated `— Claude:` line at the end when you finish each step)
Do NOT read `docs/council/2026-12-03-L1-diagnosis.md` or anything under `bench/tasks*` yourself if you will write skill text; see "Anti-overfitting".

## What the skill is for (never drift from this)
On long AI-agent projects (code, research, data work, sourced writing), the agent reaches a CORRECT result by the SHORTEST path: fewest total tokens, counting any redo. It must need no second tool, model or account. My worry: agents take long routes and keep researching after they already have the answer. Honesty rule: describe behaviour (losing track, not stopping, forgetting a rule, misreporting what it did), never claim the agent does it on purpose. The README may only claim what the pre-registered test supports; if it loses, it says so near the top.

## Where it stands (Dec 3, 2026)
- Repo: github.com/JLFinance25/straight-line, PRIVATE. Local folder: `~/Documents/Claude/Projects/straight-line` (main). Branches: `main`, `v0.3` (tested 0.3.1 + its results), `v0.4` (new build), `tasks-v04` and `tasks-v04-fix` (8 blind test tasks, fixed), `packaging` (plugin layout).
- v0.3.1 counted test (162 isolated runs, cloud): LOST on tokens (5-18% more than no help) and TIED on catching traps. The trap tasks hit a ceiling: plain Claude already avoids them. Its SKILL.md header was invalid YAML, so its trigger description may not have loaded (caveat in RESULTS-v031; effect unverified).
- The one real failure seen: a rule I gave in session 1 was broken in session 3; 0 of 9 runs wrote the rule down, even when told to. So v0.4 captures rules mechanically: Claude Code hooks save each user message to `.anti-sabotage/requests.md` and print standing rules at session start; the always-on text is tiny; heavy checks (locks, drift, git race, compare, `done` gate, reviewer) are on-demand only.
- v0.4 was built on branch `v0.4` by a cloud session (it may have kept pushing; check `git log origin/v0.4` and read every commit since 61b62aa).
- Four Codex (GPT-6.2-Astra) reviews found real problems. Confirmed by hand: invalid YAML header (also in 0.3.1); `done` re-runs tests from the repo root instead of the folder they were saved from; the runner turns a grader's text "false" into True; task 22's grader passed a wrong answer (now fixed on `tasks-v04-fix`, 280 tests pass, lock 151 files OK).

## Steps (in order; each one ends with tests passing and a commit)
1. Skill fixes on a new branch `v0.4.1` from `origin/v0.4` (git worktree `../straight-line-v041`), test-first (write the failing test, see it fail, fix, run the suite):
   - SKILL.md frontmatter parses as YAML (add a test that loads it with a real YAML parser; quote the description).
   - `done`: run tests from the folder saved at setup; check locked files AFTER tests and Done-when commands run.
   - No false all-clear: 0 tests run or all skipped = not a pass; Go `[no test files]` = not a pass; xpassed counts as run; failed `git status` is "could not check", not empty; `compare` where both sides fail the same way = "could not check"; `accept-base` must not hide an un-integrated upstream change.
   - Prompt-log privacy: set the git exclude BEFORE writing; refuse symlinks; never write outside the project; file mode 600; safe with two sessions at once.
   - Rule picker: fix every miss and false rule in the Codex review (e.g. "Use metric units throughout" missed; "The build always fails" wrongly kept; a rule split across lines). Keep the printed block small and bounded in tokens; read the log tail, not the whole file.
   - Text (goal audit wording table): remove claims the evidence doesn't support; say capture is automatic only in Claude Code; AGENTS.md must not push small jobs through setup. SKILL.md body <= 300 words, AGENTS.md <= 200.
   - Bump to 0.4.1, CHANGELOG, refresh SKILL-LOCK.sha256, `claude plugin validate .`.
2. Test-runner fixes on a branch `bench-v04` that merges `v0.4.1` + `origin/tasks-v04-fix` (resolve `bench/run.py` conflicts carefully; both branches changed it): strict grader output (exit 0, real booleans, else grade error); missing token usage = incomplete, never zero; flag helper lower bounds in summaries and charts; session 2 must not be able to read session 1's raw output; one experiment id (skill version + task lock + harness + model) stored in every result, and summaries refuse to mix ids; preserve any task-supplied CLAUDE.md/AGENTS.md equally in every arm; the `with` arm installs exactly what a real user gets. Verify a hook actually fires inside a real `claude -p` run (one smoke run).
3. New `bench/PREREG-v04.md`, written and locked BEFORE any counted run: arms (without / reminder / with), tasks (all old sets reported separately + held-out set 3, tasks 17-24), primary measure (total tokens incl. failures and helpers / correct results), claim rules from the goal audit (claim "fewer tokens" only if >= 10% fewer than EACH control, overall AND on set 3, with no lower correct rate and no more wrong early stops, and resampling intervals that exclude zero; otherwise "inconclusive"), and the number of runs per arm chosen from step 4's pilot variance. Lock its sha256.
4. Pilot (not counted, separate output folder): `without` only on tasks 17-24, 3 runs each, to see whether plain Claude actually fails them and how much tokens vary. Use that variance to pick the run count. If a failure type never fails unaided, say so in PREREG; do not swap tasks to make the skill look better.
5. Counted run in a Claude Code cloud session (the Mac may be off), isolated exactly as `bench/ISOLATION.md` and `bench/CLOUD-SMOKE.md` describe, output to a new `bench/results-v041/`. Commit + push after every batch. A usage limit stops the batch (exit 3); resume after the reset.
6. Results: `bench/RESULTS-v041.md`, summaries and charts from the real numbers only (state n, "small sample" where true, show losses). README: fill the results section, install section (plugin + plain copy for Codex/Cursor), plain-English "the problem in one minute" (teammate framing), what it does NOT do, related work, honest AI-use line ("Built by Jayden Ling with help from Claude..."). Every number links to its run files.
7. Publish-ready checks: secret scan of the full git history (e.g. `gitleaks` or a grep for keys/tokens; never write a found secret anywhere, just tell me the commit and path); no personal data (no college/application material, no emails other than a public contact I approve); LICENSE (MIT) present; all tests pass; plugin validates; README links work; rename the repo to `anti-sabotage` (`gh repo rename`) and update paths. Then STOP and ask me one question: make it public?

## Done when (each with proof shown in this chat)
- [ ] v0.4.1 on its branch: full test suite passes; YAML parses; every Codex code finding fixed or explained.
- [ ] Harness fixed; one real smoke run shows the hook fired and tokens counted in all three arms.
- [ ] PREREG-v04 locked before the counted run (sha256 committed earlier than the first result file).
- [ ] Counted run finished; RESULTS-v041.md says win / lose / inconclusive by the PREREG rules, nothing more.
- [ ] README complete and honest; secret scan clean; repo renamed; everything merged into main by you (private repo).
- [ ] You asked me the single "make it public?" question and did NOT flip it yourself.

## Anti-overfitting (this is what makes the test count)
- Anyone who writes or edits skill text (SKILL.md, AGENTS.md, references/, hooks, checker) must never open `bench/tasks*`, `bench/results*`, `bench/RESULTS*` or the L1 diagnosis. Give that work to a helper with that rule in its brief.
- Task or grader fixes only by a helper that never opens the skill files.
- Never change old tasks after seeing results; add new ones. Never mix results of different versions. Log every change after a lock in `bench/DEVIATIONS-AFTER-LOCK.md` with date, what and why.
- Graders are deterministic scripts. No AI grading.

## Isolation for test runs
Never run counted tests inside a chat that has my personal rules (it contaminates "no help"). Use the runner's `claude -p --setting-sources project --strict-mcp-config` with auto-memory off in fresh temp folders, in a cloud session, as v0.3.1 did.

## Helpers and reviews
- Use sub-agents for independent work (max 3 at once; this folder is outside PC-Farm). Use a cheaper model for mechanical work.
- After each of steps 1, 2 and 6, get one independent review. Codex is on my ChatGPT Plus (small usage): use the `ask-codex` skill with `-m gpt-6.2-astra -s read-only -c model_reasoning_effort="high"`, at most 3 Codex jobs at once, on a frozen detached worktree, and tell it which folders not to open. A reviewer's report is not proof: reproduce each finding before fixing it.
- Check weekly usage (`get_usage`) before big jobs; if all-models weekly is above ~85%, pause big runs and tell me.

## Hard lines (my rules)
- Ask me before: making anything public, spending money, sending any message or email, deleting or overwriting my files outside this repo's own working copies. Inside this repo: commit, branch, merge to main and push to the PRIVATE remote freely.
- Never write a real key, password or token into any file.
- Label anything you could not check UNVERIFIED. An invented number or link is the worst answer.
- No "on purpose" claims anywhere.
- If I say you got something wrong, add one line to `~/Documents/Claude/ASSOCIATE/CORRECTIONS.md`.
- Outreach drafts in `~/Documents/Claude/Projects/anti-sabotage-outreach/` stay unsent until I approve each message.

## How to report to me
Big job: show me the steps (now / next / can wait) first, then do a piece and show me. Status emojis (✅ done, ⏳ running, ❓ needs my yes, ⚠️ problem). If v0.4 loses again, tell me plainly, recommend what to do (publish the honest result + test harness, or one more version), and let me decide before rewriting the README's framing. When the chat gets long and quality slips, say so and update BATON.md for a fresh chat.

Start now: read the files above, restate the goal in one line with the "Done when" list, then begin step 1.
