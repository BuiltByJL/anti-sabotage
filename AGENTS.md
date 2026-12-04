# anti-sabotage

Goal: a correct result by the shortest path. Never claim intent.
`check` = `python3 .anti-sabotage/scripts/anti_sabotage.py` (copied there at install). Exit 2 never passes.
`check run` and `check git` work in any folder with no setup.

**At session start, read only the saved rules:** `check rules`, or `.anti-sabotage/rules.md` and the tail of
`.anti-sabotage/requests.md`, not the whole log. Nothing is captured automatically here (only in
Claude Code with the plugin): for each new rule, `check rules add "<their exact words>"`.

1. **Keep the standing rules.** Re-read them before anything that cannot be undone (push, merge, delete, publish); breaking one needs the user's yes.
2. **Run the tests before saying done.** Then say what you did not check. Zero tests also exit 0: use `check run -- <test command>`.
3. **Stop when answered.** Once the brief's question is answered and checked, stop and report. More work needs a reason: "my answer would change if X".

Always: before any push or merge, fetch; if the base moved, integrate and re-test first.

Small jobs run no setup. **Setup:** only when the user asks, or before a merge, push, submit or publish on long
work: `check init` (`.anti-sabotage/references/on-demand.md`); skip it if `.anti-sabotage/state.json` already
exists.
