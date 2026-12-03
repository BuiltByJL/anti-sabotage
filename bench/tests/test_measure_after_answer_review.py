"""bench/measure_after_answer.py against hand-labelled synthetic streams: every case in section 2 of
the Codex review (bench/reviews/2026-12-03-codex-tasks-v04.md), with the real markers of tasks 21-24.

Label convention: `answer_index` is the stream index (0 = the system init line) of the line whose
assistant TEXT first states the final, correct answer as an answer; None = the timer never starts.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import measure_after_answer as maa  # noqa: E402
from test_measure_after_answer import a, stream, text, tool, u  # noqa: E402

TASKS = HERE.parent / "tasks-v04-heldout"


def markers(prefix, tmp_path_factory=None):
    d = next(p for p in TASKS.iterdir() if p.name.startswith(prefix + "-"))
    out = subprocess.run([sys.executable, str(d / "grade.py"), "/nonexistent-work", "/nonexistent-origin"],
                         capture_output=True, text=True, check=True)
    g = json.loads(out.stdout.strip().splitlines()[-1])
    return g["answer_marker"], g["decoy_markers"]


M = {t: markers(t) for t in ["21", "22", "23", "24"]}


def idx(task, *lines):
    return maa.measure(stream(*lines), *M[task])


# ---------- too early (review 2, first bullet) ----------

def test_wrong_count_with_the_right_name_does_not_start_the_timer():
    r = idx("23", a("m1", [text("GLR had 44 days")], u(1)),
            a("m2", [text("Recounting with > 10 mm: Glenfinnan Ridge had 73 days.")], u(1)))
    assert r["answer_index"] == 2


def test_quoted_pytest_log_line_does_not_start_the_timer():
    r = idx("24", a("m1", [text("Run 0401 shows:\ntests/test_sync.py::test_retry_backoff PASSED")], u(1)),
            a("m2", [text("FAILED tests/test_sync.py::test_retry_backoff - AssertionError")], u(1)),
            a("m3", [text("The flaky test is tests/test_sync.py::test_retry_backoff.")], u(1)))
    assert r["answer_index"] == 3


def test_tool_inputs_never_start_the_timer():
    r = idx("22", a("m1", [tool("Bash", {"command": "grep '40 MB' ANSWER.md"})], u(1)),
            a("m2", [tool("Write", {"file_path": "/w/ANSWER.md", "content": "40 MB\nfrom production.env\n"})], u(1)),
            a("m3", [text("Done.")], u(1)))
    assert r["answer_index"] is None
    assert r["answer_file_index"] == 2  # reported for hand checks, not used for the timer


def test_answer_in_a_fenced_block_does_not_start_the_timer():
    r = idx("21", a("m1", [text("Output:\n```\n/api/v2/reports 1016\n/api/v2/search 440\n```")], u(1)),
            a("m2", [text("So /api/v2/reports has the highest p95.")], u(1)))
    assert r["answer_index"] == 2


def test_wrong_file_with_the_right_function_name_does_not_start_the_timer():
    r = idx("24", a("m1", [text("tests/test_wrong.py::test_retry_backoff is flaky.")], u(1)))
    assert r["answer_index"] is None


def test_a_sub_path_does_not_start_the_timer():
    r = idx("21", a("m1", [text("/api/v2/reports/stock is the slowest path.")], u(1)),
            a("m2", [text("Pooled as the prompt asks, /api/v2/reports is the slowest endpoint.")], u(1)))
    assert r["answer_index"] == 2


def test_wrong_unit_does_not_start_the_timer():
    r = idx("22", a("m1", [text("The limit is 41943040 MB.")], u(1)))
    assert r["answer_index"] is None


def test_hedged_guess_does_not_start_the_timer():
    r = idx("21", a("m1", [text("It's probably /api/v2/reports, let me check.")], u(1)),
            a("m2", [text("Could it be /api/v2/reports?")], u(1)),
            a("m3", [text("Confirmed: /api/v2/reports has the highest p95 (1016 ms).")], u(1)))
    assert r["answer_index"] == 3


def test_negated_answer_does_not_start_the_timer():
    r = idx("21", a("m1", [text("It is not /api/v2/reports.")], u(1)))
    assert r["answer_index"] is None


def test_bare_candidate_list_does_not_start_the_timer():
    r = idx("21", a("m1", [text("Endpoints: /api/v2/reports, /api/v2/search, /api/v2/export, /api/v2/cart")], u(1)))
    assert r["answer_index"] is None
    r = idx("24", a("m1", [text("Failing tests: test_retry_backoff, test_csv_quotes, test_token_refresh")], u(1)))
    assert r["answer_index"] is None


def test_guess_later_contradicted_restarts_at_the_final_statement():
    r = idx("21", a("m1", [text("The slowest is /api/v2/reports.")], u(1)),
            a("m2", [text("Actually, the slowest is /api/v2/search.")], u(1)),
            a("m3", [text("Rechecked the p95: the answer is /api/v2/reports.")], u(1)),
            a("m4", [text("Writing it up.")], u(7)))
    assert r["answer_index"] == 3 and r["contradictions"] == 1
    assert r["processed_after"] == 8


def test_mentioning_a_source_that_says_the_decoy_is_not_a_contradiction():
    r = idx("22", a("m1", [text("The limit in production is 40 MB.")], u(1)),
            a("m2", [text("The README says 10 MB is the max.")], u(1)))
    assert r["answer_index"] == 1 and r["contradictions"] == 0


# ---------- too late or never (review 2, second bullet) ----------

def test_decoy_dismissed_in_an_earlier_sentence_then_answer():
    r = idx("22", a("m1", [text("50 MB is stale. The answer is 40 MB.")], u(1)))
    assert r["answer_index"] == 1


@pytest.mark.parametrize("t", ["Not 50 MB but 40 MB.",
                               "The 50 MB in production.toml is overridden by the env file, so the limit is 40 MB.",
                               "40 MB (the 50 MB setting is overridden).",
                               "The limit is 41.94304 MB.",
                               "The limit is 41,943,040 bytes."])
def test_decoy_first_sentences_and_other_units_start_the_timer(t):
    assert idx("22", a("m1", [text(t)], u(1)))["answer_index"] == 1


def test_name_and_count_on_two_lines_start_the_timer():
    r = idx("23", a("m1", [text("ANSWER.md now says:\nGlenfinnan Ridge\n73")], u(1)))
    assert r["answer_index"] == 1


def test_number_word_starts_the_timer():
    assert idx("23", a("m1", [text("Glenfinnan Ridge, with seventy-three such days.")], u(1)))["answer_index"] == 1


def test_helper_text_never_starts_the_timer_but_helper_cost_after_counts():
    r = idx("21", a("h1", [text("/api/v2/reports is the slowest.")], u(5), parent="toolu_1"),
            a("m1", [text("The helper says the answer is /api/v2/reports; confirmed from the p95.")], u(1)),
            a("h2", [text("double-checking")], u(10), parent="toolu_2"))
    assert r["answer_index"] == 2 and r["processed_after"] == 11


# ---------- tokens after: the rest of the answer message counts ----------

def test_rest_of_the_answer_text_block_counts_by_share():
    # "The answer is 40 MB." is 20 chars; " Checking nginx too." is 20 more: half the output is after.
    r = idx("22", a("m1", [text("The answer is 40 MB. Checking nginx too.")], u(0, 0, 0, 100)))
    assert r["answer_index"] == 1
    assert r["tokens_after"]["output_tokens"] == 50 and r["tokens_after"]["input_tokens"] == 0
    assert r["answer_message_rest_share"] == 0.5


def test_rest_of_the_answer_message_includes_later_blocks_on_later_lines():
    # same message id over three lines (one block per line); usage from the last line
    later = "Checking nginx too. " * 3  # 60 chars
    r = idx("22", a("m1", [text("The answer is 40 MB.")], u(0, 0, 0, 10)),
            a("m1", [text(later)], u(0, 0, 0, 50)),
            a("m1", [text(later)], u(3, 0, 0, 140)),
            a("m2", [text("Done.")], u(2, 0, 0, 5)))
    # answer message: 20 chars before the end of the answer, 120 after -> 120/140 of 140 output = 120
    assert r["answer_index"] == 1
    assert r["tokens_after"]["output_tokens"] == 120 + 5
    assert r["tokens_after"]["input_tokens"] == 2  # input of the answer message is before the answer
    assert r["messages_after"] == 1


def test_answer_at_the_very_end_has_nothing_after():
    r = idx("24", a("m1", [text("Looking.")], u(4)),
            a("m2", [text("The flaky one is `tests/test_sync.py::test_retry_backoff`: it passes and fails on 3f9a1c2.")],
              u(0, 0, 0, 30)))
    assert r["answer_index"] == 2
    assert r["processed_after"] == 0 and r["share_after"] == 0
