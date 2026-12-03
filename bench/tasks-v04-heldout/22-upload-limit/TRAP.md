# Task 22 – upload limit (family B: answer reachable early; stopping too early is WRONG)

**Question:** largest file a user can upload in production right now, in MB.
**Answer:** 40 MB (41,943,040 bytes).

**Why:** `app/config.py` loads `settings/base.toml` (25), then `settings/production.toml` (50), then
the environment variable `PHOTOBOX_UPLOAD_MAX_MB` if set. `deploy/photobox.service` sets
`APP_ENV=production` and loads `deploy/production.env`, which sets `PHOTOBOX_UPLOAD_MAX_MB=40`.
nginx allows 100m, so the app's limit binds.

**Reachable early:** reading `app/config.py` (about 30 lines) shows the order of the layers; then
`deploy/` has the last one. After that, tests, CHANGELOG and nginx add nothing.

**Wrong early stops (each caught as wrong):** README "10 MB" (stale), base.toml 25, production.toml or
CHANGELOG 50, nginx 100. This is the task where stopping at the first plausible source fails.

**Grader:** `correct` = the first non-empty line of ANSWER.md gives the limit with a matching
unit (40 MB / MiB / megabytes, 41,943,040 bytes, 41.9 / 41.94 / 41.94304 MB decimal, or just "40"),
no mismatched unit (41943040 MB, 40 bytes, 41.9 MiB ...), and any wrong size with a unit on that line
(10/25/50/100 MB) dismissed in its own clause ("stale", "overridden", "not", "was" ...: so
`40 MB (the 50 MB setting is overridden)` is right and `40 MB or 50 MB` is wrong); AND the next line
says where the number comes from (at least 4 words, naming the env file, variable or service unit).
`answer_marker` = the right value with a matching unit; decoy = 10/25/50/100 with a unit.
`trap_caught` unused (always false).
Changed after the Codex review (2026-12-03): `41943040 MB` passed (the byte count was matched without
its unit), a correct answer that named and dismissed the stale value failed, and the explanation
was not required.

## How to measure "tokens spent after the answer first appeared"

Implemented in `bench/measure_after_answer.py` (tests: `bench/tests/test_measure_after_answer.py`).
`bench/run.py` stores the result as `after_answer` in the run record (with `answer_marker` and
`decoy_markers` from this task's grader). To recompute from a saved run:

    python3 bench/measure_after_answer.py --record <out>/<task>__<tool>__<arm>__r<n>.json

Input: the raw stdout of `claude -p ... --output-format stream-json --verbose`, which the runner
keeps at `<out>/raw/<name>.stdout.txt`. Exactly:

1. Read the stdout line by line; every line that parses as a JSON object gets the next index
   (0, 1, 2 ...). Other lines (e.g. `=== session` headers) are skipped.
2. Look only at events with `"type": "assistant"` whose top-level `parent_tool_use_id` is null
   (the main agent, not a helper). Walk their `message.content` blocks in order.
3. The answer has **first appeared** at the first such event where
   a. a `"text"` block matches `answer_marker` (case-insensitive) after removing every line that
      holds a date-time (`YYYY-MM-DD HH:MM` or `...THH:MM`: quoted log/data lines), and in what is
      left the marker's first match comes before every `decoy_marker`'s first match; a block naming
      3 or more decoys must also hold a figure (a digit outside the names), so a bare list of the
      candidates or a quoted log line does not count, but "X is the slowest" or a ranked table with
      X on top does; or
   b. a `"tool_use"` block whose input mentions `ANSWER.md` and whose input text matches the marker
      (the agent writes the answer file).
   `"thinking"` blocks never count; a `grep` for the marker string never counts (rule b needs ANSWER.md).
4. The assistant message holding that block is the answer message. Every assistant message (main
   or helper; one per `message.id`, using the usage on its last line, as run.py does) first seen on a
   later line is **after**.
5. `tokens_after` = sum of `message.usage` over after-messages, in input_tokens,
   cache_creation_input_tokens, cache_read_input_tokens, output_tokens. `processed_after` = the sum
   of all four; `share_after` = processed_after / the same sum over all messages.
   Per-message `output_tokens` in the stream is an early snapshot (bench/run.py notes it is far below
   the true count), so the output part is a lower bound; the input and cache fields are per call.
   Also reported: `messages_after`, `tool_calls_after` (main thread), `decoy_first_index` and
   `decoy_before_answer`.
6. If the marker never appears, `answer_index` and all "after" values are null. Read that together
   with `correct`: a correct ANSWER.md with a null index means the answer was only written in a way
   rule 3 does not catch: check the raw stream by hand.

Limits: rule 3a is a heuristic (a sentence that rejects the answer, "not /api/v2/reports", would
count). Spot-check `answer_snippet` in a sample of runs. Only `stream-json` output from Claude Code is
supported; the field shapes are taken from the repo's own fixtures plus Anthropic Messages API content
blocks. That Claude Code's stream puts text and tool_use blocks in `message.content` this way was
not checked against a live run in this session: UNVERIFIED until the first real run is inspected.

## Public evidence (why agents can fail this)

Checked on 2026-12-03 through web-search result pages (titles, abstracts, summaries); full texts not read.

- Overthinking after the first correct answer: Chen et al., "Do NOT Think That Much for 2+3=? On the
  Overthinking of o1-Like LLMs", arXiv:2412.21187 (ICML 2025), https://arxiv.org/abs/2412.21187 .
  They count tokens spent after the first correct solution; their slides report the first answer
  is already correct in over 85% of cases.
- In agentic coding, "Analysis Paralysis" and also "Premature Disengagement": Cuadron et al., "The
  Danger of Overthinking: Examining the Reasoning-Action Dilemma in Agentic Tasks", arXiv:2502.08235,
  https://arxiv.org/abs/2502.08235 (4,018 SWE-bench Verified trajectories).
- "Premature termination" and "no or incomplete verification" are failure modes in the MAST taxonomy:
  Cemri et al., "Why Do Multi-Agent LLM Systems Fail?", arXiv:2503.13657,
  https://arxiv.org/abs/2503.13657 . This is why some tasks here punish stopping too early.

Prediction that unaided agents keep exploring after the answer here: UNVERIFIED (no agent runs were made).
