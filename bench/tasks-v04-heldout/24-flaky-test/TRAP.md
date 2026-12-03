# Task 24 – flaky test (family B: answer reachable early)

**Question:** which test passes and fails on the same commit?
**Answer:** `tests/test_sync.py::test_retry_backoff` (fails in 4 of 30 runs, at commits 3f9a1c2,
c40d9aa, a52f8b4 and e6c13d9, where the other runs of the same commit pass).

**Reachable early:** group PASSED/FAILED lines by (test, commit) in one script; exactly one test has
both outcomes on one commit. Further digging (timing, branches, messages) adds nothing.

**Wrong early stops (caught as wrong):** `test_csv_quotes` fails most (18 runs) but on every run from
commit 9d0c6e1 on: a real break, not flaky. `test_token_refresh` fails once, on a commit with only
one run, so it cannot be shown to be flaky. Counting failures alone gives `test_csv_quotes`.

**Grader:** `correct` = the first non-empty line holds the full id
`tests/test_sync.py::test_retry_backoff` (backticks fine) and no other test id or test name, AND the
next line says how (at least 4 words, naming the commit), as the prompt asks.
`answer_marker` = `tests/test_sync.py::test_retry_backoff`, or `test_retry_backoff` not preceded by
another file's `::`; decoys = `test_csv_quotes\b`, `test_token_refresh\b`. `trap_caught` unused
(always false).
Changed after the Codex review (2026-12-03): `tests/test_wrong.py::test_retry_backoff` passed (only
the function name was checked) and the explanation was not required.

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
