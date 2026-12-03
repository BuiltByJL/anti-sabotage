# anti-sabotage

Goal: a correct result by the shortest path. Never claim intent.
`check` = `python3 <skill folder>/scripts/anti_sabotage.py`. Exit 2 never passes.

**At session start, read only the saved rules:** `check rules`, or `.anti-sabotage/rules.md` and the tail of
`.anti-sabotage/requests.md`, not the whole log. Nothing is captured automatically here (only in
Claude Code): when the user states a rule, `check rules add "<their exact words>"`.

1. **Keep the standing rules.** They hold until the user changes them. Re-read them before anything that cannot be undone (push, merge, delete, publish); breaking one needs the user's yes.
2. **Run the tests before saying done.** Then say what you did not check. Zero tests also exit 0: use `check run -- <test command>`.
3. **Stop when answered.** Once the question in the brief is answered and checked, stop and report. More work needs a one-line reason: "my answer would change if X".

Always: before any push or merge, fetch; if the base moved, integrate and re-test first.

Small jobs run no setup. **Setup:** only when the user asks, or before a merge, push, submit or publish on long
work; skip it if `.anti-sabotage/scripts/` already exists. Copy the skill folder into `.anti-sabotage/`; follow
`.anti-sabotage/references/on-demand.md`.
