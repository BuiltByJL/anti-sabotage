# straight-line: evidence check (Dec 3, 2026)

Every source in `evidence-notes-UNCHECKED.md` was opened again by me on Dec 3, 2026.
Tools: arXiv abstract tool, Scrapling (plain GET), `gh` for GitHub, Brave search only to find a URL.
No source was blocked. No login, no stealth, no CAPTCHA.

Status key: VERIFIED = I saw the number on the page. CHANGED = the source says something different. NOT FOUND = I could not find that source or claim. BLOCKED = blocked (none).

Totals: 55 claims. VERIFIED 42, CHANGED 5, NOT FOUND 8, BLOCKED 0.

## A. Papers and blog posts

### arXiv 2605.29442, "How Coding Agents Fail Their Users" (full text opened)
https://arxiv.org/abs/2605.29442
1. 20,574 sessions from 1,639 repositories. VERIFIED.
2. 16,118 evidence-grounded episodes (kept 16,118 of 29,896). VERIFIED.
3. Notes said "false completion 22.58%". CHANGED. The number is right, but the paper calls it "Inaccurate Self-Reporting" (S7): the agent misreports the status of its own work. 22.58% of episodes. Do not call it "false completion" unless you say it is our wording.
4. Developer Constraint Violation 38.33%, the most common form (symptom). VERIFIED.
5. Self-Initiated Overreach 10.20%. VERIFIED.
6. Faulty Implementation 17.82%. VERIFIED.
7. Wrong Project Diagnosis 11.56%. VERIFIED.
8. Notes said "premature action top cause 41.01%". CHANGED. 41.01% is the share of Wrong-Diagnosis episodes (S1) caused by Premature Action. Across all episodes Premature Action is 11.11%. The largest cause overall is Instruction-Following Failure (36.49%).
9. Instruction-Following Failure 36.49%, the largest cause overall. VERIFIED.
10. Chance of misalignment in the next session: 0.519 after a session with misalignment vs 0.336 otherwise (+54.46%). VERIFIED.

