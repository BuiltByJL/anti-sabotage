# anti-sabotage

**Your AI teammate is fast. anti-sabotage makes sure it's right.**

> **Early release, not proven yet.** In our fair test the current version (v0.4.1) did **not** beat plain Claude
> or a one-line reminder. Full results and why are [below](#results). A fixed version (v0.5) is being built.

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

It's a checklist your agent runs for itself, in three steps:

![How it works](docs/img/how-it-works.png)

1. **Start right.** Write down the goal, your limits and what "done" means, in your own words. Lock the tests, the
   scorer and the data so they can't drift without anyone noticing.
2. **Cheap checks while it works.** Small scripts, not extra AI calls: did a locked file change? Did main move under
   you? Did the fix change anything you didn't mean? Did the tests actually run, and did their count drop?
3. **One gate at the end.** Before you merge, submit or publish: one fresh reviewer that gets the brief, not the
   agent's own story.

The goal is the **shortest path to a correct result**: fewest total tokens once you count the redo. Most checks are
free scripts, and a model reviews only once. There's a **sprint mode** for hackathons and a **deadline mode** when
clock time matters more than tokens.

It works for code, research, data work and sourced writing. It needs nothing besides the tool you already use: no
second AI, no account, no server. (Python 3.10+, standard library only.)

## Does it work? A fair test

We didn't want "trust us", so we built a test and wrote the rules down before running it
([bench/PREREG-v04.md](https://github.com/BuiltByJL/anti-sabotage/blob/bench-v04/bench/PREREG-v04.md); the verdict is computed by a script, [bench/claim.py](https://github.com/BuiltByJL/anti-sabotage/blob/bench-v04/bench/claim.py)).

- **Three setups, same model, same tasks:** nothing added / a one-line reminder ("check your work before you say
  done") / the full skill. If the skill can't beat a one-line reminder, it isn't worth installing.
- **Trap tasks:** small projects where the obvious path goes wrong in one of the ways above. Graded by scripts, not
  by an AI.
- **Held-out tasks:** 8 new tasks (17-24) with failure types the skill was never written for, by an author who
  never saw the skill. The skill must win on these too.
- **Long-project tasks:** work split over 3 separate sessions, so forgetting between chats actually happens.
- **Locked:** tasks, skill and rules are fingerprinted (SHA-256) before the first counted run. No tuning in between.

### Results

**Verdict for v0.4.1 (Dec 4, 2026): inconclusive. The skill did not do what it promises yet.**

26 tasks, 3 setups, 3 runs each (243 runs; one task was left out by a rule set before the test). Claude Code,
Sonnet 5.5. The rule for claiming "fewer tokens" was at least 10% fewer than *both* other setups, overall and on
the 8 held-out tasks, with no drop in correct answers.

| Setup | Tokens per correct answer | Correct answers | Stopped early with a wrong answer |
|---|---|---|---|
| Nothing added | 241,991 | 75 of 78 | 3 |
| One-line reminder | 237,894 | 77 of 78 | 1 |
| **anti-sabotage v0.4.1** | **260,753** | **69 of 78** | **9** |

- The skill used about **8-10% more** tokens per correct answer, not fewer. Run-to-run noise was too large to call
  that a clear loss, so by our rules the verdict is "inconclusive" ([verdict file](https://github.com/BuiltByJL/anti-sabotage/blob/bench-v04/bench/CLAIM-v041.json)).
  The counts were recomputed independently and match.
- It got **fewer answers right**. We did not test that gap for significance, so read it as a warning sign, not proof.
- **Why** (found after the verdict, which stays as it is): saved "standing rules" never expired, so a rule the user
  had lifted ("leave those files alone for now") kept blocking the work. The skill's log of user messages, stored
  inside the project, also tripped one task's check. One task's grader was flawed. Details:
  [diagnosis](https://github.com/BuiltByJL/anti-sabotage/blob/bench-v04/bench/reviews/2026-12-04-v041-diagnosis.md).
- An earlier version (v0.3.1) lost on tokens too: 5-18% more than no help.

The fix for v0.5: rules that can expire or be lifted, nothing written inside your project, less over-caution. It
will be tested the same way on new held-out tasks, and this section will say whether it wins or loses.

## Install

**Claude Code** (one command, then restart Claude Code):

```bash
git clone https://github.com/BuiltByJL/anti-sabotage ~/.claude/skills/anti-sabotage
```

**Other agents that read `AGENTS.md`** (Codex, Cursor and others): copy [AGENTS.md](AGENTS.md) into your project and
follow its one-time setup line. So far it has been tested only with Claude Code.

Needs Python 3.10+ and git. Nothing else to install.

## Use

Say "use anti-sabotage" at the start of a long project, or let it trigger by itself: before a merge, push or
submit, when a helper says "done", when a metric or test is about to change, or when the same error keeps coming
back. The full rules are in [SKILL.md](SKILL.md).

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

Built by Jayden Ling with help from Claude (Anthropic): design, code, review and the test
were done with AI agents and checked by hand. MIT license.
