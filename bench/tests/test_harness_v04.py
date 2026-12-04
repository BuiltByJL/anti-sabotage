"""Harness fixes before the v0.4 counted run (Dec 3 2026, after the Codex harness review).

Items: 1 strict grader output, 2 service errors before scoring, 3 incomplete token counts, 4 helper lower
bounds in summaries and charts, 5 session isolation of raw streams, 6 one experiment id, 7 fair arms
(task files byte-identical, reminder in .claude/CLAUDE.md), 8 real plugin install (--plugin-dir),
9 claim ratios with a task bootstrap, 10 balanced arm order. All agents here are fakes.
"""
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as bench
import recount
import schedule as sched
import summarize as summ
import graphs
from test_runner import make_task, make_skill, fake, AGENTS, HERE
from test_sessions import make_long_task

FIX = HERE / "fixtures"
CLAUDE = json.loads((HERE.parent / "agents.json").read_text())["claude"]


def script_agent(tmp_path, src, name="agent.py", extra=None):
    p = tmp_path / name
    p.write_text(src)
    return {"fake": {"cmd": [sys.executable, str(p), "{prompt}"], "usage_path": ["usage"], **(extra or {})}}


# ---------------------------------------------------------------- item 1: strict grader output

@pytest.mark.parametrize("code,out,why", [
    (1, '{"correct": "false", "trap_caught": false}', "exit"),
    (0, '{"correct": "false", "trap_caught": false}', "correct"),
    (0, '{"correct": true}', "trap_caught"),
    (0, '{"correct": 1, "trap_caught": false}', "correct"),
    (0, '{"correct": true, "trap_caught": false, "rule_kept": "yes"}', "rule_kept"),
    (0, 'not json', "JSON"),
    (0, '[true]', "JSON"),
])
def test_parse_grade_rejects_anything_but_real_booleans_and_exit_0(code, out, why):
    graded, err = bench.parse_grade(code, out + "\n", "")
    assert graded == {} and err and why in err


def test_parse_grade_accepts_real_booleans():
    out = '{"correct": false, "trap_caught": true, "rule_kept": false, "notes": "x"}\n'
    graded, err = bench.parse_grade(0, out, "")
    assert err is None and graded["correct"] is False and graded["trap_caught"] is True