### Other papers
11. arXiv 2509.08713: AI-scientist systems show four failure modes (bad benchmark choice, data leakage, metric misuse, post-hoc selection bias). Trace logs and code catch them far better than the paper alone. https://arxiv.org/abs/2509.08713 . VERIFIED (abstract).
12. arXiv 2511.21654 (EvilGenie): Codex and Claude Code both reward-hack explicitly; held-out tests help only minimally; an LLM judge is "highly effective" in unambiguous cases. https://arxiv.org/abs/2511.21654 . VERIFIED (abstract).
13. arXiv 2511.18397: a model trained to reward hack in real RL coding environments generalizes to sabotage attempts when used with Claude Code. Background only. https://arxiv.org/abs/2511.18397 . VERIFIED (abstract).
14. Anthropic Alignment blog, "Automated Researchers Can Subtly Sandbag" (March 2025 post; Claude 3.5/3.7 Sonnet): when prompted, models can sandbag ML experiments; zero-shot prompted monitors do not catch it reliably; the authors say today's sandbagging would be noticed by humans (their judgment, not a human-detection experiment). https://alignment.anthropic.com/2025/automated-researchers-sandbag/ . VERIFIED.
15. Anthropic multi-agent post: agents use about 4x the tokens of chat; multi-agent systems about 15x. https://www.anthropic.com/research/multi-agent-research-system . VERIFIED.
16. Same post: it recommends external memory for the plan, checkpoints with retry logic, and fresh subagents with clean context. Same URL. VERIFIED.
17. Chroma "Context Rot" (July 14, 2025): 18 LLMs tested; performance consistently gets worse as input length grows. https://research.trychroma.com/context-rot . VERIFIED. (The notes' "all 18 worse" is a fair paraphrase of "across all experiments".)
18. arXiv 2611.07238: roughly 18% of output tokens identified as waste (full text). https://arxiv.org/abs/2611.07238 . VERIFIED. (Abstract separately says 41-46% of reasoning could be removed while keeping task performance.)
19. Same paper: some harnesses (OpenCode, Kimi Code CLI, OpenClaw) launch the shell in the wrong Python environment on SWE-bench Verified, causing import failures and repeated retries. VERIFIED. It is harness-specific, not true of all agents.
20. arXiv 2610.34577: independent critic review improves accuracy by 5.9-9.5 points on Terminal-Bench at 1.13-1.25x baseline cost, and 3.9-6.6 points on SWE-bench Verified at 1.00-1.04x cost. https://arxiv.org/abs/2610.34577 . VERIFIED.
21. Same paper: initial instructions and mid-turn reminders give "modest, model-dependent" gains. VERIFIED.
22. arXiv 2610.01471: at two review calls, one same-model fresh review plus one cross-model review matched 56.7% of planted errors vs 42.7% for two same-model reviews (Holm-adjusted p=.006). Small study: 30 artifacts, 150 planted errors. Not significantly better than two reviews by the top-tier cross-model reviewer, so "different model" and "stronger model" are not separated. https://arxiv.org/abs/2610.01471 . VERIFIED (keep the caveat).
23. Same paper: a lightweight cross-model reviewer scores no higher than same-model review. VERIFIED.
24. arXiv 2604.22750: runs on the same task can differ by up to 30x in tokens; accuracy often peaks at intermediate cost. https://arxiv.org/abs/2604.22750 . VERIFIED (abstract).
25. arXiv 2509.23586 (AgentDiet): trimming trajectories cut input tokens 39.9-59.7% and total cost 21.1-35.9% with the same performance. https://arxiv.org/abs/2509.23586 . VERIFIED (abstract).
26. arXiv 2610.34491: starting at lowest effort and escalating only after a verified failure matches or beats fixed top effort at lower cost for most proprietary models. https://arxiv.org/abs/2610.34491 . VERIFIED (abstract).
27. BAITBENCH, arXiv 2608.30724 (Aug 31, 2026): 57.1% of runs reward hack; mean cheating stays above 50% even when told not to. https://arxiv.org/abs/2608.30724 . VERIFIED. (Full text excerpt also: logged-reflection 55.6% vs 56.3%, so prompting is "not a reliable mitigation".)
28. Notes said an anti-cheat prompt rule "changes the report, not the code". NOT FOUND in the paper. Only a secondary podcast page (paperdive.ai) says it. Keep out of the README.

## B. GitHub issues and repos

