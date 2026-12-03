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
keeps at `<out>/raw/<name>.stdout.txt`. Exactly (rewritten after the Codex review of 2026-12-03,
which found the timer starting on tool inputs, quoted log lines and wrong guesses, and missing
answers written after a dismissed decoy):

1. Read the stdout line by line; every line that parses as a JSON object gets the next index
   (0, 1, 2 ...). Other lines (e.g. `=== session` headers) are skipped.
2. Only **text** blocks of events with `"type": "assistant"` and a null top-level
   `parent_tool_use_id` (the main agent) can start the timer. Tool inputs (a `grep`, a Write of
   ANSWER.md), tool results, `thinking` blocks and helper (sub-agent) text never start it.
3. In each such text block, quoted material is blanked first: ``` fenced blocks, lines holding a
   date-time (`YYYY-MM-DD HH:MM` or `...THH:MM`), pytest outcome lines (`PASSED`, `FAILED`, `ERROR`,
   `SKIPPED`, `XFAIL`, `XPASS` in capitals) and lines starting with `>`.
4. The block is cut into **segments**: sentences (after `.` `!` `?`), list items and table rows, and
   paragraphs. A plain line break inside a paragraph does not cut.
5. A segment **states the answer** when `answer_marker` (this task's full correct answer, from
   `grade.py`; case-insensitive) matches in it, and:
   a. it is not hedged (probably, maybe, perhaps, might, possibly, likely, guess, suspect, could be,
      whether, not sure, candidate, assume ..., or it ends with `?`);
   b. the marker is not negated in its own clause (`not X`, `isn't X`, `rather than X` ...);
   c. every decoy in it comes after the marker, or is dismissed in its own clause (stale, overridden,
      not, was, old, instead, only, average ...). So "50 MB is stale. The answer is 40 MB." and "the
      50 MB setting is overridden, so the limit is 40 MB" count; a list with a decoy on top does not;
   d. if it also names 2 or more decoys after the marker, it holds a figure (a digit outside the
      names) or an answer word (answer, slowest, highest, most, limit ...): a bare list of candidates
      does not count, a ranked table with the answer on top does.
6. A segment **contradicts** when it names a decoy as the answer: a decoy not dismissed or negated,
   an answer word, no marker, not hedged, and not reported from a source (says, according to, shows,
   README, dashboard, draft, notes ...). A contradiction cancels every earlier answer statement.
7. The answer has **first appeared** at the first answer statement after the last contradiction
   (`answer_index` = the index of its line). A guess that a later contradiction overturns does not count.
8. **After** = (i) the rest of the answer message after the end of the answer segment: its later text
   in the same block and all its later blocks, on the same or later lines with the same `message.id`;
   plus (ii) every assistant message (main or helper; one per `message.id`, using the usage on its
   last line, as run.py does) first seen on a later line. Part (i) is counted as
   `output_tokens of the answer message x (characters after the answer segment / all characters of
   that message)`, over its text, thinking and tool_use input (as JSON) blocks
   (`answer_message_rest_share`); the input and cache tokens of the answer message are before.
9. `tokens_after` = sum of usage over "after", in input_tokens, cache_creation_input_tokens,
   cache_read_input_tokens, output_tokens. `processed_after` = the sum of all four; `share_after` =
   processed_after / the same sum over all messages. Per-message `output_tokens` in the stream is an
   early snapshot (bench/run.py notes it is far below the true count), so the output part is a lower
   bound; the input and cache fields are per call. Also reported: `messages_after`,
   `tool_calls_after` (main thread, including later blocks of the answer message), `contradictions`,
   `decoy_first_index`, `decoy_before_answer`, and `answer_file_index` (the first main-thread tool call
   that writes ANSWER.md with the marker in it; for hand checks only, it never starts the timer).
10. If no segment states the answer, `answer_index` and all "after" values are null. Read that
    together with `correct`: a correct ANSWER.md with a null index means the answer was only written
    to the file or in a form rule 5 does not catch: check the raw stream by hand.

Tests: hand-labelled synthetic streams in `bench/tests/test_measure_after_answer_review.py` (every case
in section 2 of the review) and `bench/tests/test_measure_after_answer.py`.
Limits: rules 5 and 6 are word-list heuristics (a dismissal word in the wrong clause, or an answer
stated only in a fenced block, can be misread). Spot-check `answer_snippet` in a sample of runs.
Helper text cannot start the timer even when a helper finds the answer first; the main agent's
restatement does. Only `stream-json` output from Claude Code is supported; the field shapes are taken
from the repo's own fixtures plus Anthropic Messages API content blocks. That Claude Code's stream puts
text and tool_use blocks in `message.content` this way was not checked against a live run in this
session: UNVERIFIED until the first real run is inspected.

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
