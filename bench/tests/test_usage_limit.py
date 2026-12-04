"""A usage/rate limit is not a result: the runner raises UsageLimited and writes no result file,
and the scheduler stops the whole batch so a re-run after the reset picks the runs up."""
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as bench
import schedule as sched
from test_runner import HERE, make_task, make_skill, fake
from test_sessions import make_long_task, SESSION_AGENT

LIMIT_TEXT = "You've hit your weekly limit"


def printer(*events, code=1):
    """An agent that prints these JSON events (one per line) and exits with `code`."""
    src = "import json,sys\nfor e in %r: print(json.dumps(e))\nsys.exit(%d)\n" % (list(events), code)
    return {"fake": {"cmd": [sys.executable, "-c", src], "usage_path": ["usage"]}}


def no_result_files(out):
    return not list(Path(out).glob("*.json"))


def test_limit_event_raises_and_writes_no_result(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    out = tmp_path / "out"
    with pytest.raises(bench.UsageLimited) as e:
        bench.run_one(t, "without", "fake", 1, s, out, fake("limited"))
    assert LIMIT_TEXT in str(e.value)
    assert no_result_files(out)
    # the raw output is kept for a look, away from the result files and raw/
    kept = list((out / "usage-limited").glob("*.stdout.txt"))
    assert len(kept) == 1 and "usage_limit_reached" in kept[0].read_text()
    assert not (out / "raw").exists()


@pytest.mark.parametrize("marker", [{"api_error_status": 429}, {"api_error_status": "429"},
                                    {"api_error_type": "rate_limit_error"},
                                    {"api_error": "usage_limit_reached"}])
def test_each_default_marker_alone_is_enough(tmp_path, marker):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    ev = {"type": "result", "result": "limit hit", **marker}
    with pytest.raises(bench.UsageLimited, match="limit hit"):
        bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", printer(ev))
    assert no_result_files(tmp_path / "out")


def test_a_marker_on_an_earlier_line_counts(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    agents = printer({"type": "system", "api_error_status": 429, "result": "early"},
                     {"type": "result", "usage": {"input_tokens": 1}}, code=0)
    with pytest.raises(bench.UsageLimited, match="early"):
        bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)


def test_api_500_is_a_service_error_and_nested_text_is_not_a_limit(tmp_path):
    # v0.4 harness (item 2): an API 500 is an infra error, classified before grading, never a wrong answer.
    # The limit marker words only inside a tool result (not a top-level key) still do not stop the batch.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    agents = printer({"type": "user", "message": {"content": '{"api_error": "usage_limit_reached"}'}},
                     {"type": "result", "is_error": True, "api_error_status": 500,
                      "api_error_type": "api_error", "result": "overloaded",
                      "usage": {"input_tokens": 1}})
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert rec["correct"] is None and rec["exit"] == 1
    assert rec["infra_error"] is True and "service error" in rec["infra_reasons"][0]
    assert len(list((tmp_path / "out").glob("*.json"))) == 1


def test_limit_markers_are_configurable_per_agent(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    agents = printer({"type": "error", "code": "quota_exceeded", "message": "quota"})
    agents["fake"]["limit_markers"] = {"code": ["quota_exceeded"]}
    with pytest.raises(bench.UsageLimited):
        bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    # configured markers replace the defaults
    agents = printer({"type": "result", "api_error_status": 429, "usage": {"input_tokens": 1}})
    agents["fake"]["limit_markers"] = {"code": ["quota_exceeded"]}
    rec = bench.run_one(make_task(tmp_path / "b"), "without", "fake", 1, s, tmp_path / "out2", agents)
    assert rec["correct"] is False


def test_default_markers():
    assert bench.DEFAULT_LIMIT_MARKERS == {"api_error_status": [429], "api_error_type": ["rate_limit_error"],
                                           "api_error": ["usage_limit_reached"]}


def test_limit_in_session_2_stops_the_run_with_no_result(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "limit2", "3"]), make_skill(tmp_path)
    out = tmp_path / "out"
    with pytest.raises(bench.UsageLimited, match=LIMIT_TEXT):
        bench.run_one(t, "without", "fake", 1, s, out, SESSION_AGENT)
    assert no_result_files(out)
    kept = (out / "usage-limited" / "L1-fake__fake__without__r1.stdout.txt").read_text()
    assert "=== session 1" in kept and "=== session 2" in kept
    assert "=== session 3" not in kept  # session 3 never ran


def test_run_py_main_exits_3_with_the_message(tmp_path, capsys):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    af = tmp_path / "agents.json"
    af.write_text(json.dumps(fake("limited")))
    code = bench.main(["--task", "99", "--arm", "without", "--tool", "fake", "--out", str(tmp_path / "out"),
                       "--tasks-dir", str(t.parent), "--skill-dir", str(s), "--agents", str(af)])
    assert code == 3
    assert "usage limit" in capsys.readouterr().err
    assert no_result_files(tmp_path / "out")


def _sched_setup(tmp_path, prompts, mode):
    tasks_dir = tmp_path / "tasks"
    for i, prompt in enumerate(prompts):
        t = make_task(tmp_path, timeout_s=60)
        (t / "PROMPT.md").write_text(prompt + "\n")
        t.rename(tasks_dir / f"{i + 1:02d}-fake")
    s = make_skill(tmp_path)
    log = tmp_path / "agent.log"
    af = tmp_path / "agents.json"
    af.write_text(json.dumps({"fake": {"cmd": [sys.executable, str(HERE / "fake_agent.py"), mode, "{prompt}"],
                                       "env": {"FAKE_LOG": str(log)}, "usage_path": ["usage"]}}))
    return tasks_dir, s, af, log


def _args(tasks_dir, s, af, out, tasks, parallel):
    return ["--run", "--parallel", str(parallel), "--tasks", tasks, "--arms", "with,without,reminder",
            "--tool", "fake", "--reps", "1", "--out", str(out), "--tasks-dir", str(tasks_dir),
            "--skill-dir", str(s), "--agents", str(af)]


def test_scheduler_stops_on_first_limit_and_rerun_continues(tmp_path, capsys):
    tasks_dir, s, af, log = _sched_setup(tmp_path, ["x", "x"], "limited")
    out = tmp_path / "out"
    args = _args(tasks_dir, s, af, out, "01,02", 1)
    assert sched.main(args) == 3
    text = capsys.readouterr().out
    stopped = [l for l in text.splitlines() if l.startswith("STOPPED:")]
    assert stopped == [f"STOPPED: usage limit: {LIMIT_TEXT} · resets Dec 7, 9am. Finished results are kept; "
                       "re-run the same command after the reset to continue."]
    assert log.read_text().count("limited") == 1, "no new job may start after the limit"
    assert no_result_files(out)
    assert not bench.STOP.is_set()
    # after the reset: the same command runs every job
    af.write_text(af.read_text().replace('"limited"', '"ok"'))
    assert sched.main(args) == 0
    assert len(list(out.glob("*.json"))) == 6


def test_scheduler_kills_live_jobs_on_a_limit_and_they_write_nothing(tmp_path, capsys):
    # task 01's agent hits the limit; task 02's agent is busy (sleeps) and must be stopped, not graded
    tasks_dir, s, af, log = _sched_setup(tmp_path, ["limit", "sleep"], "session")
    out = tmp_path / "out"
    args = _args(tasks_dir, s, af, out, "01,02", 6)
    t0 = time.monotonic()
    assert sched.main(args) == 3
    assert time.monotonic() - t0 < 40
    assert "STOPPED: usage limit:" in capsys.readouterr().out
    assert no_result_files(out)
    assert not bench._LIVE
