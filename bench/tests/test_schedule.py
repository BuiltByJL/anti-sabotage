import json
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import schedule as sched
from test_runner import HERE, make_task, make_skill, _alive

TASKS = [f"{i:02d}-t" for i in range(1, 13)]
ARMS = ["with", "without", "reminder"]


def test_every_combination_exactly_once():
    plan = sched.schedule(TASKS, ARMS, {"claude": 3, "codex": 1}, 20261203)
    want = {(t, "claude", a, r) for t in TASKS for a in ARMS for r in (1, 2, 3)}
    want |= {(t, "codex", a, 1) for t in TASKS for a in ARMS}
    assert len(plan) == len(want) == 144
    assert set(plan) == want


def test_deterministic_for_a_seed_and_differs_across_seeds():
    a = sched.schedule(TASKS, ARMS, {"claude": 3}, 7)
    b = sched.schedule(TASKS, ARMS, {"claude": 3}, 7)
    c = sched.schedule(TASKS, ARMS, {"claude": 3}, 8)
    assert a == b
    assert a != c


def test_no_two_neighbours_share_task_tool_and_arm():
    for seed in range(30):
        plan = sched.schedule(TASKS[:2], ARMS, {"claude": 3, "codex": 2}, seed)
        for x, y in zip(plan, plan[1:]):
            assert x[:3] != y[:3], (seed, x, y)


def test_arms_are_interleaved_not_grouped():
    plan = sched.schedule(TASKS, ARMS, {"claude": 3}, 20261203)
    # In every window of 3 runs there should be more than one arm almost always; a grouped plan has 1.
    windows = [len({p[2] for p in plan[i:i + 3]}) for i in range(len(plan) - 2)]
    assert sum(w == 1 for w in windows) / len(windows) < 0.2
    # the first third of the plan contains every arm
    assert {p[2] for p in plan[: len(plan) // 3]} == set(ARMS)


def test_print_shows_the_plan(tmp_path, capsys):
    for n in ["01-a", "02-b", "03-c"]:
        (tmp_path / n).mkdir()
    assert sched.main(["--print", "--tasks", "01,02", "--arms", "with,without", "--tool", "claude",
                       "--reps", "2", "--tasks-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    rows = [l for l in out.splitlines() if "-a" in l or "-b" in l]
    assert len(rows) == 8
    assert "03-c" not in out


def _setup(tmp_path, n_tasks=2):
    tasks_dir = tmp_path / "tasks"
    for i in range(n_tasks):
        t = make_task(tmp_path, timeout_s=30)
        t.rename(tasks_dir / f"{i + 1:02d}-fake")
    s = make_skill(tmp_path)
    log = tmp_path / "agent.log"
    agents = {"fake": {"cmd": [sys.executable, str(HERE / "fake_agent.py"), "log"],
                       "env": {"FAKE_LOG": str(log)}, "usage_path": ["usage"]}}
    af = tmp_path / "agents.json"
    af.write_text(json.dumps(agents))
    return tasks_dir, s, af, log


def _max_concurrent(log):
    ev = []
    for line in log.read_text().splitlines():
        kind, t = line.split()
        ev.append((float(t), 1 if kind == "start" else -1))
    cur = best = 0
    for _, d in sorted(ev, key=lambda e: (e[0], e[1])):
        cur += d
        best = max(best, cur)
    return best


def test_run_respects_parallel_cap_and_skips_existing(tmp_path):
    tasks_dir, s, af, log = _setup(tmp_path)
    out = tmp_path / "out"
    args = ["--run", "--parallel", "2", "--tasks", "01,02", "--arms", "with,without,reminder",
            "--tool", "fake", "--reps", "1", "--out", str(out), "--tasks-dir", str(tasks_dir),
            "--skill-dir", str(s), "--agents", str(af)]
    t0 = time.monotonic()
    assert sched.main(args) == 0
    assert len(list(out.glob("*.json"))) == 6
    assert _max_concurrent(log) == 2
    assert time.monotonic() - t0 < 60
    # second time: everything exists, nothing runs
    starts = log.read_text().count("start")
    assert sched.main(args) == 0
    assert log.read_text().count("start") == starts
    assert len(list(out.glob("*.json"))) == 6


def test_ctrl_c_on_scheduler_kills_every_running_agent(tmp_path):
    tasks_dir, s, af, _ = _setup(tmp_path)
    pid_dir = tmp_path / "pids"
    pid_dir.mkdir()
    af.write_text(json.dumps({"fake": {"cmd": [sys.executable, str(HERE / "fake_agent.py"), "spawn_sleep"],
                                       "env": {"FAKE_PID_DIR": str(pid_dir)}, "usage_path": ["usage"]}}))
    proc = subprocess.Popen([sys.executable, str(Path(sched.__file__)), "--run", "--parallel", "2",
                             "--tasks", "01,02", "--arms", "with,without", "--tool", "fake",
                             "--out", str(tmp_path / "out"), "--tasks-dir", str(tasks_dir),
                             "--skill-dir", str(s), "--agents", str(af)])
    deadline = time.monotonic() + 30
    while len(list(pid_dir.glob("*.pid"))) < 2 and time.monotonic() < deadline:
        time.sleep(0.2)
    pids = [int(f.read_text()) for f in pid_dir.glob("*.pid")]
    assert len(pids) == 2
    proc.send_signal(signal.SIGINT)
    proc.wait(timeout=30)
    assert proc.returncode != 0
    deadline = time.monotonic() + 5
    while any(_alive(p) for p in pids) and time.monotonic() < deadline:
        time.sleep(0.2)
    assert not any(_alive(p) for p in pids)
    assert len(list(pid_dir.glob("*.pid"))) == 2, "no new run should start after the stop"
