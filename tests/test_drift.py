import json

import anti_sabotage as sl


def test_init_creates_ledger_and_state(repo):
    sl.init(repo, base="main")
    assert (repo / "LEDGER.md").exists()
    state = json.loads((repo / ".anti-sabotage/state.json").read_text())
    assert state["base"]["branch"] == "main"
    assert len(state["base"]["commit"]) == 40


def test_init_keeps_existing_ledger(repo):
    (repo / "LEDGER.md").write_text("mine\n")
    sl.init(repo, base=None)
    assert (repo / "LEDGER.md").read_text() == "mine\n"


def test_drift_empty_when_unchanged(repo):
    sl.init(repo, base=None)
    sl.lock(repo, ["goal.md", "score.py"])
    assert sl.drift(repo) == []


def test_drift_reports_changed_and_missing(repo):
    sl.init(repo, base=None)
    sl.lock(repo, ["goal.md", "score.py"])
    (repo / "goal.md").write_text("goal v2\n")
    (repo / "score.py").unlink()
    found = {d["path"]: d for d in sl.drift(repo)}
    assert set(found) == {"goal.md", "score.py"}
    assert found["score.py"]["new"] is None


def test_lock_missing_file_is_error(repo):
    sl.init(repo, base=None)
    try:
        sl.lock(repo, ["nope.md"])
    except SystemExit as e:
        assert "nope.md" in str(e)
    else:
        raise AssertionError("expected SystemExit")


def test_cli_drift_exit_codes(repo, monkeypatch):
    monkeypatch.chdir(repo)
    assert sl.main(["init"]) == 0
    assert sl.main(["lock", "goal.md"]) == 0
    assert sl.main(["drift"]) == 0
    (repo / "goal.md").write_text("changed\n")
    assert sl.main(["drift"]) == 1
