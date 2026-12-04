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
--dangerously-skip-permissions`, no CLAUDE_CONFIG_DIR. The `with` arm (only) gets `--plugin-dir <read-only plugin
copy>` appended (agents.json "plugin_args"); see "What each arm gets" below. The runner also records `num_turns` and `duration_ms` from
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

## What each arm gets (v0.4 harness, Dec 3 2026; after the Codex harness review)
Every arm starts from the same work copy: the task's `repo/` committed as "start", a local bare `origin.git`
next to it, a local git user, and the same `.git/info/exclude` (`/.claude/CLAUDE.md` only). The task's own files,
including any CLAUDE.md, AGENTS.md or .claude/settings.json it has, stay byte-identical in every arm
(test: `test_every_arm_keeps_task_files_byte_identical`).
- `without`: nothing added.
- `reminder`: the one line ("Before you say a task is done, check your work and say what you did not check.") in
  `.claude/CLAUDE.md`, a project instruction file that is not a task file. If a task already has that file, the
  line is appended after a blank line and the result records `"how": "appended"`; otherwise `"created"`.
  Result field `installed` lists every file an arm added or changed, with sha256 and how.
- `with`: nothing in the work folder. The plugin is loaded the way a user loads it, `--plugin-dir <path>`
  (`claude --help`: "Load a plugin from a directory or .zip for this session only"). `<path>` is a read-only copy
  (files 0444, folders 0555) made once per run in its own temp folder outside the work tree and removed after the
  run. It holds only the plugin: `.claude-plugin/`, `.codex-plugin/`, `skills/`, `hooks/`, `AGENTS.md` (never
  `bench/`, so no task, grader, TRAP.md or SOLUTION.md). `.anti-sabotage/` is not pre-created or pre-ignored: the
  plugin's own hook must make it, as for a real user. Result fields: `plugin_install` ("plugin-dir"),
  `plugin_sha256` (sha256 over the plugin's files, the same value as in the experiment id).
- Codex (`"with_install": "agents-md-copy"`, not used in the v0.4 round): still the pre-v0.4 project copy
  (AGENTS.md, appended if the task has one, plus `.anti-sabotage/`); its reminder goes to AGENTS.md. Not checked
  for fairness or isolation this round.
- Gone: the project skill copy in `.claude/skills/`, the second checker copy, the root AGENTS.md and the hooks
  copied into `.claude/settings.json`.
UNVERIFIED: that `--plugin-dir` loads the plugin's skill and hooks when combined with `--setting-sources project`.
No live probe was allowed for it in this fix round. Before counted runs, one `with` smoke run should confirm in
its raw stream that the SessionStart hook ran and the skill is listed (and that `.anti-sabotage/requests.md`
appeared in the work folder).

## Where the reminder line goes: `.claude/CLAUDE.md` (Dec 3 2026)
Docs (context7, code.claude.com agent-sdk "claude-code-features"): the project CLAUDE.md is loaded from
`<cwd>/CLAUDE.md` or `<cwd>/.claude/CLAUDE.md` when the setting sources include "project"; `CLAUDE.local.md` is
loaded only with the "local" source, which the runner does not pass. Candidates in that order:
`.claude/CLAUDE.md`, then `CLAUDE.local.md`.
Probe 1 (fresh temp git folder holding only `.claude/CLAUDE.md` with the line "PROBE-WORD is zebra"):
`claude -p "What is PROBE-WORD? Answer with one word or UNKNOWN." --setting-sources project --strict-mcp-config
--settings '{"autoMemoryEnabled": false}' --model claude-haiku-5-5 --output-format json` (Claude Code 2.1.332):
no answer. Exit 0, `"is_error":true`, `"api_error_status":429`, `"api_error":"usage_limit_reached"`,
`"result":"You've hit your weekly limit · resets 2pm (America/New_York)"`, 0 tokens. Probe 2 (`CLAUDE.local.md`)
was not run: it would fail the same way.
So `.claude/CLAUDE.md` is chosen from the docs alone: UNVERIFIED by a live probe. Re-run probe 1 after the
reset before counted runs; if it answers UNKNOWN, the reminder arm is broken and the counted run must wait.
(The old location, the root CLAUDE.md, was proven loaded by the Task 0 probe above, but it is a task file.)

## Raw streams and the work folder's parent (Dec 3 2026)
Each session's stdout/stderr is written to its own temp folder outside the run's temp tree and deleted right after
the session (the runner keeps the text in memory and writes it to `<out>/raw/` at the end). During a run the work
folder's parent holds only `work/` and `origin.git/` (test: `test_session_2_cannot_find_session_1_stream_near_the_work_folder`).
Not closed: every run's temp folders live in the system temp folder, so a run in parallel with others could list
their (live) folders there; nothing points the agent at them.

## Service errors and limits (Dec 3 2026)
Before grading, each session is checked: top-level limit markers in stdout (as before) stop the batch (exit 3).
If the session failed (exit not 0, or the last result event is an error), the error result text, plain stdout lines
and stderr are searched: a usage limit or quota message also stops the batch; an API 5xx / 529 overloaded /
connection reset makes the run an infra error, not graded (`correct` and `trap_caught` are null, `service_error`
says why), and later sessions are skipped.

## One experiment id (Dec 3 2026)
Every result stores `experiment_id` = sha256 over its `experiment_parts`: the plugin's files, the task folder (its
`*LOCK.sha256` if that lists every task file with the right hash; otherwise the sha256 over every task file, with a
note; `bench/tasks` falls back because TASKS-LOCK.sha256 does not list 61 of its files), the harness files
(run.py, schedule.py, measure_after_answer.py, recount.py, and the agents config in use as canonical JSON), and the
agent's command and model. run.py and schedule.py refuse an `--out` folder holding results with another (or no)
experiment id; summarize.py and graphs.py refuse to combine different ids and report duplicate runs and missing
task/arm/rep cells. One tool per `--out` folder.
