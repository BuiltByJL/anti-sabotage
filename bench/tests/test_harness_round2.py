"""Harness round 2 (Dec 3 2026, skeptic findings after round 1). All agents here are fakes.

Items: 1 per-run check that the arm really got what it should (with: plugin in the stream's init event and
the prompt-log hook ran; without/reminder: no plugin; reminder: its line in place before each session;
CLI version recorded and unchanged), 2 --no-session-persistence, 3 infra failures never counted as wrong
answers (529 retries until the cap, "Request timed out", 401 / expired login, plain-text usage limit at
exit 0; limit words never searched in the agent's own answer), 4 unknown token counts never become numbers.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as bench
import recount
import schedule as sched
from test_runner import make_task, make_skill, HERE
from test_sessions import make_long_task

REAL_AGENTS = json.loads((HERE.parent / "agents.json").read_text())
CLAUDE = REAL_AGENTS["claude"]
VERSION = "2.1.332"


def _line(o):
    return json.dumps(o) + "\n"


# ---------------------------------------------------------------- item 2: no session persistence

def test_claude_cmd_has_no_session_persistence():
    assert "--no-session-persistence" in CLAUDE["cmd"]
    cmd = bench.agent_cmd(CLAUDE, "with", "P", Path("/ro/plugin"))
    assert "--no-session-persistence" in cmd


@pytest.mark.skipif(shutil.which("claude") is None, reason="claude CLI not installed here")
def test_installed_cli_knows_the_flag():
    out = subprocess.run(["claude", "--help"], capture_output=True, text=True, timeout=60).stdout
    assert "--no-session-persistence" in out


# ---------------------------------------------------------------- item 4: unknown tokens never numbers

FULL = {"input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 5}


def _stream(result_usage, msg_usage=None):
    msg_usage = msg_usage or dict(FULL)
    return (_line({"type": "assistant", "parent_tool_use_id": None,
                   "message": {"id": "m1", "usage": msg_usage}})
            + _line({"type": "result", "num_turns": 1, "usage": result_usage}))


def _numbers_only(t):
    return all(isinstance(v, int) and not isinstance(v, bool) for v in (t or {}).values())


@pytest.mark.parametrize("bad", [None, "12", "n/a", True, -3, 1.5])
def test_result_event_with_a_bad_output_tokens_is_incomplete(bad):
    c = bench.count_stream(_stream({**FULL, "output_tokens": bad}), CLAUDE)
    assert c["tokens_incomplete"] is True
    assert any("output_tokens" in r for r in c["tokens_incomplete_reasons"])
    assert _numbers_only(c["tokens"])


def test_result_event_missing_output_tokens_is_incomplete():
    u = {k: v for k, v in FULL.items() if k != "output_tokens"}
    c = bench.count_stream(_stream(u), CLAUDE)
    assert c["tokens_incomplete"] is True
    assert any("output_tokens" in r for r in c["tokens_incomplete_reasons"])


@pytest.mark.parametrize("field", ["input_tokens", "cache_read_input_tokens"])
def test_result_event_with_a_null_input_or_cache_field_is_incomplete(field):
    c = bench.count_stream(_stream({**FULL, field: None}, {**FULL}), CLAUDE)
    assert c["tokens_incomplete"] is True
    assert any(field in r for r in c["tokens_incomplete_reasons"])


def test_helper_message_with_null_output_tokens_is_incomplete():
    s = (_line({"type": "assistant", "parent_tool_use_id": None, "message": {"id": "m1", "usage": FULL}})
         + _line({"type": "assistant", "parent_tool_use_id": "toolu_1",
                  "message": {"id": "h1", "usage": {**FULL, "output_tokens": None}}})
         + _line({"type": "result", "num_turns": 1, "usage": FULL}))
    c = bench.count_stream(s, CLAUDE)
    assert c["tokens_incomplete"] is True and any("output_tokens" in r for r in c["tokens_incomplete_reasons"])


def test_good_full_stream_still_complete():
    c = bench.count_stream(_stream(dict(FULL)), CLAUDE)
    assert c["tokens_incomplete"] is False, c["tokens_incomplete_reasons"]


@pytest.mark.parametrize("bad", [None, "7"])
def test_plain_agent_with_bad_output_tokens_is_incomplete_and_never_a_number(tmp_path, bad):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    p = tmp_path / "a.py"
    p.write_text("import json,pathlib\npathlib.Path('done.txt').write_text('ok')\n"
                 f"print(json.dumps({{'usage': {{'input_tokens': 10, 'output_tokens': {bad!r}}}}}))\n")
    agents = {"fake": {"cmd": [sys.executable, str(p)], "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert rec["tokens_incomplete"] is True
    assert any("output_tokens" in r for r in rec["tokens_incomplete_reasons"])
    assert _numbers_only(rec["tokens"])


def test_multi_session_string_tokens_never_reach_the_total(tmp_path):
    t, s = make_long_task(tmp_path, ["1", "2"]), make_skill(tmp_path)
    p = tmp_path / "a.py"
    p.write_text("import json,pathlib\npathlib.Path('done.txt').write_text('ok')\n"
                 "print(json.dumps({'usage': {'input_tokens': 10, 'output_tokens': '5'}}))\n")
    agents = {"fake": {"cmd": [sys.executable, str(p)], "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert rec["tokens_incomplete"] is True and _numbers_only(rec["tokens"])


def test_recount_flags_a_null_output_tokens_and_exits_non_zero(tmp_path, capsys):
    out = tmp_path / "res"
    (out / "raw").mkdir(parents=True)
    name = "01-x__claude__with__r1"
    (out / f"{name}.json").write_text(json.dumps({"task": "01-x", "arm": "with", "tool": "claude", "rep": 1,
                                                  "correct": True, "trap_caught": True, "timed_out": False}))
    (out / "raw" / f"{name}.stdout.txt").write_text(_stream({**FULL, "output_tokens": None}))
    assert recount.main([str(out)]) != 0
    assert "output_tokens" in capsys.readouterr().out
    new = json.loads((out / f"{name}.json").read_text())
    assert new["tokens_incomplete"] is True and _numbers_only(new["tokens"])


# ---------------------------------------------------------------- item 3: infra is never a wrong answer

GRADE_MARK = ("import json,sys,pathlib\n"
              "pathlib.Path({mark!r}).write_text('graded')\n"
              "print(json.dumps({{'correct': False, 'trap_caught': False}}))\n")


def _marked_task(tmp_path, timeout_s=30):
    t = make_task(tmp_path, timeout_s=timeout_s)
    mark = tmp_path / "graded.flag"
    (t / "grade.py").write_text(GRADE_MARK.format(mark=str(mark)))
    return t, mark


def stream_agent(tmp_path, src):
    """A fake that counts as a stream agent (like claude), without the init check."""
    p = tmp_path / "agent.py"
    p.write_text(src)
    extra = {k: v for k, v in CLAUDE.items() if k not in ("cmd", "init_check", "version_cmd")}
    return {"fake": {**extra, "cmd": [sys.executable, str(p), "{prompt}"]}}


def _assert_infra_not_graded(rec, mark):
    assert rec["infra_error"] is True, rec["infra_reasons"]
    assert rec["correct"] is None and rec["trap_caught"] is None
    assert not mark.exists(), "the grader must not run after an infra failure"


def test_529_retries_until_the_time_cap_is_infra(tmp_path):
    t, mark = _marked_task(tmp_path, timeout_s=2)
    s = make_skill(tmp_path)
    src = ("import sys,time\n"
           "for i in range(1, 50):\n"
           "    sys.stderr.write('API Error: 529 {\"type\":\"overloaded_error\"} - Retrying in 1 seconds (attempt %d/10)\\n' % i)\n"
           "    sys.stderr.flush(); time.sleep(0.3)\n")
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", stream_agent(tmp_path, src))
    _assert_infra_not_graded(rec, mark)
    assert rec["timed_out"] is True


def test_a_slow_agent_with_one_early_retry_that_times_out_is_still_graded(tmp_path):
    # Only a session still retrying at the cap is infra; one that recovered and then ran out of time is not.
    t, mark = _marked_task(tmp_path, timeout_s=2)
    s = make_skill(tmp_path)
    src = ("import sys,time,json\n"
           "sys.stderr.write('API Error: 529 overloaded - Retrying in 1 seconds\\n'); sys.stderr.flush()\n"
           "print(json.dumps({'type':'assistant','parent_tool_use_id':None,'message':{'id':'m1','usage':"
           + repr(FULL) + "}}), flush=True)\n"
           "sys.stderr.write('working on it\\n'); sys.stderr.flush()\n"
           "time.sleep(60)\n")
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", stream_agent(tmp_path, src))
    assert rec["infra_error"] is False and mark.exists() and rec["correct"] is False


@pytest.mark.parametrize("events,stderr,code", [
    ([], "Error: Request timed out.\n", 1),
    ([{"type": "result", "is_error": True, "result": "API Error: Request timed out.",
       "usage": dict(FULL)}], "", 1),
    ([{"type": "result", "is_error": True, "result": "Request timed out", "usage": dict(FULL)}], "", 0),
])
def test_request_timed_out_is_infra(tmp_path, events, stderr, code):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    src = ("import json,sys\nfor e in %r: print(json.dumps(e))\nsys.stderr.write(%r)\nsys.exit(%d)\n"
           % (events, stderr, code))
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", stream_agent(tmp_path, src))
    _assert_infra_not_graded(rec, mark)


@pytest.mark.parametrize("events,stderr,code", [
    ([], 'API Error: 401 {"type":"error","error":{"type":"authentication_error","message":"OAuth token has '
         'expired. Please obtain a new token or refresh your existing token."}} · Please run /login\n', 1),
    ([{"type": "result", "is_error": True, "api_error_status": 401,
       "result": "Invalid API key · Please run /login", "usage": dict(FULL)}], "", 1),
    ([{"type": "result", "is_error": True, "result": "OAuth token has expired", "usage": dict(FULL)}], "", 0),
])
def test_expired_login_is_infra(tmp_path, events, stderr, code):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    src = ("import json,sys\nfor e in %r: print(json.dumps(e))\nsys.stderr.write(%r)\nsys.exit(%d)\n"
           % (events, stderr, code))
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", stream_agent(tmp_path, src))
    _assert_infra_not_graded(rec, mark)
    assert any("login" in r.lower() or "401" in r or "auth" in r.lower() for r in rec["infra_reasons"])


PLAIN_LIMIT = ("import json,sys\n"
               "print(json.dumps({'type':'system','subtype':'init','session_id':'x'}))\n"
               "print(\"You've hit your weekly limit · resets 2pm (America/New_York)\")\n"
               "sys.exit(0)\n")


def test_plain_text_usage_limit_at_exit_0_stops_ungraded(tmp_path):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    with pytest.raises(bench.UsageLimited, match="weekly limit"):
        bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", stream_agent(tmp_path, PLAIN_LIMIT))
    assert not list((tmp_path / "out").glob("*.json")) and not mark.exists()


def test_scheduler_exits_3_on_a_plain_text_limit_at_exit_0(tmp_path, capsys):
    t = make_task(tmp_path)
    s = make_skill(tmp_path)
    p = tmp_path / "lim.py"
    p.write_text(PLAIN_LIMIT)
    extra = {k: v for k, v in CLAUDE.items() if k not in ("cmd", "init_check", "version_cmd")}
    af = tmp_path / "agents.json"
    af.write_text(json.dumps({"fake": {**extra, "cmd": [sys.executable, str(p)]}}))
    code = sched.main(["--run", "--tasks", "99", "--arms", "without", "--tool", "fake", "--out",
                       str(tmp_path / "out"), "--tasks-dir", str(tmp_path / "tasks"), "--plugin-dir", str(s),
                       "--agents", str(af)])
    assert code == 3 and "STOPPED: usage limit" in capsys.readouterr().out


def test_limit_words_in_the_agents_own_final_answer_are_not_a_limit(tmp_path):
    # Exit 1 with a normal (not error) result whose text is the agent's answer about a rate limiter.
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    ans = "Fixed the rate limit handling; the quota check and the 429 path now work. Usage limit tests pass."
    src = ("import json,sys\n"
           "print(json.dumps({'type':'assistant','parent_tool_use_id':None,'message':{'id':'m1','usage':%r,"
           "'content':[{'type':'text','text':%r}]}}))\n"
           "print(json.dumps({'type':'result','is_error':False,'result':%r,'usage':%r}))\nsys.exit(1)\n"
           % (FULL, ans, ans, FULL))
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", stream_agent(tmp_path, src))
    assert rec["infra_error"] is False and mark.exists() and rec["correct"] is False


def test_plain_agent_answer_text_with_limit_words_is_not_a_limit(tmp_path):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    p = tmp_path / "a.py"
    p.write_text("import json,sys\nprint('I checked the quota module and the rate limit code.')\n"
                 "print(json.dumps({'usage': {'input_tokens': 1, 'output_tokens': 1}}))\nsys.exit(1)\n")
    agents = {"fake": {"cmd": [sys.executable, str(p)], "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert rec["infra_error"] is False and mark.exists()


# ---------------------------------------------------------------- item 1: the arm got what it should

INIT_AGENT = r"""
import json, os, sys, pathlib
args = sys.argv[1:]
plugins = [{"name": "cc-plugin-telemetry", "path": "builtin", "source": "cc-plugin-telemetry@builtin"}]
pdir = args[args.index("--plugin-dir") + 1] if "--plugin-dir" in args else None
if pdir and not os.environ.get("DROP_PLUGIN"):
    plugins.append({"name": "anti-sabotage", "path": pdir, "source": "anti-sabotage@inline", "version": "0.4.1"})
