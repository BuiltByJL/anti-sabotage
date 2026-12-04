"""Harness round 4 (2026-12-04): two arm-biased exclusions found by an independent review of 18f951b.
1. A with-arm session whose agent deletes or shrinks .anti-sabotage/requests.md was an infra error (only the
   with arm can fail that way). The hook's own hook_response event in the stream now counts as proof too.
2. A timed-out session whose LAST stderr line was one old retry was called a service error (dropped), though it
   recovered. Now only a retry loop at the cap (the last 3 stderr lines all retry/service errors) or a last
   JSON event that is a retry counts."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as bench  # noqa: E402
from test_runner import HERE  # noqa: E402

CLAUDE = json.loads((HERE.parent / "agents.json").read_text())["claude"]
AGENT = {"init_check": {"plugin_name": "anti-sabotage", "hook_log": ".anti-sabotage/requests.md"},
         "with_install": "plugin-dir"}


def _stream(plugin_copy, hook_exit=None):
    lines = [{"type": "system", "subtype": "init", "plugins": [{"name": "anti-sabotage", "path": str(plugin_copy)}],
              "skills": ["anti-sabotage:anti-sabotage"], "claude_code_version": "2.1.0"}]
    if hook_exit is not None:
        lines.append({"type": "system", "subtype": "hook_response", "hook_name": "UserPromptSubmit",
                      "hook_event": "UserPromptSubmit", "exit_code": hook_exit, "outcome":
                      "success" if hook_exit == 0 else "error"})
    return "\n".join(json.dumps(x) for x in lines) + "\n"


def test_agent_deleting_the_hook_log_is_not_infra_when_the_hook_ran(tmp_path):
    copy = tmp_path / "plugin"; copy.mkdir()
    work = tmp_path / "work"; work.mkdir()  # log deleted by the agent: size 0 < 50 before
    check, problems, _ = bench.check_session(_stream(copy, hook_exit=0), "with", AGENT, copy, work, 50, "2.1.0")
    assert problems == [] and check["hook_logged"] is True


def test_no_hook_event_and_no_log_growth_is_still_infra(tmp_path):
    copy = tmp_path / "plugin"; copy.mkdir()
    work = tmp_path / "work"; work.mkdir()
    check, problems, _ = bench.check_session(_stream(copy), "with", AGENT, copy, work, 0, "2.1.0")
    assert check["hook_logged"] is False and any("requests.md" in p for p in problems)


def test_a_failed_hook_event_does_not_count(tmp_path):
    copy = tmp_path / "plugin"; copy.mkdir()
    work = tmp_path / "work"; work.mkdir()
    check, problems, _ = bench.check_session(_stream(copy, hook_exit=1), "with", AGENT, copy, work, 0, "2.1.0")
    assert check["hook_logged"] is False and problems


ASSISTANT = json.dumps({"type": "assistant", "message": {"id": "m1"}}) + "\n"


def test_one_old_retry_line_then_timeout_is_not_a_service_error():
    err = "API Error: 529 overloaded, retrying in 2s\n"
    assert bench.classify_session(ASSISTANT, err, None, CLAUDE, timed_out=True) == (None, None)


def test_retry_loop_at_the_cap_is_still_a_service_error():
    err = "".join(f"API Error: 529 overloaded - Retrying in 1 seconds (attempt {i}/10)\n" for i in range(1, 6))
    kind, msg = bench.classify_session(ASSISTANT, err, None, CLAUDE, timed_out=True)
    assert kind == "service" and "still retrying" in msg
