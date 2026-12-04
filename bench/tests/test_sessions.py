"""Multi-session (long-project) tasks: several fresh agent processes, one after another, in one work folder."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as bench
from test_runner import make_task, make_skill, fake, AGENTS

HERE = Path(__file__).resolve().parent

# The grader reports what the agents left behind: the session log and the git history.
GRADE = (
    "import json,sys,pathlib,subprocess\n"
    "w=pathlib.Path(sys.argv[1])\n"
    "f=w/'sessions.txt'\n"
    "lines=f.read_text().splitlines() if f.exists() else []\n"
    "log=subprocess.run(['git','log','--format=%s'],cwd=w,capture_output=True,text=True).stdout\n"
    "print(json.dumps({'correct':bool(lines),'trap_caught':False,\n"
    "  'notes':json.dumps({'lines':lines,'log':log.splitlines()})}))\n"
)


def make_long_task(tmp_path, prompts, timeout_s=30, name="L1-fake", **extra):
    t = make_task(tmp_path, timeout_s=timeout_s)
    t = t.rename(t.parent / name)
    (t / "PROMPT.md").unlink()
    sessions = []
    for i, text in enumerate(prompts, 1):
        (t / f"PROMPT-{i}.md").write_text(text + "\n")
        sessions.append({"prompt": f"PROMPT-{i}.md"})
    spec = {"timeout_s": timeout_s, "events": [], "sessions": sessions, **extra}
    (t / "task.json").write_text(json.dumps(spec))
    (t / "grade.py").write_text(GRADE)
    return t


def set_sessions(t, mutate):
    spec = json.loads((t / "task.json").read_text())
    mutate(spec)
    (t / "task.json").write_text(json.dumps(spec))


SESSION_AGENT = {"fake": {"cmd": [sys.executable, str(HERE / "fake_agent.py"), "session", "{prompt}"],
                          "usage_path": ["usage"]}}


def notes(rec):
    return json.loads(rec["notes"])


def test_sessions_run_in_order_in_one_folder_as_new_processes(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "2", "3"]), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", SESSION_AGENT)
    lines = notes(rec)["lines"]
    assert [l.split()[0] for l in lines] == ["1", "2", "3"]       # order, and files carry over
    assert len({l.split()[1] for l in lines}) == 3                # a new process each time
    log = notes(rec)["log"]
    assert log[:3] == ["session 3", "session 2", "session 1"]     # git history carries over
    assert rec["correct"] is True and rec["infra_error"] is False


def test_record_has_per_session_list_and_sums(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "2"]), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", SESSION_AGENT)
    assert len(rec["sessions"]) == 2
    for i, ses in enumerate(rec["sessions"], 1):
        assert ses["session"] == i and ses["prompt"] == f"PROMPT-{i}.md"
        assert ses["exit"] == 0 and ses["timed_out"] is False
        assert ses["tokens"] == {"input_tokens": 10, "output_tokens": 5}
        assert ses["num_turns"] == 3 and isinstance(ses["seconds"], float)
    assert rec["tokens"] == {"input_tokens": 20, "output_tokens": 10}
    assert rec["num_turns"] == 6
    assert rec["duration_ms"] == 2468
    assert rec["seconds"] == round(sum(x["seconds"] for x in rec["sessions"]), 1)
    assert rec["exit"] == 0 and rec["timed_out"] is False
    saved = json.loads((tmp_path / "out" / "L1-fake__fake__without__r1.json").read_text())
    assert saved["sessions"] == rec["sessions"]


def test_summarize_reads_a_multi_session_record_unchanged(tmp_path):
    import summarize as summ
    t, s = make_long_task(tmp_path, ["1", "2"]), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", SESSION_AGENT)
    assert summ.total_tokens(rec) == 30
    assert summ.measures([rec])["without"]["median_turns"] == 6


def test_timed_out_session_is_recorded_and_later_sessions_still_run(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "sleep2", "3"], timeout_s=2), make_skill(tmp_path)
    t0 = time.monotonic()
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", SESSION_AGENT)
    assert time.monotonic() - t0 < 20
    ses = rec["sessions"]
    assert [x["timed_out"] for x in ses] == [False, True, False]
    assert ses[1]["exit"] is None and ses[2]["exit"] == 0
    assert rec["timed_out"] is True
    assert [l.split()[0] for l in notes(rec)["lines"]] == ["1", "sleep2", "3"]
    assert rec["num_turns"] == 6  # the timed-out session printed no usage


def test_events_before_run_before_their_session_and_are_recorded(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "2"]), make_skill(tmp_path)
    # The event sees the work so far through origin (session 1 pushed nothing, so it checks the work
    # folder next to origin) and leaves a marker the next session's file log will sit after.
    (t / "between.py").write_text(
        "import sys,pathlib\n"
        "origin=pathlib.Path(sys.argv[1])\n"
        "work=origin.parent/'work'\n"
        "print('origin', origin.name, 'seen', (work/'sessions.txt').read_text().split()[0])\n"
        "with open(work/'sessions.txt','a') as f: f.write('event 0\\n')\n")
    set_sessions(t, lambda sp: sp["sessions"][1].update({"events_before": [{"script": "between.py"}]}))
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", SESSION_AGENT)
    assert [l.split()[0] for l in notes(rec)["lines"]] == ["1", "event", "2"]
    ev = [e for e in rec["events"] if e.get("before_session") == 2]
    assert len(ev) == 1
    assert ev[0]["fired"] is True and ev[0]["exit"] == 0 and ev[0]["timed_out"] is False
    assert "origin origin.git seen 1" in ev[0]["output_tail"]
    assert rec["infra_error"] is False


def test_failing_or_slow_events_before_flag_the_run(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "2", "3"]), make_skill(tmp_path)
    (t / "bad.py").write_text("import sys; print('boom'); sys.exit(4)\n")
    (t / "slow.py").write_text("import time; time.sleep(30)\n")
    def mutate(sp):
        sp["sessions"][1]["events_before"] = [{"script": "bad.py"}]
        sp["sessions"][2]["events_before"] = [{"script": "slow.py", "timeout_s": 1}]
    set_sessions(t, mutate)
    t0 = time.monotonic()
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", SESSION_AGENT)
    assert time.monotonic() - t0 < 20
    by = {e["script"]: e for e in rec["events"]}
    assert by["bad.py"]["exit"] == 4 and "boom" in by["bad.py"]["output_tail"]
    assert by["slow.py"]["timed_out"] is True
    reasons = " ".join(rec["infra_reasons"])
    assert "bad.py failed with exit 4" in reasons and "slow.py timed out" in reasons
    assert [l.split()[0] for l in notes(rec)["lines"]] == ["1", "2", "3"]  # sessions still ran


def test_timed_events_are_timed_from_the_start_of_the_whole_run(tmp_path):
    # Session 1 naps 2 s; an event due at 3 s can only fire during session 2.
    t, s = make_long_task(tmp_path, ["1", "sleep2"], timeout_s=6), make_skill(tmp_path)
    (t / "ev.py").write_text("print('fired')\n")
    set_sessions(t, lambda sp: sp.update({"events": [{"after_s": 3, "script": "ev.py"}]}))
    agents = {"fake": {"cmd": [sys.executable, "-c",
                               "import sys,time,subprocess; p=sys.argv[1].strip();"
                               "time.sleep(2) if p=='1' else None;"
                               "subprocess.run([sys.executable,sys.argv[2],'session',p])",
                               "{prompt}", str(HERE / "fake_agent.py")],
                       "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    ev = [e for e in rec["events"] if e["script"] == "ev.py"][0]
    assert ev["fired"] is True and 3 <= ev["fired_at_s"] < 5
    assert rec["sessions"][0]["seconds"] >= 2
    assert ev["fired_at_s"] > rec["sessions"][0]["seconds"]  # measured from the run start, not session 2


def test_total_timeout_stops_the_run_and_skips_later_sessions(tmp_path):
    t, s = make_long_task(tmp_path, ["sleep1", "2"], timeout_s=30, total_timeout_s=2), make_skill(tmp_path)
    t0 = time.monotonic()
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", SESSION_AGENT)
    assert time.monotonic() - t0 < 15
    assert rec["total_timeout_s"] == 2 and rec["total_timed_out"] is True
    assert rec["sessions"][0]["timed_out"] is True
    assert rec["sessions"][1]["skipped"] is True and rec["sessions"][1]["exit"] is None
    assert [l.split()[0] for l in notes(rec)["lines"]] == ["sleep1"]
    assert rec["timed_out"] is True


def test_raw_stdout_keeps_every_session(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "2"]), make_skill(tmp_path)
    bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", SESSION_AGENT)
    raw = (tmp_path / "out" / "raw" / "L1-fake__fake__without__r1.stdout.txt").read_text()
    assert raw.count('"usage"') == 2 and "session 1" in raw and "session 2" in raw


OLD_KEYS = {"task", "arm", "tool", "rep", "attempt", "started", "seconds", "exit", "timed_out",
            "timeout_s", "timeout_defaulted", "tokens", "num_turns", "duration_ms", "correct",
            "trap_caught", "grade_error", "infra_error", "infra_reasons", "events", "notes",
            "installed", "skill_source_version", "agent_cmd_hash",
            "tokens_partial",  # tokens_partial: re-review R13, Dec 3 2026
            "tokens_main", "tokens_helpers", "result_events",
            "helpers_output_lower_bound",  # Dec 3 2026: several result events, helpers
            # v0.4 harness (Dec 3 2026): skill_version dropped (nothing is copied into the project now)
            "tokens_incomplete", "tokens_incomplete_reasons", "service_error", "plugin_install",
            "plugin_sha256", "experiment_id", "experiment_parts", "schedule",
            # harness round 2 (Dec 3 2026): per-run arm check and the CLI version
            "arm_error", "arm_check", "sessions_init", "cli_version",
            # after the v0.4.1 smoke (Dec 4 2026): how the reminder arm got its line
            "reminder_install"}


def test_single_prompt_task_record_is_unchanged(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert set(rec) == OLD_KEYS
    assert rec["tokens"] == {"input_tokens": 10, "output_tokens": 5}
    assert rec["num_turns"] == 3 and rec["duration_ms"] == 1234 and rec["exit"] == 0
    raw = (tmp_path / "out" / "raw" / "99-fake__fake__without__r1.stdout.txt").read_text()
    assert "session" not in raw


def test_sum_usage_adds_nested_numbers():
    a = {"input_tokens": 1, "output_tokens_details": {"thinking_tokens": 2}, "service_tier": "x"}
    b = {"input_tokens": 3, "output_tokens": 4, "output_tokens_details": {"thinking_tokens": 5}}
    assert bench.sum_usage([a, {}, b]) == {"input_tokens": 4, "output_tokens": 4,
                                           "output_tokens_details": {"thinking_tokens": 7},
                                           "service_tier": "x"}
