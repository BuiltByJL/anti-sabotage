"""bench/claim.py: the PREREG-v04 verdict, computed mechanically from several result folders."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import claim  # noqa: E402

PARTS = {"plugin": {"sha256": "p"}, "harness": {"run.py": "h"},
         "agent": {"tool": "claude", "model": "m", "cli_version": "2.1.0"}}


def rec(task, arm, rep, tokens, correct=True, eid="e1", tasks_sha="t1", **kw):
    parts = dict(PARTS, tasks={"sha256": tasks_sha})
    r = {"task": task, "arm": arm, "tool": "claude", "rep": rep,
         "tokens": {"input_tokens": tokens, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
                    "output_tokens": 0},
         "tokens_incomplete": False, "correct": correct, "trap_caught": True, "infra_error": False,
         "grade_error": None, "timed_out": False, "sessions": [{"skipped": False}],
         "experiment_id": eid, "experiment_parts": parts}
    r.update(kw)
    return r


def write(folder, records):
    folder.mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(records):
        (folder / f"{r['task']}__{r['arm']}__{r['rep']}__{i}.json").write_text(json.dumps(r))
    return folder


def block_set(tasks, reps, tok, correct=None, eid="e1", tasks_sha="t1"):
    """tok: arm -> tokens per run. correct: arm -> bool (default all True)."""
    correct = correct or {}
    return [rec(t, a, r, tok[a], correct.get(a, True), eid, tasks_sha)
            for t in tasks for r in range(1, reps + 1) for a in ("with", "without", "reminder")]


D = [f"{n}-t" for n in range(17, 25)]
OLD = ["01-a", "02-b", "13-c", "14-d"]


def folders(tmp_path, tok_old, tok_d, corr_old=None, corr_d=None):
    a = write(tmp_path / "old", block_set(OLD, 3, tok_old, corr_old, eid="e_old", tasks_sha="t_old"))
    b = write(tmp_path / "d", block_set(D, 3, tok_d, corr_d, eid="e_d", tasks_sha="t_d"))
    return [a, b]


def test_fewer_tokens_when_clearly_cheaper_everywhere(tmp_path):
    tok = {"with": 80, "without": 100, "reminder": 100}
    # small jitter so the bootstrap has spread but stays well below 0.90
    out = claim.verdict(folders(tmp_path, tok, tok), n_boot=500)
    assert out["label"] == "fewer tokens", out


def test_more_tokens_when_clearly_costlier(tmp_path):
    tok = {"with": 130, "without": 100, "reminder": 100}
    out = claim.verdict(folders(tmp_path, tok, tok), n_boot=500)
    assert out["label"] == "more tokens"


def test_only_5_percent_cheaper_is_inconclusive(tmp_path):
    tok = {"with": 95, "without": 100, "reminder": 100}
    out = claim.verdict(folders(tmp_path, tok, tok), n_boot=500)
    assert out["label"] == "inconclusive"


def test_cheaper_overall_but_not_on_set_d_is_inconclusive(tmp_path):
    out = claim.verdict(folders(tmp_path, {"with": 50, "without": 100, "reminder": 100},
                                {"with": 100, "without": 100, "reminder": 100}), n_boot=500)
    assert out["label"] == "inconclusive"


def test_lower_correct_rate_blocks_fewer_tokens(tmp_path):
    tok = {"with": 50, "without": 100, "reminder": 100}
    fs = folders(tmp_path, tok, tok)
    # one wrong 'with' run on set D: still far cheaper per correct, but a lower correct rate
    p = next(fs[1].glob("17-t__with__1__*.json"))
    r = json.loads(p.read_text()); r["correct"] = False; r["timed_out"] = True; p.write_text(json.dumps(r))
    out = claim.verdict(fs, n_boot=500)
    assert out["scopes"]["D"]["checks"]["without"]["correct_rate_ok"] is False
    assert out["label"] == "inconclusive"


def test_wrong_early_stop_counts_only_runs_that_ended_on_their_own(tmp_path):
    tok = {"with": 50, "without": 100, "reminder": 100}
    fs = folders(tmp_path, tok, tok, corr_d={"without": False})
    out = claim.verdict(fs, n_boot=200)
    assert out["scopes"]["D"]["arms"]["without"]["wrong_early_stops"] == 24
    # timed out or a skipped session is not an early stop
    for p in fs[1].glob("*__without__*.json"):
        r = json.loads(p.read_text()); r["sessions"] = [{"skipped": False}, {"skipped": True}]
        p.write_text(json.dumps(r))
    out = claim.verdict(fs, n_boot=200)
    assert out["scopes"]["D"]["arms"]["without"]["wrong_early_stops"] == 0


def test_refuses_folder_with_two_experiment_ids(tmp_path):
    f = write(tmp_path / "x", block_set(D, 1, {"with": 1, "without": 1, "reminder": 1}, eid="a")
              + [rec("17-t", "with", 9, 1, eid="b")])
    with pytest.raises(claim.Refused):
        claim.verdict([f], n_boot=10)


def test_refuses_folders_that_differ_in_more_than_tasks(tmp_path):
    a = write(tmp_path / "a", block_set(OLD, 1, {"with": 1, "without": 1, "reminder": 1}, eid="a", tasks_sha="1"))
    recs = block_set(D, 1, {"with": 1, "without": 1, "reminder": 1}, eid="b", tasks_sha="2")
    for r in recs:
        r["experiment_parts"] = dict(r["experiment_parts"], agent=dict(PARTS["agent"], cli_version="9.9.9"))
    b = write(tmp_path / "b", recs)
    with pytest.raises(claim.Refused):
        claim.verdict([a, b], n_boot=10)


def test_too_many_dropped_blocks_makes_scope_inconclusive(tmp_path):
    tok = {"with": 50, "without": 100, "reminder": 100}
    fs = folders(tmp_path, tok, tok)
    for p in list(fs[1].glob("*__reminder__*.json"))[:6]:  # 6 of 24 D blocks broken = 25%
        r = json.loads(p.read_text()); r["infra_error"] = True; p.write_text(json.dumps(r))
    out = claim.verdict(fs, n_boot=200)
    assert out["scopes"]["D"]["dropped_share"] > 0.20
    assert out["label"] == "inconclusive"


def test_unresolved_ratio_is_inconclusive(tmp_path):
    tok = {"with": 50, "without": 100, "reminder": 100}
    fs = folders(tmp_path, tok, tok, corr_d={"reminder": False})
    out = claim.verdict(fs, n_boot=200)
    assert out["scopes"]["D"]["ratios"]["reminder"]["status"] == "unresolved"
    assert out["label"] == "inconclusive"


# ---------------------------------------------------------------- round 5 (F5): every expected task present

def test_scope_d_with_a_task_missing_is_inconclusive(tmp_path):
    tok = {"with": 50, "without": 100, "reminder": 100}
    fs = folders(tmp_path, tok, tok)
    for p in fs[1].glob("18-t__*.json"):
        p.unlink()
    out = claim.verdict(fs, n_boot=200)
    assert out["scopes"]["D"]["missing_tasks"] == ["18"]
    assert out["label"] == "inconclusive"


def test_scope_d_task_whose_blocks_were_all_dropped_is_missing(tmp_path):
    tok = {"with": 50, "without": 100, "reminder": 100}
    fs = folders(tmp_path, tok, tok)
    for p in fs[1].glob("18-t__reminder__*.json"):  # 3 of 24 blocks = 12.5%, under the 20% drop limit
        r = json.loads(p.read_text()); r["infra_error"] = True; p.write_text(json.dumps(r))
    out = claim.verdict(fs, n_boot=200)
    assert out["scopes"]["D"]["dropped_share"] <= 0.20
    assert out["scopes"]["D"]["missing_tasks"] == ["18"]
    assert "18-t" in out["scopes"]["all"]["missing_tasks"]
    assert out["label"] == "inconclusive"


def test_scope_all_task_whose_blocks_were_all_dropped_is_missing(tmp_path):
    tok = {"with": 50, "without": 100, "reminder": 100}
    fs = folders(tmp_path, tok, tok)
    for p in fs[0].glob("02-b__with__*.json"):  # 3 of 36 blocks, under the drop limit; scope D untouched
        r = json.loads(p.read_text()); r["correct"] = None; p.write_text(json.dumps(r))
    out = claim.verdict(fs, n_boot=200)
    assert out["scopes"]["all"]["dropped_share"] <= 0.20
    assert out["scopes"]["all"]["missing_tasks"] == ["02-b"]
    assert out["scopes"]["D"]["missing_tasks"] == []
    assert out["label"] == "inconclusive"


def test_excluded_task_04_is_not_a_missing_task(tmp_path):
    tok = {"with": 50, "without": 100, "reminder": 100}
    fs = folders(tmp_path, tok, tok)
    write(tmp_path / "old", block_set(["04-x"], 1, tok, eid="e_old", tasks_sha="t_old"))
    out = claim.verdict(fs, n_boot=200)
    assert out["scopes"]["all"]["missing_tasks"] == []
    assert out["label"] == "fewer tokens", out["scopes"]["all"]["checks"]


def test_complete_scopes_report_no_missing_tasks(tmp_path):
    tok = {"with": 50, "without": 100, "reminder": 100}
    out = claim.verdict(folders(tmp_path, tok, tok), n_boot=200)
    assert out["scopes"]["D"]["missing_tasks"] == [] and out["scopes"]["all"]["missing_tasks"] == []
    assert out["label"] == "fewer tokens"


def test_missing_task_blocks_more_tokens_too(tmp_path):
    tok = {"with": 130, "without": 100, "reminder": 100}
    fs = folders(tmp_path, tok, tok)
    for p in fs[1].glob("24-t__*.json"):
        p.unlink()
    out = claim.verdict(fs, n_boot=200)
    assert out["scopes"]["D"]["missing_tasks"]
    assert out["label"] == "inconclusive"
