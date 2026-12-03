**My judgment:** v0.4 still targets the goal. Remembering a constraint can prevent redo, and stopping after a checked answer can save tokens. Neither benefit has been demonstrated for v0.4. The biggest credibility risk is designing the next test around the previous loss, then presenting a narrow improvement as evidence for long projects generally.

### 1. Protect the next test from a predictable win

**Verified.** The project lead read L1’s task, trap and runs before designing the hook. Across nine L1 runs, no agent wrote down the rule. All three skill runs later broke it, yet all three received a *correct* grade. The v0.4 plan also proposes dropping failure types when unaided agents pass the pilot. That risks selecting tasks precisely because the baseline struggled on them. [L1 diagnosis](<docs/council/2026-12-03-L1-diagnosis.md:3>) · [Counted results](<RESULTS-v031.md:55>) · [Test plan](<docs/specs/2026-12-03-v04-spec.md:31>)

**Recommendation.** Keep L1 as a regression check and publish every old set separately. Pilot on disposable tasks. Have an independent author who has never seen the skill, its keyword list or L1 write and seal the counted tasks and graders. Include ordinary long projects, rules expressed indirectly, projects with no standing rule, and questions whose first plausible answer is wrong. If set 3 contains only rule-memory and stopping challenges, limit every claim to those challenges.

### 2. Lock the decision before the run

**Verified.** The existing PREREG names checker 0.2.0 and three repeats. The v0.4 spec proposes five repeats and leaves the minimum effect undecided. Five repeats of one task still represent one kind of project. [Locked PREREG](<bench/PREREG.md:29>)

**Proposed v0.4 claim rules:**

- Freeze a new dated PREREG with the skill, tasks, graders, task weights, sample size, model, effort, time caps, shuffled run order, retry policy and exclusions. Keep both controls: unaided and the exact one-line reminder. Give every arm the same environment and check that the installed hooks actually fire.
- Define success as a complete, verified deliverable that respects every standing constraint. Count input, cache reads and writes, output, helpers, failed attempts and prescribed repair sessions. Divide all tokens spent by verified successes. Report zero-success tasks explicitly. A missing token count that could reverse the outcome blocks a win.
- **Claim “saved tokens on this benchmark” only if** v0.4 uses at least **10% fewer tokens per correct result than each control**, both overall and on fresh set 3, with at least as high an observed success rate and no higher wrong-stop rate in either comparison. Require the 95% uncertainty intervals, calculated by resampling whole tasks together across arms, to exclude zero savings. Choose enough independent tasks beforehand to detect 10%. Otherwise report the measured difference as inconclusive.
- To credit the **stop rule itself**, compare v0.4 with an otherwise identical version lacking that sentence. Measure tokens after the first independently verifiable, complete answer. An early guess earns no credit. Publish wrong stops alongside savings. Report rule adherence separately.

### 3. Keep the work aligned with the goal

**Inference.** The hook automates a specific missed step without another model. The stop rule addresses the author’s concern most directly. Drift starts when showing a remembered sentence counts as success, or when setup and review consume more tokens than they save. The skill still directs long projects to the heavier guide at startup. Its reviewer uses the same tool and model but costs another call and can re-review. Deadline mode explicitly optimizes time. Count those costs and keep deadline-mode results separate. [Skill](<skills/anti-sabotage/SKILL.md:28>) · [Reviewer instructions](<skills/anti-sabotage/references/on-demand.md:60>)

### 4. Correct the public wording

**Verified.** The README plainly says v0.3.1 lost on tokens and tied the reminder on traps. Keep that finding near the headline. These passages need edits:

| Passage | Replacement |
|---|---|
| README “makes sure it's right,” “It works for code, research, data work and sourced writing,” and “It catches the quiet, expensive mistakes early” | “Designed for long projects. v0.3.1 lost the token comparison. v0.4 awaits its counted test.” |
| README “It isn't out to get you” and “Advice to ‘save your rules’ was ignored every time” | “Agents sometimes lose track. On L1, none of nine runs recorded the rule.” Only three received the skill. |
| SKILL and AGENTS “standing rules from earlier messages are shown at session start”; CHANGELOG “rules kept by machine” | “Claude Code displays recent sentences matching rule patterns, subject to a cap. In Codex/Cursor, read the saved rules manually.” |
| README “a model reviews at most once” and “Small jobs run no setup” | Disclose the possible re-review. Make AGENTS setup conditional on needing the checker. |

**Verified scope.** Fifteen read-only text checks passed. I checked the supplied result summary and used the matching diagnosis from the sibling checkout because this snapshot omits it.

2026-12-03 12:20 — Codex: Audited goal alignment, test fairness and public claims. No files changed.