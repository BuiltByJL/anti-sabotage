# Isolation method (Task 0 findings, Dec 3, 2026)

## Claude Code: works without an API key or a new sign-in
Command: `claude -p "<prompt>" --setting-sources project --strict-mcp-config --model <model> --output-format stream-json --verbose`
Probe (in a fresh folder holding a CLAUDE.md and one project skill), asked what instruction files and skills it had:
- Loaded: the project's own CLAUDE.md; the project skill; Claude Code's built-in skills only.
- NOT loaded: the user's ~/.claude/CLAUDE.md, ~/.claude/skills, plugins (superpowers etc.), MCP servers.
- Present but empty: an auto-memory folder keyed by the working path. Each bench run uses a new temp path, so it
  starts empty and cannot carry over between runs.
- Auto-memory off (Dec 3 probe): `--settings '{"autoMemoryEnabled": false}'` is accepted (exit 0, no error).
  Setting name found in the Claude Code 2.1.332 binary (`disabled_by_setting: autoMemoryEnabled === false`).
  Asked in /tmp/sl-probe with claude-haiku-5-5 whether its prompt had an auto-memory section, it answered
  "MEMORY: NO". This is the model's own report, not a file check; no same-day control run without the flag.
  Added to bench/agents.json for both arms.
- Leak found: the global git user name. The runner sets a local git user ("bench") in every work copy.
- `--bare` ruled out: it requires an API key (money).
Token fields in the JSON: usage.input_tokens, usage.cache_creation_input_tokens, usage.cache_read_input_tokens,
usage.output_tokens (output_tokens_details.thinking_tokens). total_cost_usd is an estimate, not a charge, on a plan.
Both arms see the same built-in skills, which is what a normal user has.

Runner command (bench/agents.json "claude"): `claude -p "{prompt}" --setting-sources project --strict-mcp-config
--settings '{"autoMemoryEnabled": false}' --model claude-sonnet-5-5 --output-format stream-json --verbose
--dangerously-skip-permissions`, no CLAUDE_CONFIG_DIR. The runner also records `num_turns` and `duration_ms` from
the same JSON. `--dangerously-skip-permissions` (and Codex's bypass flag below) is acceptable only because every
run happens in a throwaway temp folder whose only git remote is a local bare repo; both arms get it.

## Codex (Dec 3, codex-cli 0.171.0-alpha.13.2): NOT isolated yet
Options read from `codex exec --help`:
- `--ignore-user-config`: "Do not load `$CODEX_HOME/config.toml`; auth still uses `CODEX_HOME`". Skips personal
  config (model, plugins, trusted projects, notify hook) without a new sign-in.
- `--ignore-rules`: skips execpolicy `.rules` files. `--ephemeral`: no session files written.
- `-p/--profile` only layers `$CODEX_HOME/<name>.config.toml` on top of the user config: no help.
- No flag or `-c` key was found that stops Codex reading `$CODEX_HOME/AGENTS.md` (the personal rules) or the
  skills in `$CODEX_HOME/skills`. (Searched `--help` and the binary's strings: `project_doc_max_bytes` and
  `project_doc_fallback_filenames` exist but are about project docs. UNVERIFIED whether they touch the global file.)
- `--full-auto` (used in the plan's draft agents.json) does not exist in this version. Replaced with
  `--dangerously-bypass-approvals-and-sandbox`, matching Claude's skip-permissions, because task 04 pushes to a
  bare origin outside the work folder, which `-s workspace-write` would block.
Probe 1 (/tmp/sl-probe-codex, `--json --ignore-user-config --ephemeral --skip-git-repo-check -s read-only`): no
answer. The turn failed with "You've hit your usage limit ... try again at 2:19 AM" (ChatGPT plan limit). Probe 2
was not run (it would fail the same way). So it is still unproven whether `--ignore-user-config` keeps out
~/.codex/AGENTS.md.
Conclusion: the only method known to isolate personal rules is a fresh `CODEX_HOME` (bench/agents.json sets
`CODEX_HOME=/tmp/sl-codex-home`), which needs a new ChatGPT sign-in that Jayden does himself:
`CODEX_HOME=/tmp/sl-codex-home <codex> login`. Before counted runs, re-probe once (after the limit resets) and
ask the fresh home "list every instruction file you received".
Token fields: from `--json` (JSONL events), the `turn.completed` event carries `usage` with `input_tokens`,
`cached_input_tokens`, `cache_write_input_tokens`, `output_tokens`, `reasoning_output_tokens`. These names come
from the binary's strings next to `turn.completed`, NOT from a live run: UNVERIFIED until the re-probe. The runner
takes `usage` from the last JSON line that has one (usage_path ["usage"]).
