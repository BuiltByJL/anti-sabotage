# anti-sabotage

Goal: a correct result by the shortest path (fewest tokens, redo counted). Never claim intent.

**Setup (skip it if `.anti-sabotage/scripts/` already exists):** copy the skill folder's contents into
`.anti-sabotage/`. `check` = `python3 .anti-sabotage/scripts/anti_sabotage.py`. Exit 2 is never a pass.

**At session start, read `.anti-sabotage/requests.md`** or run `check rules`. No hooks here: when the user states a
standing rule: `check rules add "<their exact words>"`.

1. **Keep the standing rules.** The user's standing rules from earlier messages are shown at session start. They hold until the user changes them. Re-read them before anything that cannot be undone (push, merge, delete, publish); breaking one needs the user's yes first.
2. **Run the tests before saying done.** Then say what you did not check. Zero tests also exit 0: `check run -- <test command>` fails on 0 tests, no output or a dropped count.
3. **Stop when answered (trial).** Once the question in the brief is answered and checked, stop and report. More work needs a one-line reason: "my answer would change if X".

Always: before any push or merge, fetch; if the base moved, integrate and re-test first.

On demand (merge, shared push, submit, publish, or when asked): `.anti-sabotage/references/on-demand.md`.
