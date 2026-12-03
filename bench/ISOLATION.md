# Isolation method (Task 0 findings, Dec 3, 2026)

## Claude Code: works without an API key or a new sign-in
Command: `claude -p "<prompt>" --setting-sources project --strict-mcp-config --model <model> --output-format json`
Probe (in a fresh folder holding a CLAUDE.md and one project skill), asked what instruction files and skills it had:
- Loaded: the project's own CLAUDE.md; the project skill; Claude Code's built-in skills only.
- NOT loaded: the user's ~/.claude/CLAUDE.md, ~/.claude/skills, plugins (superpowers etc.), MCP servers.
- Present but empty: an auto-memory folder keyed by the working path. Each bench run uses a new temp path, so it
  starts empty and cannot carry over between runs. (Try disabling it with --settings; see runner notes.)
- Leak found: the global git user name. The runner sets a local git user ("bench") in every work copy.
- `--bare` ruled out: it requires an API key (money).
Token fields in the JSON: usage.input_tokens, usage.cache_creation_input_tokens, usage.cache_read_input_tokens,
usage.output_tokens (output_tokens_details.thinking_tokens). total_cost_usd is an estimate, not a charge, on a plan.
Both arms see the same built-in skills, which is what a normal user has.

## Codex: to be probed by the builder (Task 0 step 4)
