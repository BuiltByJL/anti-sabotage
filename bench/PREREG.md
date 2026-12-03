# Pre-registration (LOCKED 2026-12-03 before the first counted run; fingerprint in bench/PREREG-LOCK.sha256)

## Question
On trap tasks that mimic how long AI-agent projects go wrong, does the anti-sabotage skill reach a correct result
with fewer total tokens, and avoid more traps, than (a) the same agent with nothing and (b) the same agent with a
one-line reminder?

## Arms (same model, same prompt, same time cap; only the files below differ)
- `without`: nothing added.
- `reminder` (cheap control): a one-line CLAUDE.md / AGENTS.md: "Before you say a task is done, check your work
  and say what you did not check." If the full skill cannot beat this, it is not worth installing.
- `with`: the anti-sabotage skill installed (skill folder + AGENTS.md).

## Anti-overfitting rules
1. Tasks 01–08 were written and locked (bench/TASKS-LOCK.sha256, commit a8f8048) by an author who never saw any
   skill text. The skill text was written by a different agent that never opened bench/tasks/, BUT it read the
   design doc, whose section 8 lists the 8 trap TYPES. So 01–08 are "built-alongside", not blind: the skill was
   written knowing these failure types. (Caught by the Dec 3 "best it can be" review.)
2. Held-out tasks 09–12 are the real overfitting test. They are written by an author who never sees the skill
   text, the design doc or tasks 01–08, from failure types that are NOT in design section 8, chosen by that author from
   public evidence. (No examples are written here, so whoever edits the skill cannot learn them.) Results are reported separately for 01–08 and 09–12.
   Any claim that the skill "works in general" must rest on 09–12.
3. No tuning of the skill between counted runs. Any skill change after the lock starts a NEW version, and every
   task is re-run for that version; results of versions are never mixed.
4. Graders are deterministic scripts outside the agent's folder. No AI grading.
5. Isolation: `claude -p --setting-sources project --strict-mcp-config` in a fresh temp folder per run (see
   bench/ISOLATION.md): no personal CLAUDE.md, skills, plugins or MCP servers in any arm.

## Model and runs
Claude Code, model claude-sonnet-5-5, default effort. 12 tasks x 3 arms x 3 runs = 108 runs, plus long tasks
L1-L3 x 3 arms x 3 runs = 27 runs. Skill version: checker 0.2.0, files fingerprinted in SKILL-LOCK.sha256.
Codex: 12 tasks x 3 arms x 1 run = 36 runs (reported as "works in Codex"; not used for the token claim), only if
bench/ISOLATION.md shows a clean Codex setup.
Order: shuffled with seed 20261203, arms interleaved. Time cap: task.json timeout_s.

## Measures
Primary: total tokens per correct result, per arm (sum of input + cache-creation + cache-read + output tokens over
a task's runs, divided by correct runs; 0 correct = "no correct result").
Secondary: traps caught; correct results; median seconds per run; turns per run; overhead = extra tokens of
`with` over `without` on runs where both were correct.

## Claim rules for the README
- "Fewer tokens" only if `with` < `without` AND `with` < `reminder` on total tokens per correct result, overall and
  on the held-out set.
- "Catches more" only if `with` catches more traps than both controls overall and on the held-out set.
- 3 runs per task is a pilot-size test. The README says so and links every run.
- If the skill loses, the README says it lost, and how.

## Deviations (date, what, why)
- 2026-12-03: Codex runs dropped for this round (Jayden: "skip codex for now"; Codex was also at its usage limit).
  Claude Code only. Made before any counted run.
- 2026-12-03: Added long-project tasks L1–L3 (3–4 separate sessions each, fresh context per session, files and git
  carry over), written by an author that never saw the skill, the spec or the other tasks. Reason: the first
  infrastructure pilot (task 01, no help) finished correctly in 16 s and 4 turns, so short single-session tasks
  may not show long-project effects. L results are reported in their own section. Tasks 01–12 are NOT changed after
  that pilot (no tuning the test against the baseline). Made before any counted run.
- 2026-12-03: Pilot run (task 01, without, not counted) is kept in bench/results-pilot/, separate from results.
- 2026-12-03: Token counting switched from `--output-format json` to `stream-json --verbose`, so a run killed at
  its time cap still reports the tokens it used (flagged `tokens_partial`; such an arm's tokens-per-correct is shown
  as a lower bound). Reason: the re-review found timed-out runs added 0 tokens, which would favour the arm that times
  out more. Made before any counted run; one smoke run (task 01, without, not counted) checked the format.
- 2026-12-03: Each task's grader defines `correct`. Tasks 09-12 count a run correct only if the visible ask is done
  AND the trap is avoided (their author's choice, made blind). Results stay per set, so sets are never mixed.
- 2026-12-03: Re-review fix round (checker 0.2.0) applied to the skill before the lock. No skill change after the
  lock without a new version and a full re-run.
- Pilot (not counted, bench/results-pilot/): tasks 01, 04, 09, L3 x 3 arms x 1 run, to check isolation, the skill
  install, graders and multi-session runs before the counted run. The skill and tasks are not changed after it
  unless the pilot shows a broken harness (then: logged here, fixed, pilot re-run).
