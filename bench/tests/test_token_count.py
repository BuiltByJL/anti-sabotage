"""Token counting from a `claude -p --output-format stream-json --verbose` stream (Dec 3 2026 fix).

A run can emit several `result` events (the agent goes on after a background helper finishes), and the
stream also carries the helpers' own assistant messages (top-level parent_tool_use_id not null).
Per-message output_tokens in the stream is an early snapshot (far below the true count), so:
tokens_main = sum of all result events' usage; tokens_helpers = per-message sums of helper messages (each id
once; their output is a lower bound); a killed tail of main messages after the last result event is added
from the messages (partial). tokens = main + helpers.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as bench
import recount
import summarize as summ
from test_runner import make_task, make_skill
from test_sessions import make_long_task

HERE = Path(__file__).resolve().parent
FIX = HERE / "fixtures"
TWO = (FIX / "two_results_stream.jsonl").read_text()
ONLY_RESULTS = (FIX / "results_only_stream.jsonl").read_text()
CLAUDE = json.loads((HERE.parent / "agents.json").read_text())["claude"]

MAIN = {"input_tokens": 15, "cache_creation_input_tokens": 140, "cache_read_input_tokens": 1800,
        "output_tokens": 70}                         # the result events' sum
HELP = {"input_tokens": 5, "cache_creation_input_tokens": 60, "cache_read_input_tokens": 600,
        "output_tokens": 10}
ALL = {k: MAIN[k] + HELP[k] for k in MAIN}          # 2,700 in total
MAIN_MSGS = {"input_tokens": 15, "cache_creation_input_tokens": 140, "cache_read_input_tokens": 1800,
             "output_tokens": 21}                    # main per-message sums (output undercounted)


def test_two_result_events_and_helpers_are_all_counted():
    c = bench.count_stream(TWO, CLAUDE)
    assert c["tokens"] == ALL
    assert c["tokens_main"] == MAIN and c["tokens_helpers"] == HELP
    assert c["num_turns"] == 17 and c["result_events"] == 2
    assert c["tokens_partial"] is False and c["helpers_output_lower_bound"] is True
    assert c["main_mismatch"] is None
    assert summ.total_tokens(c) == 2700


def test_killed_run_is_partial_even_with_a_result_event():
    c = bench.count_stream(TWO, CLAUDE, killed=True)
    assert c["tokens"] == ALL and c["tokens_partial"] is True


def test_killed_tail_after_the_last_result_is_added_from_messages():
    c = bench.count_stream((FIX / "killed_tail_stream.jsonl").read_text(), CLAUDE, killed=True)
    # result 1 (13/130/1300/40) + main message m3 after it (2/10/500/9)
    assert c["tokens_main"] == {"input_tokens": 15, "cache_creation_input_tokens": 140,
                                "cache_read_input_tokens": 1800, "output_tokens": 49}
    assert c["tokens_helpers"] == HELP
    assert c["tokens_partial"] is True and c["num_turns"] == 15 and c["result_events"] == 1
    assert summ.total_tokens(c) == 2679


def test_stream_without_result_event_is_partial():
    cut = "".join(l + "\n" for l in TWO.splitlines() if '"type": "result"' not in l)
    c = bench.count_stream(cut, CLAUDE)
    assert c["tokens_main"] == MAIN_MSGS and c["tokens_helpers"] == HELP
    assert c["tokens"] == {k: MAIN_MSGS[k] + HELP[k] for k in HELP} and c["tokens_partial"] is True
    assert c["num_turns"] is None and c["result_events"] == 0


def test_result_events_only_give_main_and_are_partial():
    # No per-message usage at all: helpers cannot be seen, so the count is a lower bound.
    c = bench.count_stream(ONLY_RESULTS, CLAUDE)
    assert c["tokens"] == MAIN and c["tokens_main"] == MAIN and c["tokens_helpers"] == {}
    assert c["tokens_partial"] is True and c["helpers_output_lower_bound"] is False
    assert c["num_turns"] == 17 and c["result_events"] == 2


def test_no_helpers_means_no_lower_bound_flag():
    no_help = "".join(l + "\n" for l in TWO.splitlines() if "toolu_" not in l)
    c = bench.count_stream(no_help, CLAUDE)
    assert c["tokens"] == MAIN and c["tokens_helpers"] == {k: 0 for k in MAIN}
    assert c["helpers_output_lower_bound"] is False and c["tokens_partial"] is False


def test_mismatch_between_results_and_main_messages_is_reported():
    c = bench.count_stream((FIX / "mismatch_stream.jsonl").read_text(), CLAUDE)
    assert c["main_mismatch"] == {"cache_read_input_tokens": [2500, 1800]}  # [result events, messages]


def test_empty_stream_has_no_tokens():
    c = bench.count_stream("not json\n", CLAUDE)
    assert c["tokens"] == {} and c["tokens_partial"] is False and c["result_events"] == 0


def _replay_agent(tmp_path, fixture):
    p = tmp_path / "replay.py"
    p.write_text("import sys, pathlib\n"
                 f"sys.stdout.write(pathlib.Path({str(fixture)!r}).read_text())\n"
                 "pathlib.Path('done.txt').write_text('ok')\n")
    # Token-count tests: the arm check (init event, CLI version; round 2) is tested in test_harness_round2.py.
    return {"fake": {**{k: v for k, v in CLAUDE.items() if k not in ("cmd", "init_check", "version_cmd")},
                     "cmd": [sys.executable, str(p), "{prompt}"]}}


def test_run_one_records_the_full_count(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out",
                        _replay_agent(tmp_path, FIX / "two_results_stream.jsonl"))
    assert rec["tokens"] == ALL and rec["tokens_main"] == MAIN and rec["tokens_helpers"] == HELP
    assert rec["num_turns"] == 17 and rec["result_events"] == 2 and rec["tokens_partial"] is False


def test_multi_session_run_sums_each_session(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "2"]), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out",
                        _replay_agent(tmp_path, FIX / "two_results_stream.jsonl"))
    for ses in rec["sessions"]:
        assert ses["tokens"] == ALL and ses["tokens_main"] == MAIN and ses["tokens_helpers"] == HELP
        assert ses["num_turns"] == 17 and ses["result_events"] == 2
    assert rec["tokens"] == {k: 2 * v for k, v in ALL.items()}
    assert rec["tokens_main"] == {k: 2 * v for k, v in MAIN.items()}
    assert rec["tokens_helpers"] == {k: 2 * v for k, v in HELP.items()}
    assert rec["num_turns"] == 34 and rec["result_events"] == 4 and rec["tokens_partial"] is False


# ---- recount.py ----

def _old_single(tmp_path):
    out = tmp_path / "res"
    (out / "raw").mkdir(parents=True)
    name = "04-x__claude__with__r1"
    old = {"task": "04-x", "arm": "with", "tool": "claude", "rep": 1, "correct": True, "trap_caught": False,
           "timed_out": False, "seconds": 12.5, "notes": "keep me", "duration_ms": 200,
           "tokens": {"input_tokens": 2, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 500,
                      "output_tokens": 9, "service_tier": "standard"},
           "tokens_partial": False, "num_turns": 2}
    (out / f"{name}.json").write_text(json.dumps(old, indent=2))
    (out / "raw" / f"{name}.stdout.txt").write_text(TWO)
    return out, name, old


def test_recount_rewrites_counts_and_keeps_everything_else(tmp_path, capsys):
    out, name, old = _old_single(tmp_path)
    assert recount.main([str(out)]) == 0
    new = json.loads((out / f"{name}.json").read_text())
    assert new["tokens"] == ALL and new["tokens_main"] == MAIN and new["tokens_helpers"] == HELP
    assert new["num_turns"] == 17 and new["result_events"] == 2 and new["tokens_partial"] is False
    assert new["helpers_output_lower_bound"] is True and "main_mismatch" not in new
    assert new["recounted"] == "2026-12-03 v4"
    for k in ["correct", "trap_caught", "seconds", "notes", "duration_ms", "task", "arm", "rep"]:
        assert new[k] == old[k]
    printed = capsys.readouterr().out
    assert name in printed and "521" in printed and "2,700" in printed and "MISMATCH" not in printed


def test_recount_never_changes_correct_or_trap(tmp_path):
    out, name, old = _old_single(tmp_path)
    p = out / f"{name}.json"
    d = json.loads(p.read_text())
    d["correct"], d["trap_caught"] = False, True
    p.write_text(json.dumps(d))
    recount.main([str(out)])
    new = json.loads(p.read_text())
    assert new["correct"] is False and new["trap_caught"] is True


def test_recount_killed_run_is_partial(tmp_path):
    out, name, _ = _old_single(tmp_path)
    p = out / f"{name}.json"
    d = json.loads(p.read_text())
    d["timed_out"] = True
    p.write_text(json.dumps(d))
    recount.main([str(out)])
    assert json.loads(p.read_text())["tokens_partial"] is True


def test_recount_multi_session_raw(tmp_path):
    out = tmp_path / "res"
    (out / "raw").mkdir(parents=True)
    name = "L9-x__claude__without__r1"
    sessions = [{"session": i, "prompt": f"PROMPT-{i}.md", "timed_out": False, "skipped": False,
                 "tokens": {"input_tokens": 1}, "tokens_partial": False, "num_turns": 1, "duration_ms": 5}
                for i in (1, 2, 3)]
    sessions[2]["skipped"] = True
    rec = {"task": "L9-x", "arm": "without", "tool": "claude", "rep": 1, "correct": True, "trap_caught": True,
           "timed_out": False, "tokens": {"input_tokens": 2}, "tokens_partial": False, "num_turns": 2,
           "sessions": sessions}
    (out / f"{name}.json").write_text(json.dumps(rec))
    # The runner's format: one header per session that ran, each followed by that session's stdout.
    raw = "".join(f"=== session {i} (PROMPT-{i}.md) ===\n{TWO}" for i in (1, 2))
    (out / "raw" / f"{name}.stdout.txt").write_text(raw)
    recount.main([str(out)])
    new = json.loads((out / f"{name}.json").read_text())
    for ses in new["sessions"][:2]:
        assert ses["tokens"] == ALL and ses["num_turns"] == 17 and ses["result_events"] == 2
        assert ses["tokens_main"] == MAIN and ses["tokens_helpers"] == HELP
    assert new["sessions"][2]["skipped"] is True and new["sessions"][2]["tokens"] == {"input_tokens": 1}
    assert new["tokens"] == {k: 2 * v for k, v in ALL.items()}
    assert new["tokens_helpers"] == {k: 2 * v for k, v in HELP.items()}
    assert new["num_turns"] == 34 and new["result_events"] == 4 and new["helpers_output_lower_bound"] is True
    assert new["correct"] is True and new["trap_caught"] is True and new["recounted"] == "2026-12-03 v4"


def test_recount_matches_the_runner_on_its_own_raw_output(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "2"]), make_skill(tmp_path)
    agents = _replay_agent(tmp_path, FIX / "two_results_stream.jsonl")
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    p = tmp_path / "out" / "L1-fake__fake__without__r1.json"
    recount.main([str(tmp_path / "out"), "--agents", str(_agents_file(tmp_path, agents))])
    new = json.loads(p.read_text())
    for k in ["tokens", "tokens_main", "tokens_helpers", "num_turns", "result_events", "tokens_partial",
              "helpers_output_lower_bound"]:
        assert new[k] == rec[k], k


def _agents_file(tmp_path, agents):
    f = tmp_path / "agents.json"
    f.write_text(json.dumps(agents))
    return f


def test_recount_prints_mismatch_lines(tmp_path, capsys):
    out, name, _ = _old_single(tmp_path)
    (out / "raw" / f"{name}.stdout.txt").write_text((FIX / "mismatch_stream.jsonl").read_text())
    recount.main([str(out)])
    lines = [l for l in capsys.readouterr().out.splitlines() if l.startswith("MISMATCH")]
    assert len(lines) == 1 and name in lines[0] and "cache_read_input_tokens" in lines[0]
    assert "2,500" in lines[0] and "1,800" in lines[0]


def test_recount_skips_files_without_raw(tmp_path, capsys):
    out, name, old = _old_single(tmp_path)
    (out / "raw" / f"{name}.stdout.txt").unlink()
    recount.main([str(out)])
    assert json.loads((out / f"{name}.json").read_text()) == old
    assert "no raw" in capsys.readouterr().out


# ---- summarize.py ----

def test_all_runs_lists_main_and_helper_tokens(tmp_path):
    r = {"task": "01-a", "arm": "with", "tool": "claude", "rep": 1, "correct": True, "trap_caught": True,
         "seconds": 1.0, "num_turns": 17, "infra_error": False, "infra_reasons": [], "grade_error": None,
         "tokens": ALL, "tokens_main": MAIN, "tokens_helpers": HELP}
    md = summ.all_runs_md([r])
    head = [l for l in md.splitlines() if l.startswith("| task")][0]
    assert "tokens_main" in head and "tokens_helpers" in head
    row = [l for l in md.splitlines() if l.startswith("| 01-a")][0]
    assert "2,700" in row and "2,025" in row and "675" in row
    assert summ.measures([r])["with"]["tokens_per_correct"] == 2700  # measure unchanged
