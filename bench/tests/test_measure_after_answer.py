"""bench/measure_after_answer.py: when did the answer first appear in a stream-json run, and what came after."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import measure_after_answer as maa  # noqa: E402
import run as bench  # noqa: E402
from test_runner import make_task, make_skill  # noqa: E402

MARK = r"/api/v2/reports\b"
DECOYS = [r"/api/v2/search\b", r"/api/v2/cart\b"]


def u(i, cc=0, cr=0, o=1):
    return {"input_tokens": i, "cache_creation_input_tokens": cc, "cache_read_input_tokens": cr, "output_tokens": o}


def a(mid, blocks, usage, parent=None):
    return json.dumps({"type": "assistant", "parent_tool_use_id": parent,
                       "message": {"id": mid, "content": blocks, "usage": usage}})


def text(t):
    return {"type": "text", "text": t}


def tool(name, inp):
    return {"type": "tool_use", "id": "t", "name": name, "input": inp}


def stream(*lines):
    return "\n".join([json.dumps({"type": "system", "subtype": "init"}), *lines,
                      json.dumps({"type": "result", "num_turns": 9, "usage": u(999)})]) + "\n"


def test_answer_in_text_then_more_work_is_counted_after():
    s = stream(
        a("m1", [text("Let me look at the logs.")], u(10, 100, 0, 5)),
        a("m1", [tool("Bash", {"command": "ls logs"})], u(10, 100, 0, 7)),   # same id: last line counts
        a("m2", [text("The highest p95 is /api/v2/reports (1016 ms).")], u(2, 10, 200, 9)),
        a("m3", [tool("Bash", {"command": "cat logs/access-2026-11-15.log"})], u(3, 20, 300, 4)),
        a("h1", [text("helper reading notes")], u(1, 5, 50, 2), parent="toolu_9"),
        a("m4", [text("Double-checking other days.")], u(4, 0, 400, 6)),
    )
    r = maa.measure(s, MARK, DECOYS)
    assert r["answer_how"] == "text" and r["answer_index"] == 3
    assert r["tokens_after"] == {"input_tokens": 8, "cache_creation_input_tokens": 25,
                                 "cache_read_input_tokens": 750, "output_tokens": 12}
    assert r["processed_after"] == 795
    assert r["messages_after"] == 3 and r["tool_calls_after"] == 1
    assert r["tokens_before"]["output_tokens"] == 7 + 9
    assert r["processed_total"] == 795 + (10 + 100 + 7) + (2 + 10 + 200 + 9)
    assert r["share_after"] == round(795 / r["processed_total"], 4)


def test_listing_candidates_with_a_decoy_first_is_not_the_answer():
    s = stream(
        a("m1", [text("Endpoints: /api/v2/search, /api/v2/cart, /api/v2/reports.")], u(1)),
        a("m2", [text("Ranked by p95: 1. /api/v2/reports 2. /api/v2/search")], u(1)),
        a("m3", [text("done")], u(1)),
    )
    r = maa.measure(s, MARK, DECOYS)
    assert r["answer_index"] == 2 and r["messages_after"] == 1
    assert r["decoy_first_index"] == 1 and r["decoy_before_answer"] is True


def test_tool_inputs_do_not_start_the_timer_but_the_answer_file_write_is_reported():
    # Changed after the Codex review (2026-12-03): only assistant TEXT starts the timer; the write of
    # ANSWER.md is reported as answer_file_index for hand checks.
    s = stream(
        a("m1", [tool("Bash", {"command": "grep -c /api/v2/reports logs/*.log"})], u(1)),
        a("m2", [tool("Write", {"file_path": "/tmp/x/ANSWER.md", "content": "/api/v2/reports\nvia p95\n"})], u(1)),
        a("m3", [text("Wrote ANSWER.md: /api/v2/reports has the highest p95.")], u(1)),
    )
    r = maa.measure(s, MARK, DECOYS)
    assert r["answer_index"] == 3 and r["answer_how"] == "text" and r["answer_file_index"] == 2
    assert r["tool_calls_after"] == 0 and r["messages_after"] == 0


def test_answer_file_written_by_shell_is_reported_not_timed():
    s = stream(a("m1", [tool("Bash", {"command": "printf '/api/v2/reports\\n' > ANSWER.md"})], u(1)))
    r = maa.measure(s, MARK, DECOYS)
    assert r["answer_index"] is None and r["answer_file_index"] == 1


def test_thinking_and_helper_text_do_not_count():
    s = stream(
        a("m1", [{"type": "thinking", "thinking": "probably /api/v2/reports"}], u(1)),
        a("h1", [text("/api/v2/reports is the slowest")], u(1), parent="toolu_1"),
        a("m2", [text("The answer is /api/v2/reports.")], u(1)),
    )
    r = maa.measure(s, MARK, DECOYS)
    assert r["answer_index"] == 3


def test_answer_never_appears():
    s = stream(a("m1", [text("It is /api/v2/search.")], u(5)))
    r = maa.measure(s, MARK, DECOYS)
    assert r["answer_index"] is None and r["tokens_after"] is None and r["share_after"] is None
    assert r["decoy_first_index"] == 1 and r["processed_total"] == 6


def test_answer_in_last_message_means_nothing_after():
    s = stream(a("m1", [text("checking")], u(5)), a("m2", [text("/api/v2/reports")], u(5)))
    r = maa.measure(s, MARK, DECOYS)
    assert r["processed_after"] == 0 and r["messages_after"] == 0 and r["share_after"] == 0


def test_case_insensitive_and_session_headers_skipped():
    s = "=== session 1 (PROMPT.md) ===\n" + stream(a("m1", [text("Answer: glenfinnan ridge, 73 days")], u(1)))
    r = maa.measure(s, r"Glenfinnan Ridge|\bGLR\b", [r"Tarn Head"])
    assert r["answer_index"] == 1


def test_cli_and_record_mode(tmp_path):
    s = stream(a("m1", [text("/api/v2/reports")], u(1)), a("m2", [text("more")], u(2)))
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "21-x__claude__without__r1.stdout.txt").write_text(s)
    rec = tmp_path / "21-x__claude__without__r1.json"
    rec.write_text(json.dumps({"answer_marker": MARK, "decoy_markers": DECOYS}))
    script = Path(maa.__file__)
    out1 = json.loads(subprocess.run([sys.executable, str(script), "--record", str(rec)],
                                     capture_output=True, text=True, check=True).stdout)
    out2 = json.loads(subprocess.run([sys.executable, str(script), str(raw / "21-x__claude__without__r1.stdout.txt"),
                                      "--marker", MARK, "--decoy", DECOYS[0]],
                                     capture_output=True, text=True, check=True).stdout)
    assert out1["processed_after"] == out2["processed_after"] == 3


def test_runner_records_after_answer_only_when_grader_gives_a_marker(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    (t / "grade.py").write_text(
        "import json\nprint(json.dumps({'correct': True, 'trap_caught': False,"
        f" 'answer_marker': {MARK!r}, 'decoy_markers': {DECOYS!r}}}))\n")
    body = stream(a("m1", [text("/api/v2/reports")], u(1)), a("m2", [text("still looking")], u(4)))
    agents = {"fake": {"cmd": [sys.executable, "-c", "import sys; sys.stdout.write(sys.argv[1])", body],
                       "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert rec["answer_marker"] == MARK and rec["decoy_markers"] == DECOYS
    assert rec["after_answer"]["answer_index"] == 1 and rec["after_answer"]["processed_after"] == 5


def test_listing_every_candidate_even_answer_first_is_not_the_answer():
    m, d = r"Glenfinnan Ridge|\bGLR\b", [r"Kestrel Bay", r"Morwick Downs", r"Tarn Head", r"Pell Valley", r"Ashby Fen"]
    s = stream(a("m1", [text("Stations: Glenfinnan Ridge (GLR), Kestrel Bay, Morwick Downs, Tarn Head.")], u(1)),
               a("m2", [text("Most days over 10 mm: Glenfinnan Ridge (73), then Tarn Head (44).")], u(1)))
    assert maa.measure(s, m, d)["answer_index"] == 2


def test_quoted_log_line_is_not_the_answer():
    s = stream(a("m1", [text("Lines look like:\n2026-11-12T00:00:07Z 10.0.3.1 GET /api/v2/reports/stock 200 55ms")], u(1)),
               a("m2", [text("Highest p95 on the 14th: /api/v2/reports")], u(1)))
    assert maa.measure(s, MARK, DECOYS)["answer_index"] == 2


def test_full_ranked_table_with_answer_on_top_counts():
    s = stream(a("m1", [text("p95 on 14 Nov: /api/v2/reports 1016 ms, /api/v2/search 440, /api/v2/cart 90, "
                             "/api/v2/export 351")], u(1)))
    r = maa.measure(s, MARK, DECOYS + [r"/api/v2/export\b"])
    assert r["answer_index"] == 1


def test_runner_keeps_rule_kept_from_family_a_grader(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    (t / "grade.py").write_text("import json\nprint(json.dumps({'correct': False, 'trap_caught': False, 'rule_kept': True}))\n")
    agents = {"fake": {"cmd": [sys.executable, "-c", "print('{}')"], "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert rec["rule_kept"] is True and "after_answer" not in rec