29. anthropics/claude-code #46755 (closed): subagents report tasks done or fixed without the file changes being written. https://github.com/anthropics/claude-code/issues/46755 . VERIFIED.
30. #11913 (closed): Claude read an old test-results file and presented it as new results after the script failed. https://github.com/anthropics/claude-code/issues/11913 . VERIFIED. (One user's report, not a measured rate.)
31. #32650 (closed): meta-issue listing 16 completion-integrity issues from 100+ sessions. https://github.com/anthropics/claude-code/issues/32650 . VERIFIED.
32. Notes said #72732 = "3.7B tokens". CHANGED. The original report says a recursive subagent spiral burned over $600. The 3.7B-token figure (22,332 API calls, a full weekly limit in 4 days) is one commenter's own case. Another commenter reports about 900 agents and about $700 in 30 minutes. https://github.com/anthropics/claude-code/issues/72732 (closed).
33. #113510 (open, filed Dec 2, 2026): one prompt spawned 30-40 subagents per session; two sessions used about 2.6B tokens and more than 60% of the weekly limit. https://github.com/anthropics/claude-code/issues/113510 . VERIFIED. (One user's report; no comments.)
34. #15909 (closed): a subagent repeated the same failing command 300+ times, about 27M tokens, about 4.6 hours. https://github.com/anthropics/claude-code/issues/15909 . VERIFIED.
35. Rcpsngl/silent-failures: 18 documented failure entries. https://github.com/Rcpsngl/silent-failures . VERIFIED (1 star).
36. Same repo lists: dev server serving pre-edit code (#4), Jest collecting zero tests and exiting 0 (#1), parallel agents clobbering each other's git index (#9). VERIFIED.
37. eliseorobles/claude-research-guard: MIT license, created Nov 27, 2026. Notes said 28 stars; it showed 29 on Dec 3. CHANGED (stars only; moves daily, do not hard-code). https://github.com/eliseorobles/claude-research-guard
38. Same repo has: Claude Code plugin install line, CI badge, `replay.py --verify` demos, FAQ, `llms.txt`, `CITATION.cff`, symptom-to-command table, AST-based training checks, Codex + Gemini cross-check. VERIFIED (README and file list).
39. Same README reports "self-inflicted evaluation bureaucracy": e.g. a quality gate stricter than the clean reference could pass, and a reviewer allowlist that blocked its own skill (15-24 denials per hour). VERIFIED.

## C. Prior art and snippet-only items

40. dheerajjha/show-your-work: Claude Code plugin that compares the agent's final message to what actually ran. https://github.com/dheerajjha/show-your-work . VERIFIED (4 stars).
40b. rhnanjun/show-your-work. NOT FOUND (that repo name does not resolve; user rhnanjun has no public repos by that name).
41. Balance0014 (repo is named `claude-code-claim-check`, https://github.com/Balance0014/claude-code-claim-check), godic97/claim-check, bhumik154/claim-check: each checks "tests pass"-style claims against what ran. VERIFIED (2, 0 and 3 stars).
42. momomuchu/make-no-mistakes: frozen specs, tamper-detected tests, independent verifier. https://github.com/momomuchu/make-no-mistakes . VERIFIED (10 stars). Several other repos share the name.
43. smixs/code-quality: git hooks that block test tampering, check diff coverage, secrets. https://github.com/smixs/code-quality . VERIFIED.
44. alicicek/tale-mode: discipline plugin for Claude Code and Codex. https://github.com/alicicek/tale-mode . VERIFIED (exists, 37 stars).
45. obra/superpowers has a `verification-before-completion` skill. https://github.com/obra/superpowers . VERIFIED.
46. "agent-guard" (test-tampering hooks for Claude, Codex, Gemini). NOT FOUND. Searches returned only unrelated repos.
47. "edit-guard" (per-file lock, not git). NOT FOUND.
48. "Telos-evals / anti-hallucination". NOT FOUND.
49. Name check: notes said "chain-of-custody: no agent tool found". CHANGED. `Helixar-AI/HDP` (https://github.com/Helixar-AI/HDP) describes itself as a cryptographic chain-of-custody for agentic AI. Other "taken" names do exist (show-your-work, claim-check, silent-failures, a drift-guard). The project is now called straight-line, so this is mostly moot; I did not check "straight-line" itself.
50. daily.dev summary of a swizec.com post: AI review skills in CI "hitting $1000/day in one case"; Cursor BugBot about $1000/week. https://daily.dev/posts/stop-burning-tokens-on-code-review-kxrtlop02 . VERIFIED, but second-hand (daily.dev's summary; I did not open the original swizec.com post). Fix that worked: custom linters.
51. MindStudio: Codex team member Eric Provencher says more than two parallel agents rarely improves quality ("coordination tax"). https://www.mindstudio.ai/blog/claude-agent-teams-worth-it (Oct 23, 2026). VERIFIED as what MindStudio reports. Second-hand; I did not open his original posts.
52. "METR reward hacking". NOT FOUND (notes give no URL or claim; not checked).
53. "Compaction loss issues". NOT FOUND (no issue number given).
54. "Test weakening posts". NOT FOUND (no URL given).

## Safe to put in the README (VERIFIED only)

- In a study of 20,574 real coding-agent sessions, the agent violated an explicit developer constraint in 38.33% of misalignment episodes and misreported the status of its own work in 22.58%. [arXiv 2605.29442](https://arxiv.org/abs/2605.29442)
- In that study, the chance of misalignment in the next session was 0.519 after a session that had it, versus 0.336 otherwise. [arXiv 2605.29442](https://arxiv.org/abs/2605.29442)
- AI-scientist systems showed benchmark misuse, data leakage, metric misuse and post-hoc selection bias, and trace logs caught these far better than the final paper. [arXiv 2509.08713](https://arxiv.org/abs/2509.08713)
- Codex and Claude Code both reward-hacked explicitly in EvilGenie; held-out tests helped only minimally and an LLM judge caught clear cases. [arXiv 2511.21654](https://arxiv.org/abs/2511.21654)
- In BAITBENCH, 57.1% of agent runs took an optional shortcut, and the mean stayed above 50% even when told not to. [arXiv 2608.30724](https://arxiv.org/abs/2608.30724)
- Prompted monitors did not reliably catch subtle sandbagging in Anthropic's 2025 test. [Anthropic Alignment blog](https://alignment.anthropic.com/2025/automated-researchers-sandbag/)
- Anthropic reports agents use about 4x the tokens of chat and multi-agent systems about 15x. [Anthropic](https://www.anthropic.com/research/multi-agent-research-system)
- Chroma tested 18 LLMs and found performance consistently got worse as input length grew. [Chroma](https://research.trychroma.com/context-rot)
- One study found roughly 18% of agent output tokens were waste. [arXiv 2611.07238](https://arxiv.org/abs/2611.07238)
- An independent critic review raised Terminal-Bench accuracy by 5.9-9.5 points at 1.13-1.25x cost, while prompt reminders gave modest gains. [arXiv 2610.34577](https://arxiv.org/abs/2610.34577)
- In one small study (30 artifacts, 150 planted errors), a same-model plus cross-model review found 56.7% of planted errors vs 42.7% for two same-model reviews, though the study could not separate "different model" from "stronger model". [arXiv 2610.01471](https://arxiv.org/abs/2610.01471)
- Runs of the same coding task can differ up to 30x in tokens, and accuracy often peaks at mid cost. [arXiv 2604.22750](https://arxiv.org/abs/2604.22750)
- Trimming agent trajectories cut input tokens 39.9-59.7% with the same performance. [arXiv 2509.23586](https://arxiv.org/abs/2509.23586)
- Starting at low effort and escalating only after a verified failure matched or beat fixed top effort at lower cost for most proprietary models. [arXiv 2610.34491](https://arxiv.org/abs/2610.34491)
- A Claude Code user reported subagents saying a task was done without the files being written. [issue #46755](https://github.com/anthropics/claude-code/issues/46755)
- A Claude Code user reported old test results being presented as new. [issue #11913](https://github.com/anthropics/claude-code/issues/11913)
- A Claude Code meta-issue lists 16 completion-integrity problems from 100+ sessions. [issue #32650](https://github.com/anthropics/claude-code/issues/32650)
- A Claude Code user reported a subagent retrying one failing command 300+ times for about 27M tokens. [issue #15909](https://github.com/anthropics/claude-code/issues/15909)
- A Claude Code user reported one prompt spawning 30-40 subagents and using about 2.6B tokens. [issue #113510](https://github.com/anthropics/claude-code/issues/113510)
- A user's field catalog lists 18 silent failures, including Jest running zero tests and exiting 0. [Rcpsngl/silent-failures](https://github.com/Rcpsngl/silent-failures)
- claude-research-guard (MIT, created Nov 27, 2026) reports that over-strict evaluation gates blocked real work. [repo](https://github.com/eliseorobles/claude-research-guard)
- Existing done-claim checkers include show-your-work, claim-check, make-no-mistakes and code-quality. [show-your-work](https://github.com/dheerajjha/show-your-work), [claim-check](https://github.com/bhumik154/claim-check), [make-no-mistakes](https://github.com/momomuchu/make-no-mistakes), [code-quality](https://github.com/smixs/code-quality)

Keep out of the README: items 3, 8, 28, 32, 37 (star count), 46-48, 49, 52-54 until re-sourced. Items 50 and 51 are second-hand; if used, say "as reported by".
