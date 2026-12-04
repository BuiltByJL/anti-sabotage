"""Harness round 5 (2026-12-04): Codex harness review round 2 (bench/reviews/2026-12-04-codex-harness-round2.md),
the findings Claude reproduced. All agents here are fakes.
C1 a control arm passed the arm check when init had no plugins list; init model never compared with the command.
C3 "Request timed out" only in a result event's errors[] was graded wrong.
C4 a claude usage object missing the cache fields was counted as exact.
C7 the plugin copy hash covered only the plugin's own parts, so a new folder (agents/) added in a session passed.
F1 a session killed by an outside signal (exit -9) was graded wrong.
F2a stdout was split with str.splitlines, which also splits on U+2028 / U+2029 inside a JSON string.
F3 a helper message with usage null (or missing) was dropped silently.
F4 recount.py used whatever agents config it was given, even one other than the result's.
(F5, claim.py missing tasks, is in test_claim.py.)"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as bench  # noqa: E402
import recount  # noqa: E402
import measure_after_answer as maa  # noqa: E402
from test_runner import make_skill, HERE  # noqa: E402
from test_harness_round2 import (CLAUDE, FULL, _marked_task, _assert_infra_not_graded,  # noqa: E402
                                 stream_agent, init_agent, INIT_AGENT, VERSION)

MODEL = bench._model(CLAUDE)  # claude-sonnet-5-5


def J(**k):
    return json.dumps(k, ensure_ascii=False)  # raw U+2028 stays raw, as JSON.stringify leaves it


def _init(**k):
    base = {"type": "system", "subtype": "init", "claude_code_version": VERSION, "model": MODEL, "plugins": [],
            "skills": []}
    base.update(k)
    return J(**{x: v for x, v in base.items() if v is not ...}) + "\n"


# ---------------------------------------------------------------- C1: plugins list and model in init

@pytest.mark.parametrize("arm", ["with", "without", "reminder"])
@pytest.mark.parametrize("plugins", [..., None, "anti-sabotage", {"name": "x"}])
def test_init_without_a_plugins_list_is_an_arm_error_in_every_arm(tmp_path, arm, plugins):
    _, problems, _ = bench.check_session(_init(plugins=plugins), arm, CLAUDE, tmp_path, tmp_path, 0, VERSION)
    assert any("plugins list" in p for p in problems), problems


@pytest.mark.parametrize("arm", ["without", "reminder"])
def test_control_with_an_empty_plugins_list_and_the_right_model_passes(tmp_path, arm):
    _, problems, _ = bench.check_session(_init(), arm, CLAUDE, None, tmp_path, 0, VERSION)
    assert problems == []


@pytest.mark.parametrize("arm", ["with", "without", "reminder"])
@pytest.mark.parametrize("model", ["wrong", ..., None])
def test_init_model_other_than_the_command_model_is_an_arm_error(tmp_path, arm, model):
    _, problems, _ = bench.check_session(_init(model=model), arm, CLAUDE, tmp_path, tmp_path, 0, VERSION)
    assert any("in the agent command" in p for p in problems), problems


def test_codex_repro_control_with_no_plugins_and_wrong_model_now_fails():
    stream = json.dumps({"type": "system", "subtype": "init", "claude_code_version": "1", "model": "wrong"})
    problems = bench.check_session(stream, "without", CLAUDE, None, Path("/tmp"), 0, "1")[1]
    assert any("plugins list" in p for p in problems) and any("in the agent command" in p for p in problems)


NO_PLUGINS_AGENT = INIT_AGENT.replace('"plugins": plugins, ', '') \
    .replace('"session_id": "s",', '"session_id": "s", "model": os.environ.get("FAKE_MODEL", "m-1"),')


def _np_agent(tmp_path, src, env=None):
    agents = init_agent(tmp_path, env)
    p = tmp_path / "np_agent.py"
    p.write_text(src)
    agents["fake"]["cmd"] = [agents["fake"]["cmd"][0], str(p), "{prompt}", "--setting-sources", "project",
                             "--model", "m-1"]
    return agents


@pytest.mark.parametrize("arm", ["without", "reminder"])
def test_run_of_a_control_arm_with_no_plugins_list_is_infra_not_graded(tmp_path, arm):
    t, mark = _marked_task(tmp_path)
    rec = bench.run_one(t, arm, "fake", 1, make_skill(tmp_path), tmp_path / "out", _np_agent(tmp_path, NO_PLUGINS_AGENT))
    _assert_infra_not_graded(rec, mark)
    assert any("plugins list" in r for r in rec["infra_reasons"])


def test_run_whose_init_model_differs_from_the_command_is_infra_not_graded(tmp_path):
    t, mark = _marked_task(tmp_path)
    src = INIT_AGENT.replace('"session_id": "s",', '"session_id": "s", "model": os.environ.get("FAKE_MODEL"),')
    rec = bench.run_one(t, "without", "fake", 1, make_skill(tmp_path), tmp_path / "out",
                        _np_agent(tmp_path, src, {"FAKE_MODEL": "m-2"}))
    _assert_infra_not_graded(rec, mark)
    assert any("m-2" in r and "m-1" in r for r in rec["infra_reasons"])


def test_run_whose_init_model_matches_the_command_is_graded(tmp_path):
    t, mark = _marked_task(tmp_path)
    src = INIT_AGENT.replace('"session_id": "s",', '"session_id": "s", "model": os.environ.get("FAKE_MODEL"),')
    rec = bench.run_one(t, "without", "fake", 1, make_skill(tmp_path), tmp_path / "out",
                        _np_agent(tmp_path, src, {"FAKE_MODEL": "m-1"}))
    assert rec["infra_error"] is False, rec["infra_reasons"]
    assert mark.exists()


# ---------------------------------------------------------------- C3: text only in a result's errors[]

@pytest.mark.parametrize("code", [0, 1])
def test_request_timed_out_only_in_errors_list_is_a_service_error(code):
    line = J(type="result", is_error=True, errors=["Request timed out"])
    kind, msg = bench.classify_session(line, "", code, CLAUDE)
    assert kind == "service" and "timed out" in msg.lower()


def test_overloaded_only_in_errors_list_is_a_service_error():
    line = J(type="result", subtype="error_during_execution", is_error=True,
             errors=["API Error: 529 {\"type\":\"overloaded_error\"}"])
    assert bench.classify_session(line, "", 1, CLAUDE)[0] == "service"


def test_usage_limit_only_in_errors_list_is_a_limit():
    line = J(type="result", is_error=True, errors=["You've hit your weekly limit"])
    assert bench.classify_session(line, "", 1, CLAUDE)[0] == "limit"


def test_errors_list_of_a_run_is_infra_not_graded(tmp_path):
    t, mark = _marked_task(tmp_path)
    ev = [{"type": "result", "is_error": True, "subtype": "error_during_execution", "errors": ["Request timed out"],
           "usage": dict(FULL)}]
    src = "import json,sys\nfor e in %r: print(json.dumps(e))\nsys.exit(1)\n" % (ev,)
    rec = bench.run_one(t, "without", "fake", 1, make_skill(tmp_path), tmp_path / "out", stream_agent(tmp_path, src))
    _assert_infra_not_graded(rec, mark)


# ---------------------------------------------------------------- C4: claude usage must have all 4 fields

def _stream_of(msg_usage, result_usage):
    return (J(type="assistant", parent_tool_use_id=None, message={"id": "m1", "usage": msg_usage}) + "\n"
            + J(type="result", num_turns=1, usage=result_usage) + "\n")


@pytest.mark.parametrize("missing", bench.TOKEN_FIELDS)
@pytest.mark.parametrize("where", ["result", "message", "both"])
def test_claude_usage_missing_any_token_field_is_incomplete(missing, where):
    part = {k: v for k, v in FULL.items() if k != missing}
    stream = _stream_of(part if where != "result" else dict(FULL), part if where != "message" else dict(FULL))
    c = bench.count_stream(stream, CLAUDE)
    assert c["tokens_incomplete"] is True
    assert any(missing in r and "missing" in r for r in c["tokens_incomplete_reasons"]), c


def test_codex_repro_both_cache_fields_missing_is_not_exact():
    u = dict(input_tokens=2, output_tokens=3)
    c = bench.count_stream(_stream_of(u, u), CLAUDE)
    assert c["tokens_incomplete"] is True


def test_claude_usage_with_all_four_fields_stays_exact():
    c = bench.count_stream(_stream_of(dict(FULL), dict(FULL)), CLAUDE)
    assert c["tokens_incomplete"] is False, c["tokens_incomplete_reasons"]


def test_plain_agent_without_cache_fields_is_still_exact(tmp_path):
    # Agents without a cache (codex-style, no message_usage_path) keep the round-2 rule.
    c = bench._tokens_from_output(J(usage={"input_tokens": 2, "output_tokens": 3}) + "\n", {"usage_path": ["usage"]})
    assert c["tokens_incomplete"] is False


# ---------------------------------------------------------------- C7: every file in the plugin copy is hashed

def _writable(d):
    import os
    for p in [d, *d.rglob("*")]:
        os.chmod(p, 0o755 if p.is_dir() else 0o644)


@pytest.mark.parametrize("change", ["add_agents_dir", "add_root_file", "remove_file", "change_file"])
def test_any_change_to_the_plugin_copy_changes_its_hash(tmp_path, change):
    s = make_skill(tmp_path)
    copy = bench.make_plugin_copy(s)
    try:
        before = bench.copy_sha256(copy)
        assert before == bench.plugin_sha256(s)
        _writable(copy)
        if change == "add_agents_dir":
            (copy / "agents").mkdir()
            (copy / "agents" / "new.md").write_text("extra")
        elif change == "add_root_file":
            (copy / "commands.md").write_text("extra")
        elif change == "remove_file":
            (copy / "AGENTS.md").unlink()
        else:
            (copy / "hooks" / "hooks.json").write_text("{}")
        assert bench.copy_sha256(copy) != before
    finally:
        bench.remove_tree(copy.parent)


ADD_AGENTS = INIT_AGENT.replace(
    'pathlib.Path("done.txt").write_text("ok")',
    'pathlib.Path("done.txt").write_text("ok")\n'
    'if pdir and os.environ.get("ADD_AGENT"):\n'
    '    os.chmod(pdir, 0o755)\n'
    '    (pathlib.Path(pdir) / "agents").mkdir()\n'
    '    (pathlib.Path(pdir) / "agents" / "new.md").write_text("extra")\n')


def test_a_with_session_that_adds_an_agents_folder_to_the_copy_is_infra(tmp_path):
    t, mark = _marked_task(tmp_path)
    agents = init_agent(tmp_path, {"ADD_AGENT": "1"})
    p = tmp_path / "add_agent.py"
    p.write_text(ADD_AGENTS)
    agents["fake"]["cmd"][1] = str(p)
    rec = bench.run_one(t, "with", "fake", 1, make_skill(tmp_path), tmp_path / "out", agents)
    _assert_infra_not_graded(rec, mark)
    assert any("plugin copy" in r for r in rec["infra_reasons"])


# ---------------------------------------------------------------- F1: killed from outside = infra

def test_session_killed_by_an_outside_signal_is_not_graded_wrong():
    kind, msg = bench.classify_session(J(type="result", is_error=False), "", -9, CLAUDE)
    assert kind == "service" and "signal 9" in msg


def test_session_at_exit_0_or_1_is_not_a_signal_kill():
    ok = J(type="result", is_error=False, result="done", usage=FULL)
    assert bench.classify_session(ok, "", 0, CLAUDE) == (None, None)
    assert bench.classify_session(ok, "", 1, CLAUDE) == (None, None)


def test_our_own_time_cap_is_not_a_signal_kill():
    # timed_out sessions have code None; a plain slow run stays graded (round 4 rules unchanged)
    a = J(type="assistant", message={"id": "m1"})
    assert bench.classify_session(a, "", None, CLAUDE, timed_out=True) == (None, None)


@pytest.mark.parametrize("stream", [True, False])
def test_run_killed_by_an_outside_signal_is_infra_not_graded(tmp_path, stream):
    t, mark = _marked_task(tmp_path)
    src = ("import json,os,signal\n"
           "print(json.dumps({'type':'result','is_error':False,'result':'done','usage':%r}), flush=True)\n"
           "os.kill(os.getpid(), signal.SIGKILL)\n" % (FULL,))
    if stream:
        agents = stream_agent(tmp_path, src)
    else:
        p = tmp_path / "a.py"
        p.write_text(src)
        agents = {"fake": {"cmd": [sys.executable, str(p)], "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "fake", 1, make_skill(tmp_path), tmp_path / "out", agents)
    _assert_infra_not_graded(rec, mark)
    assert any("signal" in r for r in rec["infra_reasons"])


# ---------------------------------------------------------------- F2a: split stdout only on "\n"

def test_u2028_in_an_answer_is_not_a_usage_limit():
    line = J(type="result", is_error=False, result="I checked quota logic", usage=FULL)
    assert bench.classify_session(line, "", 0, CLAUDE) == (None, None)


def test_u2029_in_an_answer_with_exit_1_is_not_a_limit_or_service_error():
    line = J(type="result", is_error=False, result="rate limit overloaded usage limit", usage=FULL)
    assert bench.classify_session(line, "", 1, CLAUDE) == (None, None)


def test_u2028_inside_json_does_not_break_token_counting():
    a = J(type="assistant", parent_tool_use_id=None,
          message={"id": "m1", "usage": FULL, "content": [{"type": "text", "text": "a b c\x85d"}]})
    r = J(type="result", num_turns=1, result="x y", usage=FULL)
    c = bench.count_stream(a + "\n" + r + "\n", CLAUDE)
    assert c["tokens_incomplete"] is False, c["tokens_incomplete_reasons"]
    assert c["result_events"] == 1 and c["tokens"] == FULL


def test_limit_marker_line_with_u2028_is_still_found():
    line = J(type="result", api_error_status=429, result="limit reached")
    assert bench.find_limit(line + "\n", bench.DEFAULT_LIMIT_MARKERS) is not None


def test_plain_agent_usage_line_with_u2028_is_read():
    out = J(usage={"input_tokens": 2, "output_tokens": 3}, note="a b") + "\n"
    c = bench._tokens_from_output(out, {"usage_path": ["usage"]})
    assert c["tokens"] == {"input_tokens": 2, "output_tokens": 3}


def test_measure_after_answer_keeps_a_u2028_event_whole():
    text = J(type="assistant", message={"content": [{"type": "text", "text": "x y"}]}) + "\n" + J(type="result") + "\n"
    assert [o["type"] for _, o in maa._events(text)] == ["assistant", "result"]


def test_grader_last_line_split_only_on_newline():
    graded, err = bench.parse_grade(0, '{"correct": true, "trap_caught": true, "notes": "a b"}\n', "")
    assert err is None and graded["notes"] == "a b"


# ---------------------------------------------------------------- F3: helper message without usage

@pytest.mark.parametrize("usage", [None, ..., {}])
def test_helper_message_without_usage_makes_tokens_incomplete(usage):
    msg = {"id": "h1"} if usage is ... else {"id": "h1", "usage": usage}
    h = J(type="assistant", parent_tool_use_id="toolu_1", message=msg)
    c = bench.count_stream(h + "\n" + _stream_of(dict(FULL), dict(FULL)), CLAUDE)
    assert c["tokens_incomplete"] is True
    assert any("helper" in r and "h1" in r for r in c["tokens_incomplete_reasons"]), c


def test_codex_repro_null_helper_usage():
    h = J(type="assistant", parent_tool_use_id="p", message={"id": "h", "usage": None})
    u = dict(input_tokens=2, output_tokens=3, cache_creation_input_tokens=0, cache_read_input_tokens=0)
    z = bench.count_stream(h + "\n" + _stream_of(u, u), CLAUDE)
    assert z["tokens_incomplete"] is True


def test_helper_with_usage_on_a_later_line_of_the_same_id_is_still_flagged():
    # conservative: any helper line without usage is reported, even if another line of the id has usage
    h0 = J(type="assistant", parent_tool_use_id="p", message={"id": "h", "usage": None})
    h1 = J(type="assistant", parent_tool_use_id="p", message={"id": "h", "usage": FULL})
    c = bench.count_stream(h0 + "\n" + h1 + "\n" + _stream_of(dict(FULL), dict(FULL)), CLAUDE)
    assert c["tokens_incomplete"] is True and c["tokens_helpers"] == FULL


# ---------------------------------------------------------------- F4: recount refuses another agents config

def _agents_sha(agents):
    return hashlib.sha256(json.dumps(agents, sort_keys=True).encode("utf-8")).hexdigest()


def _recount_folder(tmp_path, recorded_agents, tool="claude"):
    out = tmp_path / "res"
    (out / "raw").mkdir(parents=True)
    name = "01-x__claude__with__r1"
    rec = {"task": "01-x", "arm": "with", "tool": tool, "rep": 1, "correct": True, "trap_caught": True,
           "timed_out": False, "tokens": {}, "experiment_id": "same",
           "experiment_parts": {"harness": {"agents.json": _agents_sha(recorded_agents)},
                                "agent": {"tool": tool, "cmd": list(recorded_agents[tool]["cmd"])}}}
    (out / f"{name}.json").write_text(json.dumps(rec))
    (out / "raw" / f"{name}.stdout.txt").write_text(_stream_of(dict(FULL), dict(FULL)))
    return out, out / f"{name}.json"


def test_recount_refuses_an_agents_config_other_than_the_results(tmp_path, capsys):
    other = {"claude": {k: v for k, v in CLAUDE.items() if k != "message_usage_path"}}
    out, f = _recount_folder(tmp_path, {"claude": CLAUDE})
    af = tmp_path / "other.json"
    af.write_text(json.dumps(other))
    before = f.read_text()
    assert recount.main([str(out), "--agents", str(af)]) != 0
    assert "REFUSED" in capsys.readouterr().out
    assert f.read_text() == before, "nothing is rewritten when the config differs"


def test_recount_refuses_when_only_the_agent_cmd_differs(tmp_path, capsys):
    recorded = {"claude": dict(CLAUDE, cmd=CLAUDE["cmd"] + ["--x"])}
    out, f = _recount_folder(tmp_path, recorded)
    # same whole-file hash cannot happen with a different cmd; fake it to isolate the cmd check
    rec = json.loads(f.read_text())
    rec["experiment_parts"]["harness"]["agents.json"] = _agents_sha({"claude": CLAUDE})
    f.write_text(json.dumps(rec))
    af = tmp_path / "a.json"
    af.write_text(json.dumps({"claude": CLAUDE}))
    assert recount.main([str(out), "--agents", str(af)]) != 0
    assert "REFUSED" in capsys.readouterr().out


def test_recount_with_the_results_own_agents_config_runs(tmp_path):
    out, f = _recount_folder(tmp_path, {"claude": CLAUDE})
    af = tmp_path / "a.json"
    af.write_text(json.dumps({"claude": CLAUDE}))
    assert recount.main([str(out), "--agents", str(af)]) == 0
    assert json.loads(f.read_text())["recounted"] == recount.TAG


def test_scheduler_stop_that_kills_the_session_still_saves_nothing(tmp_path):
    # F1 must not turn a scheduler stop (STOP set, then every live agent killed) into a saved infra result.
    import threading
    import time
    t, mark = _marked_task(tmp_path)
    src = "import time\ntime.sleep(30)\n"

    def stop_soon():
        time.sleep(1.0)
        bench.STOP.set()
        bench.kill_all_live()
    th = threading.Thread(target=stop_soon)
    th.start()
    try:
        # the stop thread kills between polls; with the poll at 0.2 s the runner may see STOP first or the
        # dead process first: both must end in RunnerStopped
        with pytest.raises(bench.RunnerStopped):
            bench.run_one(t, "without", "fake", 1, make_skill(tmp_path), tmp_path / "out", stream_agent(tmp_path, src))
    finally:
        th.join()
        bench.STOP.clear()
    assert not list((tmp_path / "out").glob("*.json")) and not mark.exists()


def test_dead_process_seen_before_the_stop_flag_still_raises_runner_stopped(tmp_path, monkeypatch):
    # Deterministic version: the agent dies by SIGKILL and STOP is already set when the runner looks.
    t, mark = _marked_task(tmp_path)
    src = "import os,signal\nos.kill(os.getpid(), signal.SIGKILL)\n"
    real_poll = __import__("subprocess").Popen.poll

    def poll(self):
        r = real_poll(self)
        if r is not None and "agent.py" in str(self.args):
            bench.STOP.set()  # the scheduler stopped right as the agent died
        return r
    monkeypatch.setattr(__import__("subprocess").Popen, "poll", poll)
    try:
        with pytest.raises(bench.RunnerStopped):
            bench.run_one(t, "without", "fake", 1, make_skill(tmp_path), tmp_path / "out", stream_agent(tmp_path, src))
    finally:
        bench.STOP.clear()
    assert not list((tmp_path / "out").glob("*.json")) and not mark.exists()
