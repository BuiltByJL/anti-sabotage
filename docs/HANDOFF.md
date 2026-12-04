# Handoff: anti-sabotage skill (Dec 3, 2026)

Read this first in a fresh chat. Folder: ~/Documents/Claude/Projects/straight-line (rename to anti-sabotage pending).
Repo: JLFinance25/straight-line, PRIVATE (public needs Jayden's typed yes). Rules: Jayden's global CLAUDE.md
(outside PC-Farm: max 3 agents at once, check weekly usage first, stop big jobs above ~85%).

## Goal (Jayden)
A general skill (any long project, not just research) that gets to a correct result by the shortest path: fewest
tokens with redo counted, plus a deadline mode. Used by Jayden and, he hopes, by thousands. Reviewed line by line
("every line deliberate"; "is it the best it can be"), then a controlled test that proves it works, with NO
overfitting or cheating. Keep improving and testing new ideas (extra arms) when time allows.
Name: anti-sabotage (Jayden's choice after seeing the clashes; the text must never claim intent).

## Where it stands
- Done: design (docs/specs), plan (docs/plans, incl. the review-team addendum), research (docs/research),
  evidence notes (docs/evidence-notes-UNCHECKED.md; sources not yet opened by Claude).
- Done: 8 trap tasks (author never saw skill text; but the skill writer read the trap TYPES in spec §8, so they are "built-alongside", not blind), locked (bench/TASKS-LOCK.sha256, commit a8f8048). Hand-checked 05 and 08 graders.
- Done: checker scripts/anti_sabotage.py (init, lock, drift, git, compare, sweep) + runner bench/run.py
  (arms: without / reminder / with; installs hidden from git). 50 tests pass. Commit 52b75a0.
- Done: skill text v0.1 (SKILL.md, AGENTS.md, templates/, references/, evals/triggers.json), written by an agent
  that never saw bench/tasks.
- Running at handoff time: 3 reviewers -> docs/reviews/2026-12-03-{line-by-line,bug-hunt,best-it-can-be}.md.
- bench/PREREG.md is a DRAFT (3 arms, 12 tasks, 108 Claude runs). Not locked yet.
- Isolation: Claude works (bench/ISOLATION.md). Codex isolation needs a fresh CODEX_HOME that Jayden signs into
  himself; Codex was also at its usage limit on Dec 3. Codex arm and Codex reviews are on hold.

## Next steps, in order
1. Read the 3 reviews. Verify each finding yourself (re-run the repro). Fix test-first. Re-review the fix round.
2. Folder + repo rename to anti-sabotage (gh repo rename; mv folder; update docs paths).
3. Lock the skill (SKILL-LOCK.sha256). From here, no skill edits without a new version + full re-run.
4. Held-out tasks 09-12 (the REAL overfitting test): failure types NOT in spec §8; a fresh author that never saw the skill, the spec or tasks 01-08 (Codex if usage is back;
   otherwise a fresh Fable agent, labelled "same model family"). Lock them.
5. Lock PREREG. Pilot: tasks 01 and 04, 3 arms, 1 run each (not counted). Check isolation, tokens, graders.
6. Full run, paced (<= 3 parallel; check usage between batches). bench/summarize.py (test-first).
7. Open every cited source -> docs/evidence.md. README from the results (honest; small sample; AI-use line).
8. Ask Jayden ONE question: make it public?

## Watch-outs
- Never open bench/tasks/ in any agent that writes or reviews the skill text (overfitting).
- A reviewer's report is not proof: re-run each finding.
- Task 04's second session fires at 15 s.

## Update (Dec 3, later)
- Reviews done and committed (docs/reviews/). Confirmed myself: `git` gave "No race found" when the remote was
  unreachable (false all-clear).
- Fix round running in 3 parallel agents (separate files): checker (scripts/, tests/: fixes + new commands
  run / done / accept-base), runner (bench/run.py + schedule.py + summarize.py), skill text (SKILL.md, AGENTS.md,
  templates/, references/, evals/: Constraints section, sprint mode, slim AGENTS.md, new commands).
- After it: verify the diffs myself, run all tests, then a fresh RE-REVIEW of the fix round, then packaging
  (.claude-plugin, .codex-plugin), rename, lock, held-out tasks, pilot, full run.
- PREREG corrected: 01-08 are "built-alongside"; held-out 09-12 (new failure types) carry any generality claim.
- Jayden (Dec 3): skip Codex for now, and the skill must never require Codex or any second tool or model. The gate
  reviewer is a fresh helper agent in the user's own tool; a different model is a bonus. AGENTS.md is only for
  people who use Codex or Cursor. Codex arm and Codex reviews are dropped from this round (PREREG deviation).
- Dec 3: infra pilot OK (task 01 without: correct, 16 s, 4 turns, no personal leak). Jayden: "keep going, set up the
  long-project test too, get this done faster": 4 agents at once (his explicit go-wide). Running: fix-round re-review,
  held-out 09-12 author (Fable), multi-session runner, long tasks L1-L3 author (Fable). Then: apply re-review fixes,
  package + rename, lock skill + PREREG, pilot 3 arms, full run (01-12 + L1-L3), graphs, README.
- 2026-12-03 — Claude: overnight Dec 3: v0.3 reviewed twice and fixed to 0.3.1 on branch v0.3 (a66f53a, 324 tests pass); counted test still blocked on bench login. Morning report: docs/MORNING-2026-12-03.md.
- 2026-12-03 — Claude: v0.3 @ 8dd4dcb (main merged in) pushed; cloud session requested to run the 0.3.1 counted test (results -> bench/results-v031/, status -> bench/CLOUD-RUN-STATUS.md on branch v0.3).
- 2026-12-03 — Claude: v0.3.1 counted run done (lost on tokens, tied on traps; bench/RESULTS-v031.md on v0.3). Council + L1 diagnosis -> v0.4 spec (docs/specs/2026-12-03-v04-spec.md). Cloud sessions requested: build-v04 (branch v0.4) and blind tasks-v04 (branch tasks-v04). Next: pilot unaided failure rate on set 3, PREREG v0.4, counted run after weekly reset (Dec 4 6 AM).
- 2026-12-03 — Claude: 4 Codex (GPT-6.2-Astra) reviews saved (docs/reviews/, bench/reviews/). Verified: SKILL.md YAML invalid (also in tested 0.3.1; caveat added to RESULTS-v031), done re-runs tests from root, task-22 grader false pass + false fail, runner bool("false")=True. Next: fix-tasks cloud session (blind), skill fixes after build-v04 goes quiet, then harness fixes + PREREG v0.4 on merged branch.
- 2026-12-03 — Claude: Baton written (BATON.md); last 10% = v0.4 Codex fixes, harness fixes, PREREG v0.4, pilot + counted run, README/public. Side sessions archived; temp Codex worktrees removed.
- 2026-12-03 — Claude: step 1 (v0.4.1) fixes done by blind helpers on branch v0.4.1 (379de4f, WIP, 378 pass / 1 README-only fail); verifiers stopped when Jayden closed the Mac. Resume notes at top of BATON.md.
- 2026-12-03 — Claude: step 1 v0.4.1 done (1ac4b85; 699 tests pass in full checkout; every Codex finding fixed and reproduced by lead); step 2 harness round 1 on bench-v04 (ca9c2d5). Paused for usage reset; resume notes at top of BATON.md.
- 2026-12-03 20:05 — Codex (via Claude): v0.4.1 review started on sl-v041-frozen, stopped by ChatGPT usage limit before any output; re-run after 11:35 PM.
- 2026-12-03 — Claude: added v0.5 rule-provenance plan and step-6 README lessons (from claude-research-guard) to BATON.md, per Jayden.
- 2026-12-03 — Claude: narrowed v0.4.1 (39-word core, rules only when saved, checker optional); next-session order written in BATON.md.
- 2026-12-03 late — Claude: harness round 2 on bench-v04 (790779b, pushed): items 1-4 of the next-session order + CLI version. Per-run arm check from the init event (mismatch = infra_error), --no-session-persistence, infra never counted wrong, unknown tokens never numbers. 385 bench tests pass (44 new, all seen failing first). Other round-2 findings listed as known limits in bench/ISOLATION.md. No real agents run.
- 2026-12-04 — Claude (cloud): merged v0.4.1 (7d2399e) into bench-v04 (fa89edf; 974 tests pass as non-root, 1 fails as root: plugin copy writable). Smoke on task 14, NOT counted (bench/results-smoke-v041/, SMOKE-v041.md at c7853fd): all 3 arms correct + trap caught, tokens complete, arm checks ok, no infra errors; with-arm SessionStart text in stream and reaches the model. PROBLEM: in the cloud container no CLAUDE.md/AGENTS.md reaches the model, so the reminder arm acted like 'without'. Counted run waits for a decision.
- 2026-12-04 00:06 — Codex (via Claude): v0.4.1 skill review (7d2399e) and harness review (bench-v04 dfdbe32) started read-only; both stopped by the ChatGPT usage limit before any output (resets 4:37 AM). Rerun scheduled 4:41 AM in this session; briefs in the session scratchpad.

- 2026-12-04 — Claude: removed "high-school senior" wording from main and all branches except bench-v04 (cloud smoke session was pushing to it). Run the same fix on bench-v04 (README.md line ~140, docs/council/2026-12-03-v04-council.md line 8) once that session is done. Old history still contains it.
- 2026-12-04 04:43 — Codex (via Claude): rerun of both reviews stopped. 04:41 attempt was cut off when the launching command ended (Claude's setup error; reading files, no output); 04:43 relaunch hit the ChatGPT limit (resets 9:41 AM). No findings yet. Briefs in this session's scratchpad; frozen copies sl-v041-frozen (7d2399e) and sl-bench-frozen (dfdbe32) kept.
- 2026-12-04 10:24 — Codex (via Claude): rerun of both reviews (skill 7d2399e, harness 18f951b) hit the ChatGPT limit within ~2 min, no findings (resets 2:59 PM). Each try burns the Plus window while Codex is still reading files: the two high-effort full-scope reviews are too big for Plus. Not rescheduled.
- 2026-12-04 10:55 — Codex (via Claude): harness review done (bench/reviews/2026-12-04-codex-harness-round2.md on bench-v04): verdict 'not ready for a pilot'; Claude reproduced 8 of 10 findings on current code, 1 partly (outside kill graded wrong), 1 already fixed by round 4. Nothing fixed yet. Skill v0.4.1 review hit the ChatGPT limit again (resets 3:34 PM).
