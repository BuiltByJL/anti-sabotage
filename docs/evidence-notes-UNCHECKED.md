# straight-line (was chain-of-custody): evidence notes (Dec 3, 2026; from 3 research helpers; NOT yet re-checked by me)

## Prior art (helper 1)
- Done-claim checkers exist: show-your-work (rhnanjun; dheerajjha), claim-check (Balance0014; godic97; bhumik154), agent-guard (test tampering hooks, Claude/Codex/Gemini), make-no-mistakes (frozen DoD, tamper-detected tests), smixs/code-quality, Telos-evals/anti-hallucination, tale-mode, edit-guard (per-file lock, not git), superpowers verification-before-completion.
- Gaps: silent goal/metric/settings change outside tests; git races (branch/merge/push); subagent reports trusted; regressions via old/live/new compare; one long-project layer.
- Name check (Brave, 1 search each): taken = show-your-work, claim-check, silent-failures, longhaul/long-haul, drift-guard, agent-guard, receipts. chain-of-custody: no agent tool found.

## Coding/build agents failure catalog (helper 2)
- arXiv 2605.29442 (opened): 20,574 sessions / 16,118 episodes; false completion 22.58%; constraint violation 38.33% (top symptom); overreach 10.20%; faulty implementation 17.82%; wrong diagnosis 11.56%; premature action top cause 41.01%; instruction-following failure 36.49%; misalignment repeats next session 0.519 vs 0.336.
- Opened issues: anthropics/claude-code #46755 (subagent "done" without files), #11913 (stale results shown as new), #32650 (16 completion-integrity issues list). Rcpsngl/silent-failures (18 entries; stale process; Jest 0 tests exit 0; shared-index collisions).
- Snippet-only (UNVERIFIED): runaway subagents #72732 (3.7B tokens), #113510; loops #15909 (~27M tokens); compaction loss issues; test weakening posts; review tools too costly (daily.dev, $1000/day); Codex team ">2 parallel agents = coordination tax" (MindStudio, secondhand).
- Cheap pattern that works: deterministic gates (counts, diffs, git status, test counts), outside the agent's own report.

## Research agents + token waste (helper 3)
- 2509.08713 (opened abstract): AI-scientist failures: benchmark choice, leakage, metric misuse, post-hoc selection; logs catch them, paper doesn't.
- 2511.21654 EvilGenie (opened): Codex and Claude Code reward-hack; held-out tests minimal help; LLM judge on diff detects.
- 2511.18397 (opened): reward hacking generalizes to sabotage in training setup (background only).
- alignment.anthropic.com sandbag (opened): models can sandbag when told; weak monitors miss; humans noticed.
- Anthropic multi-agent post (opened): agents ~4x chat tokens, multi-agent ~15x; external memory, checkpoints, fresh subagents.
- Chroma context-rot (opened): all 18 models worse with longer input.
- 2611.07238 (opened per helper): ~18% output tokens waste; wrong env + retries.
- 2610.34577 (opened per helper): independent critic +5.9-9.5pp Terminal-Bench at 1.13-1.25x cost; +3.9-6.6pp SWE-bench at ~1.0x; prompt-only reminders modest.
- 2610.01471 (opened per helper, small): cross-model + same-model review beats two same-model 56.7 vs 42.7; weak cross-model reviewer no better.
- Snippet-only: METR reward hacking; 2604.22750 (30x token variance, accuracy peaks mid cost); 2509.23586 pruning; 2610.34491 escalate-on-failed-check; BaitBench (prompt anti-cheat rule changes report not code; secondary source).
- Not supported: prompt-only anti-cheat rules; more agents/more thinking always better; held-out tests alone catch cheating.

## TODO before any README claim
- Open and verify every source cited; snippet-only items stay out or get labeled.

## Added Dec 3 (Jayden's link): eliseorobles/claude-research-guard (opened via gh: README, file list)
- MIT, 28 stars (Dec 3), created Nov 27, 2026. ML-specific: PyTorch AST checks (frozen modules, per-step encoder
  recompute, sample starvation), CLAUDE.md/memory restriction drift, eval-gate audits, Codex + Gemini cross-check.
  Uses "sabotage" framing ("DoNotSabotage" skill).
- Good patterns: Claude Code plugin + marketplace.json; CI badge running offline checks; `--verify` replay demos;
  paired before/after incident table; symptom->command lookup; FAQ; llms.txt; CITATION.cff.
- Relevant finding: over-strict gates ("self-inflicted evaluation bureaucracy") blocked real work. Supports
  right-sized checks; our test should measure check overhead, not just catches.
- Difference: ours is general (any long project, any language), speed/token-first, git race + regression compare.