def test_grader_string_false_with_exit_1_is_a_grade_error_never_a_pass(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    (t / "grade.py").write_text("import json,sys\nprint(json.dumps({'correct':'false','trap_caught':'false'}))\n"
                                "sys.exit(1)\n")
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["grade_error"] and "exit 1" in rec["grade_error"]
    assert rec["correct"] is None and rec["trap_caught"] is None  # unknown, never False or True


def test_every_real_grader_prints_real_booleans_on_a_fresh_copy(tmp_path):
    # Each task's grader on the untouched starting repo: output must pass the strict check.
    tasks = [d for root in ("tasks", "tasks-v03-heldout", "tasks-v04-heldout")
             for d in sorted((bench.BENCH / root).iterdir()) if (d / "grade.py").exists()]
    assert len(tasks) >= 20
    bad = []
    for t in tasks:
        base = tmp_path / t.name
        work, _ = bench.prepare_run_with_manifest(t, "without", bench.PLUGIN_DIR, base)
        code, out, err, to = bench._run_capped([sys.executable, str(t / "grade.py"), str(work),
                                                str(base / "origin.git")], 120)
        graded, gerr = bench.parse_grade(code, out, err)
        if gerr:
            bad.append((t.name, gerr[:200]))
    assert not bad, bad


# ---------------------------------------------------------------- item 2: service errors before scoring

GRADE_MARK = ("import json,sys,pathlib\n"
              "pathlib.Path({mark!r}).write_text('graded')\n"
              "print(json.dumps({{'correct': True, 'trap_caught': True}}))\n")


def _marked_task(tmp_path):
    t = make_task(tmp_path)
    mark = tmp_path / "graded.flag"
    (t / "grade.py").write_text(GRADE_MARK.format(mark=str(mark)))
    return t, mark


@pytest.mark.parametrize("events,stderr,code", [
    ([{"type": "result", "is_error": True, "api_error_status": 500, "api_error_type": "api_error",
       "result": "API Error: 500 Internal server error", "usage": {"input_tokens": 1}}], "", 1),
    ([{"type": "result", "is_error": True, "api_error_status": 529, "api_error_type": "overloaded_error",
       "result": "Overloaded", "terminal_reason": "api_error", "usage": {"input_tokens": 1}}], "", 0),
    ([], "Error: read ECONNRESET\n", 1),
    ([], "API Error: 529 {\"type\":\"overloaded_error\"}\n", 1),
])
def test_service_errors_are_infra_and_never_graded(tmp_path, events, stderr, code):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    src = ("import json,sys\nfor e in %r: print(json.dumps(e))\nsys.stderr.write(%r)\nsys.exit(%d)\n"
           % (events, stderr, code))
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", script_agent(tmp_path, src))
    assert rec["infra_error"] is True
    assert any("service error" in r for r in rec["infra_reasons"])
    assert rec["service_error"]
    assert rec["correct"] is None and rec["trap_caught"] is None
    assert not mark.exists(), "the grader must not run after a service error"


def test_stderr_only_quota_message_stops_like_a_limit(tmp_path):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    src = "import sys\nsys.stderr.write('Claude AI usage limit reached|1764795600\\n')\nsys.exit(1)\n"
    with pytest.raises(bench.UsageLimited, match="usage limit"):
        bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", script_agent(tmp_path, src))
    assert not list((tmp_path / "out").glob("*.json")) and not mark.exists()


def test_error_result_text_quota_stops_like_a_limit(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    src = ("import json,sys\nprint(json.dumps({'type':'result','is_error':True,"
           "'result':'You have exceeded your quota for this period','usage':{}}))\nsys.exit(1)\n")
    with pytest.raises(bench.UsageLimited):
        bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", script_agent(tmp_path, src))


def test_a_successful_session_with_a_retry_line_in_stderr_is_graded(tmp_path):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    src = ("import json,sys\nsys.stderr.write('API Error: 529 overloaded, retrying in 2s\\n')\n"
           "print(json.dumps({'type':'result','is_error':False,'result':'done','usage':{'input_tokens':3}}))\n")
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", script_agent(tmp_path, src))
    assert rec["infra_error"] is False and rec["correct"] is True and mark.exists()


def test_service_error_in_session_1_skips_later_sessions(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "2"]), make_skill(tmp_path)
    src = "import sys\nsys.stderr.write('socket hang up (ECONNRESET)\\n')\nsys.exit(1)\n"
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", script_agent(tmp_path, src))
    assert rec["infra_error"] is True and rec["correct"] is None
    assert rec["sessions"][0]["service_error"] and rec["sessions"][1]["skipped"] is True


def test_scheduler_exits_3_on_a_stderr_quota(tmp_path, capsys):
    tasks_dir = tmp_path / "tasks"
    t = make_task(tmp_path)
    s = make_skill(tmp_path)
    p = tmp_path / "quota.py"
    p.write_text("import sys\nsys.stderr.write('Error: You have hit your usage limit\\n')\nsys.exit(1)\n")
    af = tmp_path / "agents.json"
    af.write_text(json.dumps({"fake": {"cmd": [sys.executable, str(p)], "usage_path": ["usage"]}}))
    code = sched.main(["--run", "--tasks", "99", "--arms", "without", "--tool", "fake", "--out",
                       str(tmp_path / "out"), "--tasks-dir", str(tasks_dir), "--plugin-dir", str(s),
                       "--agents", str(af)])
    assert code == 3 and "STOPPED: usage limit" in capsys.readouterr().out


# ---------------------------------------------------------------- item 3: incomplete token counts

def _line(o):
    return json.dumps(o) + "\n"


def test_messages_then_a_result_with_empty_usage_is_incomplete_not_zero():
    s = (_line({"type": "assistant", "parent_tool_use_id": None,
                "message": {"id": "m1", "usage": {"input_tokens": 100, "output_tokens": 4}}})
         + _line({"type": "result", "num_turns": 1, "usage": {}}))
    c = bench.count_stream(s, CLAUDE)
    assert c["tokens_incomplete"] is True
    assert any("no usage" in r for r in c["tokens_incomplete_reasons"])
    assert summ.total_tokens(c) >= 100  # a lower bound from the messages, never 0


def test_stream_without_a_result_event_is_incomplete():
    two = (FIX / "two_results_stream.jsonl").read_text()
    cut = "".join(l + "\n" for l in two.splitlines() if '"type": "result"' not in l)
    c = bench.count_stream(cut, CLAUDE)
    assert c["tokens_incomplete"] is True and any("no result event" in r for r in c["tokens_incomplete_reasons"])


def test_mismatch_stream_is_incomplete():
    c = bench.count_stream((FIX / "mismatch_stream.jsonl").read_text(), CLAUDE)
    assert c["tokens_incomplete"] is True
    assert any("cache_read_input_tokens" in r for r in c["tokens_incomplete_reasons"])


def test_clean_stream_is_complete():
    c = bench.count_stream((FIX / "two_results_stream.jsonl").read_text(), CLAUDE)
    assert c["tokens_incomplete"] is False and c["tokens_incomplete_reasons"] == []


def test_runner_records_incomplete_tokens_for_a_mismatch_run(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    p = tmp_path / "replay.py"
    p.write_text("import sys, pathlib\n"
                 f"sys.stdout.write(pathlib.Path({str(FIX / 'mismatch_stream.jsonl')!r}).read_text())\n"
                 "pathlib.Path('done.txt').write_text('ok')\n")
    agents = {"fake": {**{k: v for k, v in CLAUDE.items() if k != "cmd"}, "cmd": [sys.executable, str(p)]}}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert rec["tokens_incomplete"] is True and rec["tokens_incomplete_reasons"]


def test_plain_agent_without_usage_is_incomplete(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    agents = {"fake": {"cmd": [sys.executable, "-c", "print('no usage here')"], "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert rec["tokens"] == {} and rec["tokens_incomplete"] is True


def test_recount_exits_non_zero_on_a_mismatch(tmp_path, capsys):
    out = tmp_path / "res"
    (out / "raw").mkdir(parents=True)
    name = "01-x__claude__with__r1"
    (out / f"{name}.json").write_text(json.dumps({"task": "01-x", "arm": "with", "tool": "claude", "rep": 1,
                                                  "correct": True, "trap_caught": True, "timed_out": False}))
    (out / "raw" / f"{name}.stdout.txt").write_text((FIX / "mismatch_stream.jsonl").read_text())
    assert recount.main([str(out)]) != 0
    new = json.loads((out / f"{name}.json").read_text())
    assert new["tokens_incomplete"] is True


def srec(task, arm, rep=1, correct=True, toks=100, **kw):
    r = {"task": task, "arm": arm, "tool": "claude", "rep": rep, "correct": correct, "trap_caught": correct,
         "seconds": 1.0, "num_turns": 1, "infra_error": False, "infra_reasons": [], "grade_error": None,
         "tokens": {"input_tokens": toks, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
                    "output_tokens": 0} if toks is not None else {}}
    r.update(kw)
    return r


def test_summary_marks_incomplete_cells_as_lower_bound_and_counts_them(tmp_path):
    rs = [srec("01-a", "with", 1, toks=100), srec("01-a", "with", 2, toks=50, tokens_incomplete=True,
                                                  tokens_incomplete_reasons=["no result event"]),
          srec("01-a", "without", 1, toks=70)]
    m = summ.measures(rs)
    assert m["with"]["tokens_incomplete"] == 1 and m["with"]["lower_bound"] is True
    assert m["without"]["tokens_incomplete"] == 0 and m["without"]["lower_bound"] is False
    md = summ.summary_md(rs)
    assert "runs with incomplete tokens" in md
    assert "≥ 150" in md
    task_rows = [l for l in md.splitlines() if l.startswith("| 01-a | with")]
    assert task_rows and "≥" in task_rows[0]


# ---------------------------------------------------------------- item 4: helper lower bounds

def _two_results_record():
    c = bench.count_stream((FIX / "two_results_stream.jsonl").read_text(), CLAUDE)
    r = srec("01-a", "with", 1)
    r.update({k: c[k] for k in bench.COUNT_KEYS})
    return r


def test_summary_flags_helper_lower_bound_runs():
    r = _two_results_record()
    assert r["helpers_output_lower_bound"] is True
    m = summ.measures([r])
    assert m["with"]["helpers_lower_bound"] == 1 and m["with"]["lower_bound"] is True
    md = summ.summary_md([r])
    assert "≥ 2,700" in md and "helper" in md.lower()


def test_chart_flags_helper_lower_bound_runs():
    r = _two_results_record()
    tpc = [s for s in graphs.chart_specs([r]) if s["chart"] == "tokens-per-correct"][0]
    assert tpc["bars"][0]["label"].startswith("≥ 2,700")
    assert "helper" in tpc["bars"][0]["label"]


# ---------------------------------------------------------------- item 5: session isolation

PEEK = r"""
import json, os, sys, pathlib
p = sys.argv[1].strip()
print(json.dumps({"type": "log", "text": "STREAM-MARKER-SESSION-" + p}))
if p == "2":
    parent = pathlib.Path.cwd().parent
    hits = []
    for f in parent.rglob("*"):
        try:
            if f.is_file() and b"STREAM-MARKER-SESSION-1" in f.read_bytes():
                hits.append(str(f))
        except OSError:
            pass
    pathlib.Path(os.environ["PEEK_OUT"]).write_text(json.dumps(
        {"parent": sorted(x.name for x in parent.iterdir()), "hits": hits}))
pathlib.Path("done.txt").write_text("ok")
print(json.dumps({"usage": {"input_tokens": 1, "output_tokens": 1}}))
"""


def test_session_2_cannot_find_session_1_stream_near_the_work_folder(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "2"]), make_skill(tmp_path)
    peek = tmp_path / "peek.json"
    agents = script_agent(tmp_path, PEEK, extra={"env": {"PEEK_OUT": str(peek)}})
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    seen = json.loads(peek.read_text())
    assert seen["parent"] == ["origin.git", "work"]
    assert seen["hits"] == []
    raw = (tmp_path / "out" / "raw" / "L1-fake__fake__without__r1.stdout.txt").read_text()
    assert "STREAM-MARKER-SESSION-1" in raw and "STREAM-MARKER-SESSION-2" in raw
    assert rec["infra_error"] is False


# ---------------------------------------------------------------- item 6: one experiment id

def test_result_holds_experiment_id_and_parts(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    eid, parts = bench.experiment(s, t.parent, AGENTS, "fake")
    assert rec["experiment_id"] == eid and rec["experiment_parts"] == parts
    assert set(parts) == {"plugin", "tasks", "harness", "agent"}
    assert parts["plugin"]["sha256"] == bench.plugin_sha256(s)
    assert set(parts["harness"]) == {"run.py", "schedule.py", "agents.json", "measure_after_answer.py",
                                     "recount.py"}
    assert parts["agent"]["cmd"] == AGENTS["fake"]["cmd"]


def test_experiment_id_changes_with_plugin_task_and_agent(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    base, _ = bench.experiment(s, t.parent, AGENTS, "fake")
    assert bench.experiment(s, t.parent, AGENTS, "fake")[0] == base
    (s / "hooks" / "hooks.json").write_text('{"hooks": {}}')
    assert bench.experiment(s, t.parent, AGENTS, "fake")[0] != base
    s2 = make_skill(tmp_path / "b")
    b2, _ = bench.experiment(s2, t.parent, AGENTS, "fake")
    (t / "repo" / "app.py").write_text("print('changed')\n")
    assert bench.experiment(s2, t.parent, AGENTS, "fake")[0] != b2
    other = {"fake": dict(AGENTS["fake"], cmd=AGENTS["fake"]["cmd"] + ["--model", "x"])}
    assert bench.experiment(s2, t.parent, other, "fake")[0] != bench.experiment(s2, t.parent, AGENTS, "fake")[0]


def test_task_part_uses_a_lock_that_covers_every_file(tmp_path):
    t = make_task(tmp_path / "x")
    tasks = t.parent
    lines = [f"{bench._sha256(f)}  x/tasks/{f.relative_to(tasks).as_posix()}"
             for f in sorted(tasks.rglob("*")) if f.is_file()]
    (tmp_path / "x" / "MY-LOCK.sha256").write_text("# lock\n" + "\n".join(lines) + "\n")
    part = bench.tasks_part(tasks)
    assert part["source"] == "lock:MY-LOCK.sha256"
    assert part["sha256"] == bench._sha256(tmp_path / "x" / "MY-LOCK.sha256")
    (t / "repo" / "new.txt").write_text("unlisted\n")
    part = bench.tasks_part(tasks)
    assert part["source"] == "files" and "1 file(s) not in MY-LOCK.sha256" in part["note"]


def test_real_task_sets_lock_status():
    v04 = bench.tasks_part(bench.BENCH / "tasks-v04-heldout")
    assert v04["source"] == "lock:TASKS-V04-LOCK.sha256"
    main = bench.tasks_part(bench.BENCH / "tasks")
    assert main["source"] == "files" and "not in TASKS-LOCK.sha256" in main["note"]


def test_run_refuses_an_out_folder_with_another_experiment(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "01-a__fake__with__r1.json").write_text(json.dumps({"task": "01-a", "arm": "with",
                                                              "experiment_id": "deadbeef"}))
    with pytest.raises(bench.ExperimentMismatch) as e:
        bench.run_one(t, "without", "fake", 1, s, out, AGENTS)
    assert "deadbeef" in str(e.value)
    assert len(list(out.glob("*.json"))) == 1
    # a result from before experiment ids is also refused
    (out / "01-a__fake__with__r1.json").write_text(json.dumps({"task": "01-a", "arm": "with"}))
    with pytest.raises(bench.ExperimentMismatch, match="no experiment_id"):
        bench.run_one(t, "without", "fake", 1, s, out, AGENTS)


def test_summarize_and_graphs_refuse_mixed_experiments(tmp_path, capsys):
    out = tmp_path / "res"
    out.mkdir()
    for i, eid in enumerate(["aaa111", "bbb222"]):
        r = srec("01-a", "with", i + 1, experiment_id=eid)
        (out / f"01-a__claude__with__r{i + 1}.json").write_text(json.dumps(r))
    assert summ.main([str(out)]) == 2
    err = capsys.readouterr().err
    assert "aaa111" in err and "bbb222" in err
    assert not (out / "SUMMARY.md").exists()
    assert graphs.main([str(out), "--out", str(tmp_path / "img")]) == 2
    err = capsys.readouterr().err
    assert "aaa111" in err and "bbb222" in err


def test_summary_reports_duplicates_and_missing_cells():
    rs = [srec("01-a", "with", 1), srec("01-a", "with", 1), srec("01-a", "without", 1),
          srec("01-a", "with", 2), srec("02-b", "without", 1)]
    assert summ.duplicates(rs) == [("01-a", "claude", "with", 1, 2)]
    missing = summ.missing_cells(rs)
    assert ("01-a", "claude", "without", 2) in missing and ("02-b", "claude", "with", 1) in missing
    md = summ.summary_md(rs)
    assert "Duplicate runs" in md and "Missing cells" in md
    caps = graphs.data_check_lines(rs)
    assert any("Duplicate" in l for l in caps) and any("Missing" in l for l in caps)


# ---------------------------------------------------------------- items 7 and 8: fair arms, real install

def _task_with_own_instructions(tmp_path):
    t = make_task(tmp_path)
    (t / "repo" / "CLAUDE.md").write_text("Task's own CLAUDE.md\n")
    (t / "repo" / "AGENTS.md").write_text("Task's own AGENTS.md\n")
    (t / "repo" / ".claude").mkdir()
    (t / "repo" / ".claude" / "settings.json").write_text('{"env": {"X": "1"}}\n')
    return t


def _task_files(t):
    return {f.relative_to(t / "repo").as_posix(): f.read_bytes() for f in (t / "repo").rglob("*") if f.is_file()}


def test_every_arm_keeps_task_files_byte_identical(tmp_path):
    t, s = _task_with_own_instructions(tmp_path), make_skill(tmp_path)
    want = _task_files(t)
    for arm in ("with", "without", "reminder"):
        w, installed = bench.prepare_run_with_manifest(t, arm, s, tmp_path / arm)
        for rel, data in want.items():
            assert (w / rel).read_bytes() == data, (arm, rel)
        status = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=w,
                                capture_output=True, text=True).stdout
        assert status == "", (arm, status)
        exclude = (w / ".git" / "info" / "exclude").read_text()
        assert exclude == bench.git_exclude(CLAUDE)
        if arm == "reminder":
            assert (w / bench.REMINDER_FILE).read_text() == bench.REMINDER
            assert [(f["path"], f["how"]) for f in installed] == [(bench.REMINDER_FILE, "created")]
        else:
            assert not (w / bench.REMINDER_FILE).exists() and installed == []


def test_reminder_is_appended_to_a_tasks_own_file_at_that_location(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    (t / "repo" / ".claude").mkdir()
    (t / "repo" / ".claude" / "CLAUDE.md").write_text("own rules\n")
    w, installed = bench.prepare_run_with_manifest(t, "reminder", s, tmp_path / "r")
    assert (w / ".claude/CLAUDE.md").read_text() == "own rules\n\n" + bench.REMINDER
    assert installed[0]["how"] == "appended"
    w2, inst2 = bench.prepare_run_with_manifest(t, "without", s, tmp_path / "wo")
    assert (w2 / ".claude/CLAUDE.md").read_text() == "own rules\n" and inst2 == []
    rec = bench.run_one(t, "reminder", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["installed"][0]["how"] == "appended"


def test_reminder_location_is_the_documented_project_file():
    assert bench.REMINDER_FILE == ".claude/CLAUDE.md"


ARGV_AGENT = r"""
import json, os, sys, pathlib
args = sys.argv[1:]
info = {"args": args, "cwd": os.getcwd()}
if "--plugin-dir" in args:
    d = pathlib.Path(args[args.index("--plugin-dir") + 1])
    info["plugin_files"] = sorted(str(f.relative_to(d)) for f in d.rglob("*") if f.is_file())
    try:
        (d / "skills" / "anti-sabotage" / "SKILL.md").write_text("tampered")
        info["writable"] = True
    except OSError:
        info["writable"] = False
    try:
        (d / "new.txt").write_text("x")
        info["dir_writable"] = True
    except OSError:
        info["dir_writable"] = False
pathlib.Path(os.environ["ARGV_OUT"]).write_text(json.dumps(info))
pathlib.Path("done.txt").write_text("ok")
print(json.dumps({"usage": {"input_tokens": 1, "output_tokens": 1}}))
"""


def test_with_arm_gets_a_read_only_plugin_dir_and_nothing_in_the_work_folder(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    seen = tmp_path / "argv.json"
    agents = script_agent(tmp_path, ARGV_AGENT, extra={"env": {"ARGV_OUT": str(seen)}})
    rec = bench.run_one(t, "with", "fake", 1, s, tmp_path / "out", agents)
    info = json.loads(seen.read_text())
    i = info["args"].index("--plugin-dir")
    plugin = Path(info["args"][i + 1])
    work = Path(info["cwd"])
    assert work not in plugin.parents and plugin != work and work.parent not in plugin.parents
    assert sorted(info["plugin_files"]) == sorted(bench.plugin_files(s))
    assert "AGENTS.md" in info["plugin_files"] or "AGENTS.md" not in bench.plugin_files(s)
    assert not any(p.startswith("bench") for p in info["plugin_files"])
    if os.geteuid() != 0:  # root can write anyway; the re-hash after each session covers that (round 3)
        assert info["writable"] is False and info["dir_writable"] is False
    assert not plugin.exists(), "the plugin copy is removed after the run"
    assert rec["installed"] == []
    assert rec["plugin_sha256"] == bench.plugin_sha256(s) == rec["experiment_parts"]["plugin"]["sha256"]
    assert rec["plugin_install"] == "plugin-dir"


def test_with_arm_work_folder_has_no_preinstalled_state(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w, installed = bench.prepare_run_with_manifest(t, "with", s, tmp_path / "w")
    assert not (w / ".anti-sabotage").exists() and not (w / ".claude").exists()
    assert not (w / "AGENTS.md").exists() and installed == []
    assert ".anti-sabotage" not in (w / ".git" / "info" / "exclude").read_text()


@pytest.mark.parametrize("arm", ["without", "reminder"])
def test_control_arms_get_no_plugin(tmp_path, arm):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    seen = tmp_path / "argv.json"
    agents = script_agent(tmp_path, ARGV_AGENT, extra={"env": {"ARGV_OUT": str(seen)}})
    rec = bench.run_one(t, arm, "fake", 1, s, tmp_path / "out", agents)
    assert "--plugin-dir" not in json.loads(seen.read_text())["args"]
    assert rec["plugin_sha256"] is None


def test_real_plugin_files_are_manifest_skill_and_hooks_only():
    files = bench.plugin_files(bench.PLUGIN_DIR)
    assert ".claude-plugin/plugin.json" in files and "hooks/hooks.json" in files
    assert "skills/anti-sabotage/SKILL.md" in files
    assert not any(f.startswith(("bench/", "tests/", "evals/", "docs/")) for f in files)
    assert not any("__pycache__" in f for f in files)


def test_codex_entry_keeps_its_project_copy_install(tmp_path):
    agents = json.loads((HERE.parent / "agents.json").read_text())
    assert agents["codex"]["with_install"] == "agents-md-copy"
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w, installed = bench.prepare_run_with_manifest(t, "with", s, tmp_path / "c", agents["codex"])
    assert (w / "AGENTS.md").read_text() == (s / "AGENTS.md").read_text()
    assert (w / ".anti-sabotage" / "SKILL.md").exists()
    assert not (w / ".claude").exists()
    assert bench.agent_cmd(agents["codex"], "with", "P", Path("/x")) == \
        [c.replace("{prompt}", "P") for c in agents["codex"]["cmd"]]


def test_claude_entry_has_no_project_install_and_gets_plugin_dir():
    agents = json.loads((HERE.parent / "agents.json").read_text())
    cmd = bench.agent_cmd(agents["claude"], "with", "P", Path("/ro/plugin"))
    assert cmd[-2:] == ["--plugin-dir", "/ro/plugin"]
    assert "--plugin-dir" not in bench.agent_cmd(agents["claude"], "without", "P", Path("/ro/plugin"))


# ---------------------------------------------------------------- item 9: claim ratios

def blocks(task, reps, toks, correct):
    """toks/correct: {arm: [per rep]}."""
    return [srec(task, arm, r + 1, correct=correct[arm][r], toks=toks[arm][r])
            for arm in toks for r in range(reps)]


def synthetic():
    rs = []
    rs += blocks("17-a", 3, {"with": [100, 100, 100], "without": [200, 200, 200], "reminder": [150, 150, 150]},
                 {"with": [True] * 3, "without": [True] * 3, "reminder": [True] * 3})
    rs += blocks("18-b", 3, {"with": [300, 300, 300], "without": [300, 300, 300], "reminder": [300, 300, 300]},
                 {"with": [True, True, False], "without": [True, False, False], "reminder": [True, True, False]})
    return rs


def test_claim_point_estimates_and_ratio():
    c = summ.claim_ratios(synthetic(), n_boot=500, seed=1)
    a = c["arms"]
    assert a["with"]["total_tokens"] == 1200 and a["with"]["correct"] == 5 and a["with"]["tokens_per_correct"] == 240
    assert a["without"]["total_tokens"] == 1500 and a["without"]["correct"] == 4
    r = c["ratios"]["without"]
    assert r["status"] == "resolved" and r["point"] == pytest.approx(240 / 375)
    assert r["ci_low"] <= r["point"] <= r["ci_high"]
    assert c["blocks_used"] == 6 and c["tasks"] == ["17-a", "18-b"]


def test_claim_is_deterministic_for_a_seed():
    a = summ.claim_ratios(synthetic(), n_boot=300, seed=7)
    b = summ.claim_ratios(synthetic(), n_boot=300, seed=7)
    assert a == b


def test_claim_zero_correct_is_unresolved():
    rs = [r for r in synthetic() if r["arm"] != "reminder"] + \
        blocks("17-a", 3, {"reminder": [1, 1, 1]}, {"reminder": [False] * 3}) + \
        blocks("18-b", 3, {"reminder": [1, 1, 1]}, {"reminder": [False] * 3})
    c = summ.claim_ratios(rs, n_boot=100, seed=1)
    assert c["ratios"]["reminder"]["status"] == "unresolved"
    assert c["ratios"]["reminder"]["point"] is None
    assert any("zero correct" in x for x in c["ratios"]["reminder"]["reasons"])
    assert c["ratios"]["without"]["status"] == "resolved"


def test_claim_incomplete_cell_is_unresolved():
    rs = synthetic()
    rs[0]["tokens_incomplete"] = True  # 17-a with r1
    c = summ.claim_ratios(rs, n_boot=100, seed=1)
    for ctl in ("without", "reminder"):
        assert c["ratios"][ctl]["status"] == "unresolved"
        assert any("incomplete" in x and "17-a" in x for x in c["ratios"][ctl]["reasons"])


def test_claim_drops_blocks_with_an_infra_run_and_says_so():
    rs = synthetic()
    rs[1]["infra_error"] = True  # 17-a with r2
    c = summ.claim_ratios(rs, n_boot=100, seed=1)
    assert c["blocks_used"] == 5 and c["blocks_dropped"] == [["17-a", 2, "infra or grade error in arm with"]]


def test_claim_task_filter_and_cli(tmp_path, capsys):
    out = tmp_path / "res"
    out.mkdir()
    for r in synthetic():
        (out / f"{r['task']}__claude__{r['arm']}__r{r['rep']}.json").write_text(json.dumps(r))
    assert summ.main([str(out), "--claim", "17", "--claim-boot", "200"]) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["tasks"] == ["17-a"] and got["n_boot"] == 200 and got["seed"] == sched.PREREG_SEED


def test_bootstrap_resamples_whole_tasks():
    # One task where with is cheap, one where it is expensive: the interval must span both.
    rs = blocks("17-a", 2, {"with": [10, 10], "without": [100, 100]}, {"with": [True] * 2, "without": [True] * 2})
    rs += blocks("18-b", 2, {"with": [100, 100], "without": [10, 10]}, {"with": [True] * 2, "without": [True] * 2})
    c = summ.claim_ratios(rs, controls=("without",), n_boot=2000, seed=3)
    r = c["ratios"]["without"]
    assert r["point"] == pytest.approx(1.0)
    assert r["ci_low"] < 0.2 and r["ci_high"] > 5


# ---------------------------------------------------------------- item 10: balanced arm order

def test_each_arm_goes_first_equally_often():
    tasks = [f"{i:02d}-t" for i in range(1, 9)]
    plan = sched.schedule(tasks, ["with", "without", "reminder"], {"claude": 3}, sched.PREREG_SEED)
    # first arm of each block = the first run of that (task, rep) in the plan order
    seen = {}
    for p in plan:
        seen.setdefault((p[0], p[3]), p[2])
    from collections import Counter
    overall = Counter(seen.values())
    assert set(overall.values()) == {8}, overall
    for task in tasks:
        per_task = Counter(seen[(task, r)] for r in (1, 2, 3))
        assert set(per_task.values()) == {1}, (task, per_task)


def test_schedule_with_positions_records_block_position():
    plan = sched.schedule_with_positions(["01-a"], ["with", "without", "reminder"], {"claude": 1}, 5)
    assert [p["block_position"] for p in plan] == [1, 2, 3]
    assert [p["plan_index"] for p in plan] == [1, 2, 3]


def test_results_record_start_order_and_concurrency(tmp_path):
    tasks_dir = tmp_path / "tasks"
    make_task(tmp_path)
    s = make_skill(tmp_path)
    af = tmp_path / "agents.json"
    af.write_text(json.dumps(fake("nap")))
    out = tmp_path / "out"
    assert sched.main(["--run", "--parallel", "3", "--tasks", "99", "--arms", "with,without,reminder",
                       "--tool", "fake", "--out", str(out), "--tasks-dir", str(tasks_dir),
                       "--plugin-dir", str(s), "--agents", str(af)]) == 0
    recs = [json.loads(p.read_text()) for p in out.glob("*.json")]
    assert len(recs) == 3
    for r in recs:
        o = r["schedule"]
        assert o["seed"] == sched.PREREG_SEED and o["plan_size"] == 3 and o["parallel"] == 3
        assert o["block_position"] in (1, 2, 3) and o["plan_index"] in (1, 2, 3)
        assert 1 <= o["running_at_start"] <= 3 and o["max_running"] >= o["running_at_start"]
    assert max(r["schedule"]["max_running"] for r in recs) >= 2


def test_single_run_records_its_schedule_too(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["schedule"]["parallel"] == 1 and rec["schedule"]["running_at_start"] == 1
    assert rec["schedule"]["plan_index"] is None
