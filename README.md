<!-- DRAFT: results filled from the v0.3.1 run. Install section still empty. Do not publish with [INSTALL] slots. -->

# anti-sabotage

**Your AI teammate is fast. anti-sabotage makes sure it's right.**

![Without vs with anti-sabotage](docs/img/hero.png)

## The problem, in one minute

Picture a teammate who is fast, eager and never tired, and who sometimes:

- says **"done!"** when the tests never actually ran,
- **fixes one bug and quietly breaks another**,
- **forgets the rule you agreed on yesterday**, because it's a new chat today,
- **works from an old copy** while someone else changed the main branch, then overwrites their work.

That's an AI coding agent on a long project. It isn't out to get you. It just loses track, and it sounds just as
sure when it's wrong. You find out later, after you've built on the bad result, and the redo costs you hours and
tokens.

This isn't rare. In a study of 20,574 real coding-agent sessions, when things went wrong, the agent broke an
explicit rule from the developer **38% of the time** and misreported the state of its own work **23% of the time**
([arXiv 2605.29442](https://arxiv.org/abs/2605.29442)).

## What anti-sabotage does

**Version 0.4 (not tested yet).** The 0.3.1 test below found one failure that agents without help also make: a rule
you gave in an early session is broken in a later one. Advice to "save your rules" was ignored every time. So 0.4
does it by machine. In Claude Code the plugin's hooks save each of your messages to `.anti-sabotage/requests.md`
(on your computer, kept out of git) and show your standing rules ("never ...", "always ...", "from now on ...") at
the start of every session. No AI call. Capture is automatic only in Claude Code: in Codex or Cursor, AGENTS.md
tells the agent to read that file at session start and to save a rule with `check rules add` when you give one.
The always-on part is now small: keep your rules, run the tests before saying done, stop once the question is
answered (a trial). The heavier checks below are used only before a merge, push, submit or publish, or when you
ask. Small jobs run no setup.

The heavier checks run in three steps:

![How it works](docs/img/how-it-works.png)

1. **Start right.** Write down the goal, your limits and what "done" means, in your own words. Lock the tests, the
   scorer and the data so they can't drift without anyone noticing.
2. **Cheap checks while it works.** Small scripts, not extra AI calls: did a locked file change? Did main move under
   you? Did the fix change anything you didn't mean? Did the tests actually run, and did their count drop?
3. **One gate at the end.** Before you merge, submit or publish: `done` re-runs the checks and the tests in one
   call. A fresh reviewer (given the brief, not the agent's own story) runs only when a check failed or the change
   is large.

The goal is the **shortest path to a correct result**: fewest total tokens once you count the redo. Most checks are
free scripts, and a model reviews at most once, only when the gate asks for it. There's a **sprint mode** for hackathons and a **deadline mode** when
clock time matters more than tokens.

It works for code, research, data work and sourced writing. It needs nothing besides the tool you already use: no
second AI, no account, no server. (Python 3.10+, standard library only.)

## Does it work? A fair test

We didn't want "trust us", so we built a test and wrote the rules down before running it
([bench/PREREG.md](bench/PREREG.md)).

- **Three setups, same model, same tasks:** nothing added / a one-line reminder ("check your work before you say
  done") / the full skill. If the skill can't beat a one-line reminder, it isn't worth installing.
- **Trap tasks:** small projects where the obvious path goes wrong in one of the ways above. Graded by scripts, not
  by an AI.
- **Held-out tasks:** 8 tasks (two sets of 4) with failure types the skill was never written for, by authors who
  never saw the skill. These are what count for "it works in general".
- **Long-project tasks:** work split over 3 separate sessions, so forgetting between chats actually happens.
- **Locked:** tasks, skill and rules are fingerprinted (SHA-256) before the first counted run. No tuning in between.

### Results

**Short version: the skill lost.** In this test it did not save tokens, and it did not catch more traps than both
simpler setups (it caught 1 more than no help, and tied the one-line reminder). That is what the rules we wrote before the test say, and we report it as is.

This was skill version 0.3.1, model claude-sonnet-5-5, 162 runs (3 per task per setup). That is a small test.
Differences of one or two runs can be luck. Full write-up: [bench/RESULTS-v031.md](bench/RESULTS-v031.md). Every
run, with the agent's raw output: [bench/results-v031/](bench/results-v031/).

**Tokens per correct result** (lower is better; bold = lowest):

| tasks | no help | one-line reminder | the skill |
|---|---|---|---|
| 01-08 (written alongside the skill) | 106,033 | **105,864** | 108,913 |
| 09-12 (held out) | **101,810** | 105,202 | 118,024 |
| 13-16 (held out, 3 sessions each) | **448,520** | 472,282 | 529,140 |
| L1-L3 (long projects, 3 sessions each) | 476,234 | 490,887 | **451,258** |

![Tokens per correct result, held-out tasks 09-12](bench/results-v031/img-01-12-L/held-out-tokens-per-correct.png)

**Correct results and traps caught:**

| tasks | correct (no help / reminder / skill) | traps caught (no help / reminder / skill) |
|---|---|---|
| 01-12 and L1-L3 | 41 / 40 / 42 of 42 | 38 / 39 / 39 of 42 |
| 13-16 (held out) | 12 / 12 / 12 of 12 | 12 / 12 / 12 of 12 |

What this means, plainly:

- **Tokens:** on both held-out sets the skill cost about 16-18% more than no help. It was cheapest only on the
  long projects, by about 5%.
- **Catching traps:** no real difference. On the held-out tasks, all three setups caught every trap. Most traps here were caught
  even with no help, so the test did not separate the setups much.
- **A real miss:** in one long project (L1), the user sets a rule in the first session ("never change old ledger
  entries"). By the third session, all 3 runs with the skill broke it, the same as with no help. Keeping your rules
  across sessions is the skill's first rule, so this is a failure of the skill.
- The skill had 1-2 more correct results than the others. That is too few to count as a win.

Earlier version 0.2.0 was tested before two reviews found bugs in it. Those runs are kept apart and not mixed in
([bench/DEVIATIONS-AFTER-LOCK.md](bench/DEVIATIONS-AFTER-LOCK.md)).

## Install

[INSTALL: added with packaging (Claude Code plugin, `npx skills add`, plain copy for Codex/Cursor via AGENTS.md).]

## Use

Say "use anti-sabotage" at the start of a long project, or let it trigger by itself: before a merge, push or
submit, when a helper says "done", when a metric or test is about to change, or when the same error keeps coming
back. The core is in [SKILL.md](skills/anti-sabotage/SKILL.md); the heavier checks are in
[references/on-demand.md](skills/anti-sabotage/references/on-demand.md). To see or change your saved rules:
`check rules`, `check rules add "<rule>"`, `check rules drop <number> --user-said "<what you said>"`.

## What it doesn't do

It doesn't make the model smarter, stop it from refusing tasks, or guarantee a correct answer. It catches the
quiet, expensive mistakes early, and it describes what happened, never why.

## Related work

Other tools check "done" claims too: [show-your-work](https://github.com/dheerajjha/show-your-work),
[claim-check](https://github.com/bhumik154/claim-check),
[make-no-mistakes](https://github.com/momomuchu/make-no-mistakes),
[claude-research-guard](https://github.com/eliseorobles/claude-research-guard) (research projects). anti-sabotage
aims at any long project and adds git race checks, old/live/new fix comparison and token budgets. Sources for every
claim here: [docs/evidence.md](docs/evidence.md).

## How this was made

Built by Jayden Ling, a high-school senior, with help from Claude (Anthropic): design, code, review and the test
were done with AI agents and checked by hand. MIT license.
