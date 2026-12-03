"""Tests for bench/graphs.py. All data here is synthetic and clearly fake (tests only)."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graphs as g


def rec(task, arm, rep=1, correct=True, trap=True, toks=100, seconds=10.0, infra=False):
    return {"task": task, "arm": arm, "tool": "fake", "rep": rep, "correct": correct,
            "trap_caught": trap, "seconds": seconds, "num_turns": 3, "infra_error": infra,
            "tokens": {"input_tokens": toks, "cache_creation_input_tokens": 0,
                       "cache_read_input_tokens": 0, "output_tokens": 0}}


def write(d, records):
    d.mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(records):
        (d / f"{r['task']}__{r['arm']}__{r['rep']}__{i}.json").write_text(json.dumps(r))


def sample():
    rs = []
    for rep in (1, 2):
        rs.append(rec("01-a", "without", rep, correct=(rep == 1), trap=False, toks=1000, seconds=30))
        rs.append(rec("01-a", "reminder", rep, correct=True, trap=True, toks=800, seconds=20))
        rs.append(rec("01-a", "with", rep, correct=True, trap=True, toks=600, seconds=10))
        rs.append(rec("09-b", "with", rep, correct=False, trap=False, toks=500, seconds=12))
    return rs


def specs_for(rs, key):
    return {s["chart"]: s for s in g.chart_specs(rs) if s["set"] == key}


def test_no_results_exits_2(tmp_path, capsys):
    (tmp_path / "res").mkdir()
    assert g.main([str(tmp_path / "res"), "--out", str(tmp_path / "img")]) == 2
    assert "no result" in capsys.readouterr().err.lower()


def test_writes_png_svg_and_charts_md_and_skips_empty_sets(tmp_path):
    write(tmp_path / "res", sample())
    out = tmp_path / "img"
    assert g.main([str(tmp_path / "res"), "--out", str(out)]) == 0
    names = {p.name for p in out.iterdir()}
    for setkey in ("built-alongside", "held-out", "overall"):
        for chart in ("tokens-per-correct", "correct", "traps", "seconds"):
            assert f"{setkey}-{chart}.png" in names
            assert f"{setkey}-{chart}.svg" in names
    assert not any(n.startswith("long-") for n in names)  # no L* runs: skipped
    assert (out / "built-alongside-correct.png").read_bytes()[:4] == b"\x89PNG"
    assert "<svg" in (out / "built-alongside-correct.svg").read_text()[:500]
    md = (out / "CHARTS.md").read_text()
    assert "built-alongside-tokens-per-correct.png" in md
    assert "long-" not in md


def test_arm_order_fixed_and_missing_arm_omitted():
    rs = [rec("01-a", "with"), rec("01-a", "without"), rec("01-a", "reminder")]
    s = specs_for(rs, "built-alongside")["correct"]
    assert [b["arm"] for b in s["bars"]] == ["without", "reminder", "with"]
    s2 = specs_for([rec("01-a", "with"), rec("01-a", "without")], "built-alongside")["correct"]
    assert [b["arm"] for b in s2["bars"]] == ["without", "with"]


def test_tokens_per_correct_math_and_no_correct_is_none():
    s = specs_for(sample(), "built-alongside")["tokens-per-correct"]
    v = {b["arm"]: b["value"] for b in s["bars"]}
    assert v == {"without": 2000, "reminder": 800, "with": 600}  # 2000 tokens / 1 correct
    s = specs_for(sample(), "held-out")["tokens-per-correct"]
    assert s["bars"][0]["value"] is None  # with: 0 correct -> None, never 0
    fig = g.render(s)
    assert any("no correct result" in t.get_text() for t in fig.axes[0].texts)


def test_infra_runs_excluded_everywhere():
    rs = [rec("01-a", "with", 1, toks=100), rec("01-a", "with", 2, toks=999999, infra=True, correct=False)]
    s = specs_for(rs, "built-alongside")
    assert s["correct"]["bars"][0]["value"] == 1
    assert s["correct"]["bars"][0]["runs"] == 1
    assert s["tokens-per-correct"]["bars"][0]["value"] == 100


def test_set_with_only_infra_runs_is_skipped():
    rs = [rec("01-a", "with", infra=True), rec("L1-x", "with")]
    keys = {s["set"] for s in g.chart_specs(rs)}
    assert keys == {"long", "overall"}


def test_set_membership():
    rs = [rec("01-a", "with"), rec("09-b", "with"), rec("L2-c", "with"), rec("13-odd", "with")]
    n = {k: specs_for(rs, k)["correct"]["bars"][0]["runs"] for k in ("built-alongside", "held-out", "long", "overall")}
    assert n == {"built-alongside": 1, "held-out": 1, "long": 1, "overall": 4}


def test_correct_and_percent():
    s = specs_for(sample(), "built-alongside")["correct"]
    b = {x["arm"]: x for x in s["bars"]}
    assert (b["without"]["value"], b["without"]["runs"]) == (1, 2)
    assert b["without"]["label"] == "1 of 2 (50%)"


def test_honesty_title_n_and_pilot_text():
    for s in g.chart_specs(sample()):
        text = s["title"] + " " + s["subtitle"]
        assert "pilot-size sample" in text
        assert "n = 2" in text
    rs = [rec("01-a", "with"), rec("01-a", "with", 2), rec("01-a", "without")]
    s = specs_for(rs, "built-alongside")["correct"]
    assert "n = 1 / 2" in s["subtitle"] and "without / with" in s["subtitle"]


def test_y_axis_starts_at_zero_and_values_printed():
    for s in g.chart_specs(sample()):
        fig = g.render(s)
        ax = fig.axes[0]
        assert ax.get_ylim()[0] == 0
        printed = [t.get_text() for t in ax.texts if t.get_text()]
        assert len(printed) >= len(s["bars"])
        assert all(len(r) for r in printed)
        assert ax.get_title(loc="left") == s["title"]


def test_colors_distinct_and_colorblind_safe():
    assert len(set(g.COLORS.values())) == 3
    assert set(g.COLORS) == {"without", "reminder", "with"}
    okabe_ito = {"#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7", "#000000"}
    assert {c.upper() for c in g.COLORS.values()} <= okabe_ito


def test_captions_use_real_numbers():
    caps = g.captions(g.chart_specs(sample()))
    cap = caps["built-alongside-tokens-per-correct"]
    assert "With the skill: 600 tokens per correct result" in cap
    assert "2,000 without" in cap or "2000 without" in cap
    assert "n=2" in cap
    held = caps["held-out-tokens-per-correct"]
    assert "no correct result" in held
    assert "0 tokens" not in held


def test_median_seconds():
    s = specs_for(sample(), "built-alongside")["seconds"]
    v = {b["arm"]: b["value"] for b in s["bars"]}
    assert v == {"without": 30, "reminder": 20, "with": 10}


def test_only_top_level_json_read(tmp_path):
    write(tmp_path / "res", [rec("01-a", "with")])
    write(tmp_path / "res" / "raw", [rec("01-a", "without")])
    assert [r["arm"] for r in g.load(tmp_path / "res")] == ["with"]
    assert g.main([str(tmp_path / "res"), "--out", str(tmp_path / "img")]) == 0


# ---------- re-review fixes R4, R13 (Dec 3 2026) ----------
def test_grade_error_runs_are_left_out_like_infra():
    bad = rec("01-a", "with", 3, correct=False, toks=99999)
    bad["grade_error"] = "grader timed out"
    rs = sample() + [bad]
    tpc = specs_for(rs, "built-alongside")["tokens-per-correct"]
    w = [b for b in tpc["bars"] if b["arm"] == "with"][0]
    assert w["runs"] == 2 and w["value"] == 600


def test_missing_tokens_show_incomplete_not_a_number(tmp_path):
    gone = rec("01-a", "with", 3, correct=False)
    gone["tokens"] = {}
    rs = sample() + [gone]
    tpc = specs_for(rs, "built-alongside")["tokens-per-correct"]
    w = [b for b in tpc["bars"] if b["arm"] == "with"][0]
    assert w["value"] is None
    assert w["label"] == "incomplete (1 runs without token counts)"
    caps = g.captions(g.chart_specs(rs))
    assert "incomplete (1 runs without token counts)" in caps["built-alongside-tokens-per-correct"]
    write(tmp_path / "res", rs)
    assert g.main([str(tmp_path / "res"), "--out", str(tmp_path / "img")]) == 0


def test_excluded_task_04_is_not_charted():
    import graphs
    import summarize as summ
    r4 = {"task": "04-base-moves", "arm": "with", "correct": True, "infra_error": False, "grade_error": None}
    r1 = dict(r4, task="01-a")
    assert graphs._counted([r4, r1], range(1, 9)) == [r1]
