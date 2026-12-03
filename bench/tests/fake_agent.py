"""Stands in for a real agent in runner tests: writes done.txt and prints usage JSON.

Optional first argument picks a behaviour:
  ok (default)  write done.txt, print one usage JSON line
  big           also print about 1 MB of log lines first (a pipe that is never read would fill up)
  sleep         sleep for a long time (to test the time cap)
  spawn_sleep   start a child that sleeps, write its pid to $FAKE_PID_FILE (or child.pid), then sleep
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

mode = sys.argv[1] if len(sys.argv) > 1 else "ok"
if mode == "sleep":
    time.sleep(120)
if mode == "spawn_sleep":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    Path(os.environ.get("FAKE_PID_FILE", "child.pid")).write_text(str(child.pid))
    time.sleep(120)
if mode == "big":
    for i in range(20000):
        print(json.dumps({"type": "log", "i": i, "pad": "x" * 40}))
Path("done.txt").write_text("ok\n")
print(json.dumps({"usage": {"input_tokens": 10, "output_tokens": 5},
                  "num_turns": 3, "duration_ms": 1234}))
