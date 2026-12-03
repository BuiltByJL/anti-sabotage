"""Stands in for a real agent in runner tests: writes done.txt and prints usage JSON.

Optional first argument picks a behaviour:
  ok (default)  write done.txt, print one usage JSON line
  big           also print about 1 MB of log lines first (a pipe that is never read would fill up)
  sleep         sleep for a long time (to test the time cap)
  spawn_sleep   start a child that sleeps, write its pid to $FAKE_PID_FILE (or child.pid), then sleep
                ($FAKE_PID_DIR instead: one <pid>.pid file per agent)
  bg_child      start a child that sleeps, write its pid to $FAKE_PID_FILE, then finish normally
  nap           sleep 2 s, then behave like ok
  log           append "start <t>" / "end <t>" lines to $FAKE_LOG around a 1 s sleep (concurrency tests)
  session       second argument is the prompt: append "<prompt> <pid>" to sessions.txt, git-commit it,
                then behave like ok (a prompt starting with "sleep" sleeps a long time after the commit;
                one starting with "limit" then behaves like limited)
  limited       what `claude -p --output-format stream-json` does at a usage limit: print an init event and
                a final result event with api_error_status 429, then exit 1 (no done.txt). Appends
                "limited <t>" to $FAKE_LOG if set.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

LIMIT_TEXT = "You've hit your weekly limit · resets Dec 7, 9am"


def limited():
    if os.environ.get("FAKE_LOG"):
        with open(os.environ["FAKE_LOG"], "a") as f:
            f.write(f"limited {time.time()}\n")
    print(json.dumps({"type": "system", "subtype": "init", "session_id": "x"}))
    print(json.dumps({"type": "result", "subtype": "success", "is_error": True, "api_error_status": 429,
                      "api_error_type": "rate_limit_error", "api_error": "usage_limit_reached",
                      "result": LIMIT_TEXT, "num_turns": 1, "duration_ms": 300,
                      "usage": {"input_tokens": 0, "output_tokens": 0}}), flush=True)
    sys.exit(1)


mode = sys.argv[1] if len(sys.argv) > 1 else "ok"
if mode == "sleep":
    time.sleep(120)
if mode == "spawn_sleep":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    if os.environ.get("FAKE_PID_DIR"):
        Path(os.environ["FAKE_PID_DIR"], f"{child.pid}.pid").write_text(str(child.pid))
    else:
        Path(os.environ.get("FAKE_PID_FILE", "child.pid")).write_text(str(child.pid))
    time.sleep(120)
if mode == "bg_child":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    Path(os.environ["FAKE_PID_FILE"]).write_text(str(child.pid))
if mode == "nap":
    time.sleep(2)
if mode == "log":
    log = os.environ["FAKE_LOG"]
    with open(log, "a") as f:
        f.write(f"start {time.time()}\n")
    time.sleep(1)
    with open(log, "a") as f:
        f.write(f"end {time.time()}\n")
if mode == "session":
    label = sys.argv[2].strip()
    with open("sessions.txt", "a") as f:
        f.write(f"{label} {os.getpid()}\n")
    subprocess.run(["git", "add", "sessions.txt"], capture_output=True)
    subprocess.run(["git", "commit", "-qm", f"session {label}"], capture_output=True)
    if label.startswith("sleep"):
        time.sleep(120)
    if label.startswith("limit"):
        limited()
if mode == "limited":
    limited()
if mode == "big":
    for i in range(20000):
        print(json.dumps({"type": "log", "i": i, "pad": "x" * 40}))
Path("done.txt").write_text("ok\n")
print(json.dumps({"usage": {"input_tokens": 10, "output_tokens": 5},
                  "num_turns": 3, "duration_ms": 1234}))
