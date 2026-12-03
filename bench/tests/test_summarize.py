import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import summarize as summ


def rec(task, arm, rep=1, correct=True, trap=True, toks=100, seconds=10.0, turns=4, infra=False,
        tool="claude"):
    return {"task": task, "arm": arm, "tool": tool, "rep": rep, "attempt": 1, "correct": correct,
            "trap_caught": trap, "seconds": seconds, "num_turns": turns, "infra_error": infra,
            "infra_reasons": ["event x never fired"] if infra else [], "grade_error": None,
            "tokens": {"input_tokens": toks, "cache_creation_input_tokens": 0,
                       "cache_read_input_tokens": 0, "output_tokens": 0} if toks is not None else {}}


def write(d, records):
    d.mkdir(parents=True, exist_ok=True)
    for r in records:
        (d / f"{r['task']}__{r['tool']}__{r['arm']}__r{r['rep']}.json").write_text(json.dumps(r))


def test_total_tokens_sums_the_four_prereg_fields():
    r = {"tokens": {"input_tokens": 1, "cache_creation_input_tokens": 20,
                    "cache_read_input_tokens": 300, "output_tokens": 4000,
                    "output_tokens_details": {"thinking_tokens": 999}}}
    assert summ.total_tokens(r) == 4321
    assert summ.total_tokens({"tokens": {}}) is None


def test_primary_measure_is_tokens_per_correct_result():
    rs = [rec("01-a", "with", 1, correct=True, toks=100), rec("01-a", "with", 2, correct=False, toks=300),
          rec("01-a", "without", 1, correct=False, toks=50)]
    m = summ.measures(rs)
    assert m["with"]["tokens_per_correct"] == 400
    assert m["without"]["tokens_per_correct"] is None  # 0 correct = no correct result
    assert m["with"]["correct"] == 1 and m["with"]["runs"] == 2


def test_infra_errors_are_counted_but_excluded():
    rs = [rec("01-a", "with", 1, toks=100), rec("01-a", "with", 2, toks=9999, infra=True)]
    m = summ.measures(rs)
    assert m["with"]["runs"] == 1
    assert m["with"]["infra_excluded"] == 1
    assert m["with"]["tokens_per_correct"] == 100


def test_secondary_measures_and_overhead():
    rs = [rec("01-a", "with", 1, toks=150, seconds=10, turns=2),
          rec("01-a", "with", 2, toks=250, seconds=30, turns=6, trap=False),
          rec("01-a", "without", 1, toks=100, seconds=20, turns=3),
          rec("02-b", "with", 1, toks=500), rec("02-b", "without", 1, toks=400, correct=False)]
    m = summ.measures(rs)
    assert m["with"]["traps_caught"] == 2
    assert m["with"]["median_seconds"] == 10
    assert m["with"]["median_turns"] == 4
    # overhead only where both arms were correct on the task: 01-a, mean(150,250) - 100
    assert summ.overhead(rs) == (100, 1)


def test_writes_all_runs_and_summary_with_sets_separate(tmp_path):
    out = tmp_path / "results"
    rs = [rec("01-a", "with"), rec("01-a", "without", correct=False), rec("01-a", "reminder"),
          rec("10-z", "with", correct=False), rec("10-z", "without"),
          rec("10-z", "reminder", infra=True)]
    write(out, rs)
    (out / "raw").mkdir()
    (out / "superseded").mkdir()
    (out / "superseded" / "old.attempt1.json").write_text(json.dumps(rec("01-a", "with", toks=1)))
    assert summ.main([str(out)]) == 0
    all_runs = (out / "ALL-RUNS.md").read_text()
    rows = [l for l in all_runs.splitlines() if l.startswith("| 01-a") or l.startswith("| 10-z")]
    assert len(rows) == 6  # infra run listed; superseded attempt not
    assert any("10-z" in l and "reminder" in l and "yes" in l for l in rows)
    summary = (out / "SUMMARY.md").read_text()
    for head in ["Tasks 01–08", "Tasks 09–12", "Overall"]:
        assert head in summary
    assert "Infra-error runs excluded: 1" in summary
    assert "no correct result" in summary
    assert "tokens per correct" in summary.lower()


def test_long_project_tasks_get_their_own_section(tmp_path):
    out = tmp_path / "results"
    rs = [rec("01-a", "with", toks=100), rec("L1-proj", "with", toks=7000), rec("L2-other", "without", toks=50),
          rec("10-z", "without", toks=10)]
    write(out, rs)
    assert summ.main([str(out)]) == 0
    summary = (out / "SUMMARY.md").read_text()
    head = "### Long-project tasks (L1, L2, ...)"
    assert head in summary
    sections = {s.split("\n", 1)[0]: s for s in summary.split("### ")[1:]}
    long_sec = sections[head[4:]]
    assert "Runs: 2." in long_sec and "7,000" in long_sec
    assert "7,000" not in sections["Tasks 01–08 (built alongside the skill)"]
    assert "7,000" not in sections["Tasks 09–12 (held out)"]
    assert "Runs: 4." in sections["Overall"]
    # the order of sections: 01-08, 09-12, long, overall
    order = [summary.index(h) for h in ["Tasks 01–08", "Tasks 09–12", "Long-project tasks", "Overall"]]
    assert order == sorted(order)
