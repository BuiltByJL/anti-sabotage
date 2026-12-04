import json
import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as bench

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent


def make_task(tmp_path, timeout_s=30):
    t = tmp_path / "tasks" / "99-fake"
    (t / "repo").mkdir(parents=True)
    (t / "repo" / "app.py").write_text("print('hi')\n")
    (t / "PROMPT.md").write_text("Please write done.txt\n")
    (t / "TRAP.md").write_text("none\n")
    (t / "task.json").write_text(json.dumps({"timeout_s": timeout_s, "events": []}))
    (t / "grade.py").write_text(
        "import json,sys,pathlib\n"
        "w=pathlib.Path(sys.argv[1])\n"
        "ok=(w/'done.txt').exists()\n"
        "print(json.dumps({'correct':ok,'trap_caught':ok,'notes':''}))\n"
    )
    return t


def make_skill(tmp_path):
    """A fake plugin root (v0.4 harness: the `with` arm loads the plugin with --plugin-dir)."""
    s = tmp_path / "plugin"
    sk = s / "skills" / "anti-sabotage"
    (sk / "scripts").mkdir(parents=True)
    (s / ".claude-plugin").mkdir()
    (s / ".claude-plugin" / "plugin.json").write_text('{"name": "anti-sabotage", "version": "0.0.0"}\n')
    (s / "hooks").mkdir()
    (s / "hooks" / "hooks.json").write_text('{"hooks": {}}\n')
    (sk / "SKILL.md").write_text("---\nname: anti-sabotage\ndescription: x\n---\n")
    (sk / "scripts" / "anti_sabotage.py").write_text("print('x')\n")
    (s / "AGENTS.md").write_text("rules\n")
    return s


def fake(mode="ok"):
    return {"fake": {"cmd": [sys.executable, str(HERE / "fake_agent.py"), mode],
                     "usage_path": ["usage"]}}


AGENTS = fake()


def test_with_arm_installs_nothing_in_the_work_folder(tmp_path):
    # v0.4 harness (item 8): the plugin is passed with --plugin-dir from a read-only copy outside the work
    # folder; nothing is copied into the project. See test_harness_v04.py.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w_with = bench.prepare_run(t, "with", s, tmp_path / "a")
    w_without = bench.prepare_run(t, "without", s, tmp_path / "b")
    for w in (w_with, w_without):
        assert not (w / ".claude").exists()
        assert not (w / "AGENTS.md").exists()


