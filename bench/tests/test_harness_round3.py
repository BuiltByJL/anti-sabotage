"""Fixes after the v0.4.1 cloud smoke run (bench/SMOKE-v041.md, Dec 4 2026). All agents here are fakes.

1. The reminder line in .claude/CLAUDE.md did not reach the model in the cloud. For claude the reminder now goes
   in with --append-system-prompt (agents.json "reminder_install"), and nothing is written into the project.
2. As root (the cloud default) the agent can write to the read-only plugin copy, and any owner can chmod it back.
   So the copy is re-hashed after every `with` session; a change makes the run an infra error.
"""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as bench
from test_runner import make_task, make_skill, HERE
from test_sessions import make_long_task
from test_harness_round2 import init_agent, _marked_task, _assert_infra_not_graded, INIT_AGENT

CLAUDE = json.loads((HERE.parent / "agents.json").read_text())["claude"]


# ---------------------------------------------------------------- 1: reminder through the system prompt

def test_claude_entry_passes_the_reminder_in_the_system_prompt():
    assert CLAUDE["reminder_install"] == "append-system-prompt"
    cmd = bench.agent_cmd(CLAUDE, "reminder", "P", None)
    i = cmd.index("--append-system-prompt")
    assert cmd[i + 1] == bench.REMINDER.strip()
    for arm in ("with", "without"):
        assert "--append-system-prompt" not in bench.agent_cmd(CLAUDE, arm, "P", Path("/ro/p"))


def test_reminder_arm_writes_nothing_into_the_project_in_system_prompt_mode(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    w, installed = bench.prepare_run_with_manifest(t, "reminder", s, tmp_path / "r", CLAUDE)
    assert installed == [] and not (w / ".claude").exists()


def test_file_mode_still_writes_the_file_for_agents_that_use_it(tmp_path):
    t, s = make_task(tmp_path), make_skill(tmp_path)
    agent = {k: v for k, v in CLAUDE.items() if k != "reminder_install"}
    w, installed = bench.prepare_run_with_manifest(t, "reminder", s, tmp_path / "r", agent)
    assert (w / ".claude/CLAUDE.md").read_text() == bench.REMINDER
    assert "--append-system-prompt" not in bench.agent_cmd(agent, "reminder", "P", None)


def test_reminder_run_in_system_prompt_mode_passes_the_check_and_says_how(tmp_path):
    t = make_long_task(tmp_path, ["1", "2"])
    s = make_skill(tmp_path)
    agents = init_agent(tmp_path)
    agents["fake"]["reminder_install"] = "append-system-prompt"
    seen = tmp_path / "argv.txt"
    rec = bench.run_one(t, "reminder", "fake", 1, s, tmp_path / "out", agents)
    assert rec["infra_error"] is False, rec["infra_reasons"]
    assert rec["installed"] == []
    assert rec["reminder_install"] == "append-system-prompt"


def test_reminder_check_fails_if_the_flag_is_missing_from_the_command(tmp_path):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    agents = init_agent(tmp_path)
    agents["fake"]["reminder_install"] = "append-system-prompt"
    agents["fake"]["reminder_args"] = []  # broken config: nothing passed
    rec = bench.run_one(t, "reminder", "fake", 1, s, tmp_path / "out", agents)
    _assert_infra_not_graded(rec, mark)
    assert any("append-system-prompt" in r for r in rec["infra_reasons"])


# ---------------------------------------------------------------- 2: plugin copy must not change

TAMPER = INIT_AGENT.replace(
    'pathlib.Path("done.txt").write_text("ok")',
    'pathlib.Path("done.txt").write_text("ok")\n'
    'if pdir and os.environ.get("TAMPER"):\n'
    '    f = pathlib.Path(pdir) / "skills" / "anti-sabotage" / "SKILL.md"\n'
    '    os.chmod(f.parent, 0o755); os.chmod(f, 0o644)\n'
    '    f.write_text("changed by the agent")\n')


def _tamper_agent(tmp_path, env):
    agents = init_agent(tmp_path, env)
    p = tmp_path / "tamper_agent.py"
    p.write_text(TAMPER)
    agents["fake"]["cmd"][1] = str(p)
    return agents


def test_a_with_session_that_changes_the_plugin_copy_is_infra(tmp_path):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    rec = bench.run_one(t, "with", "fake", 1, s, tmp_path / "out", _tamper_agent(tmp_path, {"TAMPER": "1"}))
    _assert_infra_not_graded(rec, mark)
    assert any("plugin copy" in r for r in rec["infra_reasons"])


def test_tamper_in_session_1_stops_a_multi_session_run(tmp_path):
    t = make_long_task(tmp_path, ["1", "2"])
    s = make_skill(tmp_path)
    rec = bench.run_one(t, "with", "fake", 1, s, tmp_path / "out", _tamper_agent(tmp_path, {"TAMPER": "1"}))
    assert rec["infra_error"] is True and rec["correct"] is None
    assert rec["sessions"][1]["skipped"] is True


def test_plugin_copy_check_also_runs_for_agents_without_init_check(tmp_path):
    t, mark = _marked_task(tmp_path)
    s = make_skill(tmp_path)
    agents = _tamper_agent(tmp_path, {"TAMPER": "1"})
    for k in ("init_check", "version_cmd"):
        agents["fake"].pop(k)
    rec = bench.run_one(t, "with", "fake", 1, s, tmp_path / "out", agents)
    _assert_infra_not_graded(rec, mark)


def test_an_untouched_plugin_copy_passes(tmp_path):
    t = make_long_task(tmp_path, ["1", "2"])
    s = make_skill(tmp_path)
    rec = bench.run_one(t, "with", "fake", 1, s, tmp_path / "out", _tamper_agent(tmp_path, {}))
    assert rec["infra_error"] is False, rec["infra_reasons"]
