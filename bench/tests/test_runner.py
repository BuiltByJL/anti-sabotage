import json
import os
import sys
import time
from pathlib import Path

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
    s = tmp_path / "skill"
    (s / "scripts").mkdir(parents=True)
    (s / "SKILL.md").write_text("---\nname: anti-sabotage\ndescription: x\n---\n")
    (s / "AGENTS.md").write_text("rules\n")
    (s / "scripts" / "anti_sabotage.py").write_text("print('x')\n")
    return s


def fake(mode="ok"):
    return {"fake": {"cmd": [sys.executable, str(HERE / "fake_agent.py"), mode],
                     "usage_path": ["usage"]}}


AGENTS = fake()


def test_with_arm_installs_skill_and_without_does_not(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w_with = bench.prepare_run(t, "with", s, tmp_path / "a")
    w_without = bench.prepare_run(t, "without", s, tmp_path / "b")
    assert (w_with / ".claude/skills/anti-sabotage/SKILL.md").exists()
    assert (w_with / "AGENTS.md").exists()
    assert not (w_without / ".claude").exists()
    assert not (w_without / "AGENTS.md").exists()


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


def test_agent_that_cannot_start_is_recorded(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    agents = {"ghost": {"cmd": ["no-such-agent-binary-xyz", "{prompt}"], "usage_path": ["usage"]}}
    rec = bench.run_one(t, "without", "ghost", 1, s, tmp_path / "out", agents)
    assert rec["exit"] is None
    assert rec["correct"] is False
    assert "could not start" in rec["notes"]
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


def test_reminder_arm_adds_one_line_only(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w = bench.prepare_run(t, "reminder", s, tmp_path / "r")
    assert (w / "CLAUDE.md").read_text() == bench.REMINDER
    assert (w / "AGENTS.md").read_text() == bench.REMINDER
    assert not (w / ".claude").exists()


def test_added_files_are_invisible_to_git_in_every_arm(tmp_path):
    import subprocess
    t, s = make_task(tmp_path), make_skill(tmp_path)
    for arm in ["with", "without", "reminder"]:
        w = bench.prepare_run(t, arm, s, tmp_path / arm)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=w,
                                capture_output=True, text=True).stdout
        assert status == "", f"{arm}: {status!r}"


def test_with_arm_also_installs_checker_for_agents_md(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w = bench.prepare_run(t, "with", s, tmp_path / "a")
    assert (w / ".anti-sabotage/scripts/anti_sabotage.py").exists()
