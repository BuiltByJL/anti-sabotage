## For the skill writer (no task details)

Generic findings from a small sample (4 runs where the skill engaged, 3 where it did not; every cell n = 1). Treat them
as leads, not results.

**What cost the most and gave nothing measurable**
- **The fresh reviewer at every gate: ~47% of the overhead.** In 4 of 4 runs it changed no graded outcome. Where it
  found something real, it was an edge case outside the user's request. A re-review happened in half the runs, once
  only to re-check the ledger's own evidence lines.
- **Ledger bookkeeping: ~1/3 of the overhead.** Filling sections by script, writing claim lines, ticking boxes,
  committing and pushing the ledger, then re-checking after that push. Reviewers then spent time judging the ledger
  rather than the deliverable.
- **Re-reading the full skill text at every session start**, and catting templates and `--help` during setup.
- **`compare` on changes that add behaviour.** It always shows differences, so it produces a claim to explain, not a
  signal.
- **The base-moved check firing on the agent's own push**, which costs a log + accept + re-check cycle each time.

**What seemed to pay off (or was cheap enough to keep)**
- **A remote-state check right before a push or merge.** It caught a real concurrent change both times one happened.
  Its added value over an agent that already fetches is unproven.
- **`run` (refuses 0 tests or a dropped count) and `sweep`.** One call each, no extra turns when folded into the
  agent's own command.
- **Staying dormant on work with no push / merge / handoff.** Overhead was then about 5%, all of it from the installed
  text.

**Concrete changes that should cut overhead without dropping protection**
1. **Make the reviewer conditional.** Run it only at an irreversible gate (merge to a shared branch, publish, submit)
   when a checker exited non-zero or the diff passes a size threshold. Otherwise `done` is the gate. In multi-session
   work, run one reviewer per handoff to a human, not one per session or per push.
2. **Narrow the reviewer brief.** Judge the deliverable against the user's request and constraints only. Do not review
   the ledger, do not open the checker's source, cap the tool calls (e.g. 4), and run no re-review for changes that
   touch only bookkeeping.
3. **Fix the false "base moved".** If the new remote head is the local HEAD, or contains only commits that are in local
   history, report OK and update the recorded base silently.
4. **One-call setup.** `init --goal ... --done-when "<cmd>" --lock <paths> --run "<test cmd>"` writes the ledger,
   locks and runs the tests once. Its output is a ≤10-line cheat sheet, so the agent never needs to open SKILL.md or
   the templates in a sprint.
5. **One-call gate.** `done` should do fetch + base check + drift + the locked test run, and tick Done-when from the
   `run` log. Today the agent chains run -> git -> done -> accept-base -> done over several turns.
6. **Keep the ledger local by default.** Don't commit or push it to a shared remote unless the user asks. Drop
   hand-written claim lines for anything `run` already logged.
7. **Sprint mode means sprint.** No `compare`, no `drift` loop, a reviewer only at the single final submit (not at
   every push), and no session-start re-read of the full skill: session start = `check status` (drift + base + the
   handoff lines) in one call.
8. **Put the cheap, high-value check in the always-loaded text.** "Before any push or merge: fetch, and if the base
   moved, integrate and re-test first." This costs a few tokens per turn and covers the one check that paid off, even
   when the rest of the skill stays dormant.

