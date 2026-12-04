# anti-sabotage

Never claim intent.
`check` = `python3 .anti-sabotage/scripts/anti_sabotage.py` (copied there at install). Exit 2 never passes.
The checker is optional: only when the user asks, or before a merge, push, submit or publish on long work.
`check run` and `check git` work in any folder with no setup.

**At session start, read only the saved rules:** `check rules`, or `.anti-sabotage/rules.md` and the tail of
`.anti-sabotage/requests.md`, not the whole log. Nothing is captured automatically here (only in
Claude Code with the plugin): for each new rule, `check rules add "<their words>"`.

1. **Stop when answered.** Once the question asked is answered and checked, stop and report. More work needs a one-line reason: "my answer would change if X".
2. **Test before done.** Run the tests before saying done, then say what you did not check.
3. **Keep the standing rules.** Re-read them before anything that cannot be undone; breaking one needs the user's yes.

Always: before any push or merge, fetch; if the base moved, integrate and re-test first.

Small jobs run no setup. **Setup:** only when the user asks, or before a merge, push, submit or publish on long
work: `check init` (`.anti-sabotage/references/on-demand.md`); skip it if `.anti-sabotage/state.json` already
exists.