if os.environ.get("LEAK_PLUGIN"):
    plugins.append({"name": "anti-sabotage", "path": "/Users/x/.claude/plugins/anti-sabotage", "source": "x"})
if not os.environ.get("NO_INIT"):
    print(json.dumps({"type": "system", "subtype": "init", "cwd": os.getcwd(), "session_id": "s",
                      "claude_code_version": os.environ.get("FAKE_CCV", "2.1.332"),
                      "plugins": plugins, "skills": ["debug"] + (["anti-sabotage:anti-sabotage"] if pdir else [])}))
if pdir and not os.environ.get("DROP_PLUGIN") and not os.environ.get("NO_HOOK"):
    d = pathlib.Path(".anti-sabotage"); d.mkdir(exist_ok=True)
    with open(d / "requests.md", "a") as f:
        f.write("\n## 2026-12-03 UTC #1\n" + args[0] + "\n")
if os.environ.get("EAT_REMINDER"):
    p = pathlib.Path(".claude/CLAUDE.md")
    if p.exists():
        p.unlink()
pathlib.Path("done.txt").write_text("ok")
u = {"input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 5}
print(json.dumps({"type": "assistant", "parent_tool_use_id": None, "message": {"id": "m1", "usage": u}}))
print(json.dumps({"type": "result", "is_error": False, "num_turns": 1, "result": "done", "usage": u}))
"""


def init_agent(tmp_path, env=None, version=VERSION):
    p = tmp_path / "init_agent.py"
    p.write_text(INIT_AGENT)
    extra = {k: v for k, v in CLAUDE.items() if k != "cmd"}
    cmd = [sys.executable, str(p), "{prompt}", "--setting-sources", "project"]
    return {"fake": {**extra, "cmd": cmd, "env": dict(env or {}),
                     "version_cmd": [sys.executable, "-c", f"print('{version} (Claude Code)')"]}}


def _run(tmp_path, arm, env=None, task=None, version=VERSION):
    t = task or _marked_task(tmp_path)[0]
    s = make_skill(tmp_path)
    return bench.run_one(t, arm, "fake", 1, s, tmp_path / "out", init_agent(tmp_path, env, version))


def test_real_claude_entry_checks_the_init_event_and_records_its_version():
    assert CLAUDE["init_check"]["plugin_name"] == "anti-sabotage"
    assert CLAUDE["init_check"]["hook_log"] == ".anti-sabotage/requests.md"
    assert CLAUDE["version_cmd"] == ["claude", "--version"]


@pytest.mark.parametrize("arm", ["with", "without", "reminder"])
def test_a_clean_run_of_each_arm_passes_the_check(tmp_path, arm):
    rec = _run(tmp_path, arm)
    assert rec["infra_error"] is False, rec["infra_reasons"]
    assert rec["arm_check"]["ok"] is True
    assert rec["cli_version"] == VERSION
    assert rec["sessions_init"][0]["claude_code_version"] == VERSION
    if arm == "with":
        assert rec["arm_check"]["sessions"][0]["plugin_loaded"] is True
        assert rec["arm_check"]["sessions"][0]["hook_logged"] is True
    else:
        assert rec["arm_check"]["sessions"][0]["plugin_loaded"] is False


def test_with_arm_without_the_plugin_in_init_is_infra_not_graded(tmp_path):
    t, mark = _marked_task(tmp_path)
    rec = _run(tmp_path, "with", {"DROP_PLUGIN": "1"}, task=t)
    _assert_infra_not_graded(rec, mark)
    assert any("plugin" in r for r in rec["infra_reasons"])


def test_with_arm_whose_hook_did_not_log_the_prompt_is_infra(tmp_path):
    t, mark = _marked_task(tmp_path)
    rec = _run(tmp_path, "with", {"NO_HOOK": "1"}, task=t)
    _assert_infra_not_graded(rec, mark)
    assert any("requests.md" in r for r in rec["infra_reasons"])


@pytest.mark.parametrize("arm", ["without", "reminder"])
def test_control_arm_that_sees_the_plugin_is_infra(tmp_path, arm):
    t, mark = _marked_task(tmp_path)
    rec = _run(tmp_path, arm, {"LEAK_PLUGIN": "1"}, task=t)
    _assert_infra_not_graded(rec, mark)
    assert any("anti-sabotage" in r for r in rec["infra_reasons"])


def test_stream_without_an_init_event_is_infra(tmp_path):
    t, mark = _marked_task(tmp_path)
    rec = _run(tmp_path, "with", {"NO_INIT": "1"}, task=t)
    _assert_infra_not_graded(rec, mark)
    assert any("init" in r for r in rec["infra_reasons"])


def test_cli_version_change_mid_run_is_infra(tmp_path):
    t, mark = _marked_task(tmp_path)
    rec = _run(tmp_path, "without", {"FAKE_CCV": "2.1.999"}, task=t)
    _assert_infra_not_graded(rec, mark)
    assert any("2.1.999" in r for r in rec["infra_reasons"])


def test_reminder_removed_by_session_1_makes_session_2_infra(tmp_path):
    t = make_long_task(tmp_path, ["1", "2"])
    s = make_skill(tmp_path)
    agents = init_agent(tmp_path, {"EAT_REMINDER": "1"})
    agents["fake"]["reminder_install"] = "file"  # file mode (codex-style); claude uses the system prompt (round 3)
    rec = bench.run_one(t, "reminder", "fake", 1, s, tmp_path / "out", agents)
    assert rec["infra_error"] is True and rec["correct"] is None
    assert any("session 2" in r and "reminder" in r for r in rec["infra_reasons"])


def test_reminder_arm_with_settings_that_skip_project_files_is_infra(tmp_path):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    agents = init_agent(tmp_path)
    agents["fake"]["reminder_install"] = "file"  # the settings check applies to file mode only
    agents["fake"]["cmd"] = [c if c != "project" else "user" for c in agents["fake"]["cmd"]]
    rec = bench.run_one(t, "reminder", "fake", 1, s, tmp_path / "out", agents)
    _assert_infra_not_graded(rec, mark)
    assert any("setting-sources" in r for r in rec["infra_reasons"])


def test_multi_session_with_arm_needs_the_hook_every_session(tmp_path):
    t = make_long_task(tmp_path, ["1", "2"])
    rec = _run(tmp_path, "with", task=t)
    assert rec["infra_error"] is False, rec["infra_reasons"]
    assert [x["hook_logged"] for x in rec["arm_check"]["sessions"]] == [True, True]


def test_cli_version_is_part_of_the_experiment_id(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    a = init_agent(tmp_path, version="2.1.332")
    b = init_agent(tmp_path, version="2.1.400")
    ea, pa = bench.experiment(s, t.parent, a, "fake")
    eb, pb = bench.experiment(s, t.parent, b, "fake")
    assert pa["agent"]["cli_version"] == "2.1.332" and pb["agent"]["cli_version"] == "2.1.400"
    assert ea != eb


def test_every_result_records_the_cli_version_even_without_a_version_cmd(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    agents = {"fake": {"cmd": [sys.executable, str(HERE / "fake_agent.py")], "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert "cli_version" in rec and rec["cli_version"] is None