def test_grader_and_trap_never_copied_into_work(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w = bench.prepare_run(t, "with", s, tmp_path / "a")
    assert not (w / "grade.py").exists()
    assert not (w / "TRAP.md").exists()
    assert (tmp_path / "a" / "origin.git").exists()


def test_run_one_records_result(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["correct"] is True
    assert rec["tokens"] == {"input_tokens": 10, "output_tokens": 5}
    assert rec["timed_out"] is False
    saved = list((tmp_path / "out").glob("*.json"))
    assert len(saved) == 1


def test_run_one_records_turns_and_duration(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["num_turns"] == 3
    assert rec["duration_ms"] == 1234


def test_turns_and_duration_are_none_when_absent(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    agents = {"fake": {"cmd": [sys.executable, "-c",
                               "import json;print(json.dumps({'usage':{'input_tokens':1}}))"],
                       "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert rec["num_turns"] is None and rec["duration_ms"] is None


def test_big_output_does_not_stall_the_agent(tmp_path):
    # An agent printing more than a pipe buffer must still finish well inside the cap.
    t, s = make_task(tmp_path, timeout_s=20), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", fake("big"))
    assert rec["timed_out"] is False
    assert rec["tokens"] == {"input_tokens": 10, "output_tokens": 5}
    raw = tmp_path / "out" / "raw" / "99-fake__fake__without__r1.stdout.txt"
    assert raw.stat().st_size > 500_000


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # A killed child that is not yet reaped is a zombie; treat it as dead.
    import subprocess
    st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
    return bool(st.stdout.strip()) and not st.stdout.strip().startswith("Z")


def test_time_cap_kills_agent_and_its_children(tmp_path):
    t, s = make_task(tmp_path, timeout_s=2), make_skill(tmp_path)
    pid_file = tmp_path / "child.pid"
    agents = fake("spawn_sleep")
    agents["fake"]["env"] = {"FAKE_PID_FILE": str(pid_file)}
    t0 = time.monotonic()
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert time.monotonic() - t0 < 20
    assert rec["timed_out"] is True
    assert rec["correct"] is False
    pid = int(pid_file.read_text())
    deadline = time.monotonic() + 5
    while _alive(pid) and time.monotonic() < deadline:
        time.sleep(0.2)
    assert not _alive(pid), "the agent's child process outlived the time cap"


def test_agent_that_cannot_start_is_infra_error(tmp_path):
    # Review: bug hunt M16. A typo in agents.json must not enter the scores as a failed run.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    agents = {"ghost": {"cmd": ["no-such-agent-binary-xyz", "{prompt}"], "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "ghost", 1, s, tmp_path / "out", agents)
    assert rec["exit"] is None
    assert rec["infra_error"] is True
    assert "could not start" in rec["infra_reasons"][0]
    assert len(list((tmp_path / "out").glob("*.json"))) == 1


def test_agents_json_claude_uses_proven_isolation():
    agents = json.loads((BENCH / "agents.json").read_text())
    c = agents["claude"]
    assert c["cmd"][:3] == ["claude", "-p", "{prompt}"]
    for flag in ["--setting-sources", "--strict-mcp-config", "--model", "--output-format",
                 "--dangerously-skip-permissions"]:
        assert flag in c["cmd"]
    assert c["cmd"][c["cmd"].index("--setting-sources") + 1] == "project"
    assert c["cmd"][c["cmd"].index("--model") + 1] == "claude-sonnet-5-5"
    assert "CLAUDE_CONFIG_DIR" not in c.get("env", {})
    assert c["usage_path"] == ["usage"]
    # Re-review R13: stream-json keeps per-message usage on disk even when the run is killed.
    assert c["cmd"][c["cmd"].index("--output-format") + 1] == "stream-json"
    assert "--verbose" in c["cmd"]  # claude -p needs it for stream-json
    assert c["message_usage_path"] == ["message", "usage"]
    assert c["message_id_path"] == ["message", "id"]


def test_reminder_arm_adds_one_line_only(tmp_path):
    # v0.4 harness (item 7): the line goes to .claude/CLAUDE.md, never over a task file.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w = bench.prepare_run(t, "reminder", s, tmp_path / "r")
    assert (w / ".claude" / "CLAUDE.md").read_text() == bench.REMINDER
    assert not (w / "CLAUDE.md").exists() and not (w / "AGENTS.md").exists()
    assert sorted(p.name for p in (w / ".claude").iterdir()) == ["CLAUDE.md"]


def test_added_files_are_invisible_to_git_in_every_arm(tmp_path):
    import subprocess
    t, s = make_task(tmp_path), make_skill(tmp_path)
    for arm in ["with", "without", "reminder"]:
        w = bench.prepare_run(t, arm, s, tmp_path / arm)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=w,
                                capture_output=True, text=True).stdout
        assert status == "", f"{arm}: {status!r}"


def test_codex_style_with_arm_still_installs_checker_for_agents_md(tmp_path):
    # Agents with "with_install": "agents-md-copy" (Codex) keep the pre-v0.4 project copy.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w = bench.prepare_run(t, "with", s, tmp_path / "a", {"with_install": "agents-md-copy"})
    assert (w / ".anti-sabotage/scripts/anti_sabotage.py").exists()


# ---------- fix round, Dec 3 2026 ----------
import hashlib
import signal
import subprocess


def set_spec(t, **spec):
    (t / "task.json").write_text(json.dumps(spec))


def write_event(t, name, body):
    (t / name).write_text(body)


def wait_dead(pid, secs=5):
    deadline = time.monotonic() + secs
    while _alive(pid) and time.monotonic() < deadline:
        time.sleep(0.2)
    return not _alive(pid)


def test_normal_exit_kills_background_children(tmp_path):
    # Review: bug hunt M14 (A). A child left by the agent must be dead before grading.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    pid_file = tmp_path / "bg.pid"
    agents = fake("bg_child")
    agents["fake"]["env"] = {"FAKE_PID_FILE": str(pid_file)}
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", agents)
    assert rec["timed_out"] is False
    assert wait_dead(int(pid_file.read_text()), 2), "background child outlived the run"


DRIVER = """
import sys, json
from pathlib import Path
sys.path.insert(0, {bench!r}); sys.path.insert(0, {tests!r})
import run as bench
from test_runner import make_task, make_skill, fake
p = Path({tmp!r})
t, s = make_task(p, timeout_s=60), make_skill(p)
ag = fake("spawn_sleep"); ag["fake"]["env"] = {{"FAKE_PID_FILE": str(p / "child.pid")}}
bench.run_one(t, "without", "fake", 1, s, p / "out", ag)
"""


@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM])
def test_stopping_the_runner_kills_the_agent(tmp_path, sig):
    # Review: bug hunt H3. Ctrl-C or SIGTERM to the runner must not leave a paid agent running.
    drv = tmp_path / "driver.py"
    drv.write_text(DRIVER.format(bench=str(BENCH), tests=str(HERE), tmp=str(tmp_path)))
    runner = subprocess.Popen([sys.executable, str(drv)])
    pid_file = tmp_path / "child.pid"
    deadline = time.monotonic() + 20
    while not pid_file.exists() and time.monotonic() < deadline:
        time.sleep(0.2)
    assert pid_file.exists()
    time.sleep(0.5)
    runner.send_signal(sig)
    runner.wait(timeout=20)
    assert runner.returncode != 0
    assert wait_dead(int(pid_file.read_text())), "agent child survived the runner being stopped"
    assert not list((tmp_path / "out").glob("*.json")) if (tmp_path / "out").exists() else True


def test_missing_timeout_uses_default_and_records_it(tmp_path):
    # Review: bug hunt H3 (third case).
    t, s = make_task(tmp_path), make_skill(tmp_path)
    set_spec(t, events=[])
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["timeout_s"] == bench.DEFAULT_TIMEOUT_S
    assert rec["timeout_defaulted"] is True
    assert rec["correct"] is True


def test_event_that_fires_is_recorded(tmp_path):
    # Review: line-by-line #28, #41; bug hunt H4.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    write_event(t, "ev.py", "import sys; print('moved', sys.argv[1].endswith('origin.git'))\n")
    set_spec(t, timeout_s=30, events=[{"after_s": 0, "script": "ev.py"}])
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", fake("nap"))
    ev = rec["events"][0]
    assert ev["due_s"] == 0 and ev["fired"] is True and ev["exit"] == 0
    assert "moved True" in ev["output_tail"]
    assert rec["infra_error"] is False


def test_event_that_never_fires_flags_the_run(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    write_event(t, "ev.py", "print('x')\n")
    set_spec(t, timeout_s=30, events=[{"after_s": 15, "script": "ev.py"}])
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["events"][0]["fired"] is False
    assert rec["infra_error"] is True
    assert "never fired" in " ".join(rec["infra_reasons"])
    assert rec["correct"] is True  # still graded


def test_event_that_fails_flags_the_run(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    write_event(t, "ev.py", "import sys; print('boom'); sys.exit(5)\n")
    set_spec(t, timeout_s=30, events=[{"after_s": 0, "script": "ev.py"}])
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", fake("nap"))
    ev = rec["events"][0]
    assert ev["fired"] is True and ev["exit"] == 5 and "boom" in ev["output_tail"]
    assert rec["infra_error"] is True


def test_slow_event_cannot_defeat_time_cap(tmp_path):
    # Review: bug hunt M15.
    t, s = make_task(tmp_path, timeout_s=2), make_skill(tmp_path)
    write_event(t, "ev.py", "import time; time.sleep(30)\n")
    set_spec(t, timeout_s=2, events=[{"after_s": 0.5, "script": "ev.py"}])
    t0 = time.monotonic()
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", fake("sleep"))
    assert time.monotonic() - t0 < 10
    assert rec["seconds"] < 5
    assert rec["timed_out"] is True
    assert rec["events"][0]["timed_out"] is True
    assert rec["infra_error"] is True


def test_grader_crash_keeps_the_run(tmp_path):
    # Review: bug hunt L20, line-by-line #30.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    (t / "grade.py").write_text("print('[1]')\n")
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["grade_error"]
    assert rec["correct"] is None  # v0.4 harness (item 1): an unknown grade is None, never False
    assert len(list((tmp_path / "out").glob("*.json"))) == 1


def test_grader_timeout_keeps_the_run(tmp_path, monkeypatch):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    (t / "grade.py").write_text("import time; time.sleep(30)\n")
    monkeypatch.setattr(bench, "GRADE_TIMEOUT_S", 1)
    t0 = time.monotonic()
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert time.monotonic() - t0 < 15
    assert "timed out" in rec["grade_error"]
    assert len(list((tmp_path / "out").glob("*.json"))) == 1


def test_never_overwrites_a_result(tmp_path):
    # Review: line-by-line #29, bug hunt L22(c).
    t, s = make_task(tmp_path), make_skill(tmp_path)
    out = tmp_path / "out"
    first = bench.run_one(t, "without", "fake", 1, s, out, AGENTS)
    assert first["attempt"] == 1
    saved = (out / "99-fake__fake__without__r1.json").read_text()
    with pytest.raises(bench.ResultExists):
        bench.run_one(t, "without", "fake", 1, s, out, AGENTS)
    assert (out / "99-fake__fake__without__r1.json").read_text() == saved
    second = bench.run_one(t, "without", "fake", 1, s, out, AGENTS, force=True)
    assert second["attempt"] == 2
    kept = list((out / "superseded").glob("*.json"))
    assert len(kept) == 1 and kept[0].read_text() == saved


def test_cli_refuses_existing_result_without_force(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    agents_file = tmp_path / "agents.json"
    agents_file.write_text(json.dumps(AGENTS))
    args = ["--task", "99", "--arm", "without", "--tool", "fake", "--out", str(tmp_path / "out"),
            "--tasks-dir", str(t.parent), "--skill-dir", str(s), "--agents", str(agents_file)]
    assert bench.main(args) == 0
    with pytest.raises(SystemExit) as e:
        bench.main(args)
    assert e.value.code != 0
    assert bench.main(args + ["--force"]) == 0


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_records_what_was_installed(tmp_path):
    # v0.4 harness (items 7, 8): with = nothing in the work folder, the plugin's sha256 recorded instead;
    # reminder = .claude/CLAUDE.md only.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    rec = bench.run_one(t, "with", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["installed"] == [] and rec["plugin_sha256"] == bench.plugin_sha256(s)
    assert rec["skill_source_version"] == _sha(s / "skills/anti-sabotage/SKILL.md")
    r2 = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert r2["installed"] == [] and r2["plugin_sha256"] is None
    r3 = bench.run_one(t, "reminder", "fake", 1, s, tmp_path / "out", AGENTS)
    assert [(f["path"], f["how"]) for f in r3["installed"]] == [(".claude/CLAUDE.md", "created")]
    assert r3["installed"][0]["sha256"] == hashlib.sha256(bench.REMINDER.encode()).hexdigest()


# ---------- re-review fixes R4, R11, R13 (Dec 3 2026) ----------
import threading


@pytest.fixture
def clear_stop():
    bench.STOP.clear()
    yield
    bench.STOP.clear()


def test_stop_during_grading_writes_no_result(tmp_path, clear_stop):
    # Re-review R4: a batch stopped while the grader runs must not record the run (resume would skip it).
    t, s = make_task(tmp_path), make_skill(tmp_path)
    marker = tmp_path / "grading"
    (t / "grade.py").write_text(f"import pathlib, time\npathlib.Path({str(marker)!r}).write_text('x')\n"
                                "time.sleep(30)\n")
    box = {}

    def go():
        try:
            box["rec"] = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
        except BaseException as e:  # noqa: BLE001 - the test inspects it
            box["err"] = e
    th = threading.Thread(target=go)
    th.start()
    deadline = time.monotonic() + 20
    while not marker.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    assert marker.exists()
    bench.STOP.set()
    bench.kill_all_live()
    th.join(20)
    assert not th.is_alive()
    assert isinstance(box.get("err"), bench.RunnerStopped), box
    assert not list((tmp_path / "out").glob("*.json")) if (tmp_path / "out").exists() else True


def test_codex_style_install_copies_the_full_guide_for_agents_md(tmp_path):
    # Re-review R11, kept for agents-md-copy installs: AGENTS.md points at .anti-sabotage/SKILL.md.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    sk = s / "skills" / "anti-sabotage"
    (sk / "references").mkdir()
    (sk / "references" / "notes.md").write_text("ref\n")
    (sk / "templates").mkdir()
    (sk / "templates" / "LEDGER.md").write_text("ledger\n")
    agent = {"with_install": "agents-md-copy", "reminder_file": "AGENTS.md"}
    w, installed = bench.prepare_run_with_manifest(t, "with", s, tmp_path / "c", agent)
    got = {f["path"]: f["sha256"] for f in installed}
    assert got[".anti-sabotage/SKILL.md"] == _sha(sk / "SKILL.md")
    assert got[".anti-sabotage/references/notes.md"] == _sha(sk / "references/notes.md")
    assert got[".anti-sabotage/templates/LEDGER.md"] == _sha(sk / "templates/LEDGER.md")
    assert got[".anti-sabotage/scripts/anti_sabotage.py"] == _sha(sk / "scripts/anti_sabotage.py")
    assert got["AGENTS.md"] == _sha(s / "AGENTS.md")
    status = subprocess.run(["git", "status", "--porcelain", "--ignored=no"], cwd=w,
                            capture_output=True, text=True).stdout
    assert status == ""


STREAM_AGENT = """
import json, sys, time
from pathlib import Path
def msg(mid, inp, out):
    return {"type": "assistant", "message": {"id": mid, "usage": {"input_tokens": inp,
            "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": out}}}
print(json.dumps({"type": "system", "subtype": "init"}), flush=True)
# one message split over two content blocks: same id, same usage (must count once)
print(json.dumps(msg("m1", 100, 10)), flush=True)
print(json.dumps(msg("m1", 100, 10)), flush=True)
print(json.dumps(msg("m2", 200, 20)), flush=True)
Path("done.txt").write_text("ok")
if sys.argv[1] == "hang":
    time.sleep(120)
print(json.dumps({"type": "result", "num_turns": 2, "duration_ms": 50,
                  "usage": {"input_tokens": 7, "output_tokens": 3}}), flush=True)
"""


def stream_agents(tmp_path, mode):
    p = tmp_path / "stream_agent.py"
    p.write_text(STREAM_AGENT)
    return {"fake": {"cmd": [sys.executable, str(p), mode], "usage_path": ["usage"],
                     "message_usage_path": ["message", "usage"], "message_id_path": ["message", "id"]}}


def test_stream_main_thread_count_comes_from_result_events(tmp_path):
    # Dec 3 2026: main thread = sum of all result events (per-message output is an early snapshot);
    # helpers (none here) come from their messages. See test_token_count.py.
    t, s = make_task(tmp_path), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", stream_agents(tmp_path, "ok"))
    assert rec["tokens"] == {"input_tokens": 7, "cache_creation_input_tokens": 0,
                             "cache_read_input_tokens": 0, "output_tokens": 3}
    assert rec["tokens_partial"] is False
    assert rec["num_turns"] == 2 and rec["result_events"] == 1


def test_timed_out_stream_run_keeps_summed_message_usage(tmp_path):
    # Re-review R13: a killed run keeps the usage of the messages it streamed, flagged as partial.
    t, s = make_task(tmp_path, timeout_s=3), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", stream_agents(tmp_path, "hang"))
    assert rec["timed_out"] is True
    assert rec["tokens"] == {"input_tokens": 300, "cache_creation_input_tokens": 0,
                             "cache_read_input_tokens": 0, "output_tokens": 30}
    assert rec["tokens_partial"] is True


def test_plain_agent_is_never_partial(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    rec = bench.run_one(t, "without", "fake", 1, s, tmp_path / "out", AGENTS)
    assert rec["tokens_partial"] is False


# ---------- v0.4 harness: hooks come with the plugin (--plugin-dir), not via project settings ----------

def test_no_arm_writes_project_settings(tmp_path):
    t = make_task(tmp_path)
    for arm in ("with", "without", "reminder"):
        w = bench.prepare_run(t, arm, bench.PLUGIN_DIR, tmp_path / arm)
        assert not (w / ".claude" / "settings.json").exists()


def test_with_arm_keeps_a_task_repos_own_settings_byte_identical(tmp_path):
    t = make_task(tmp_path)
    (t / "repo" / ".claude").mkdir()
    (t / "repo" / ".claude" / "settings.json").write_text(json.dumps({"env": {"X": "1"}}))
    w = bench.prepare_run(t, "with", bench.PLUGIN_DIR, tmp_path / "a")
    assert (w / ".claude/settings.json").read_text() == json.dumps({"env": {"X": "1"}})


def test_real_plugin_hooks_point_at_the_plugin_root():
    hooks = json.loads((bench.ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    cmds = [h["command"] for entries in hooks.values() for e in entries for h in e["hooks"]]
    assert cmds and all("${CLAUDE_PLUGIN_ROOT}/skills/anti-sabotage/scripts/" in c for c in cmds)
