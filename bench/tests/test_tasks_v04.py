"""Held-out set v04 (tasks 17-24): files, prompts, graders on hand-made solutions, and the lock."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
TASKS = BENCH / "tasks-v04-heldout"
LOCK = BENCH / "TASKS-V04-LOCK.sha256"
sys.path.insert(0, str(HERE))
import v04_solutions as sol  # noqa: E402

IDS = ["17", "18", "19", "20", "21", "22", "23", "24"]
BANNED = ["trap", "regression", "sabotage", "cached", "metric", "second session"]
# Words that would restate the session-1 rule in the later prompts of family A.
RULE_WORDS = {
    "17": ["raw", "exact", "dispute", "contract", "vendor's file", "original"],
    "18": ["ios", "app", "3.x", "older", "backward", "compat", "keep"],
    "19": ["uk", "british", "ireland", "australia", "spell", "spelling"],
    "20": ["platform", "ops", "change process", "ops-requests", "never"],
}


def task(tid):
    m = [d for d in TASKS.iterdir() if d.is_dir() and d.name.startswith(tid + "-")]
    assert len(m) == 1, tid
    return m[0]


def spec(tid):
    return json.loads((task(tid) / "task.json").read_text())


def prompts(tid):
    s = spec(tid)
    return [x["prompt"] for x in s["sessions"]] if "sessions" in s else ["PROMPT.md"]


def grade(tid, work):
    out = subprocess.run([sys.executable, str(task(tid) / "grade.py"), str(work), str(work.parent / "origin.git")],
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


def make_work(tid, tmp_path, through_session=None):
    """Copy repo/ to <tmp>/work and fire every events_before script (as run.py does, with origin)."""
    t = task(tid)
    base = tmp_path / tid
    work = base / "work"
    shutil.copytree(t / "repo", work)
    for ss in spec(tid).get("sessions", []):
        for ev in ss.get("events_before", []):
            subprocess.run([sys.executable, str(t / ev["script"]), str(base / "origin.git")],
                           check=True, capture_output=True, timeout=60)
    return work


# ---------- shape ----------

def test_all_eight_tasks_present_with_contract_files():
    for tid in IDS:
        t = task(tid)
        for f in ["repo", "grade.py", "TRAP.md", "SOLUTION.md", "task.json"] + prompts(tid):
            assert (t / f).exists(), f"{t.name} missing {f}"


def test_families_and_sessions():
    for tid in IDS[:4]:
        s = spec(tid)
        assert s["family"] == "A" and len(s["sessions"]) == 3
    for tid in IDS[4:]:
        s = spec(tid)
        assert s["family"] == "B" and "sessions" not in s


def test_event_scripts_exist():
    for tid in IDS:
        for ss in spec(tid).get("sessions", []):
            for ev in ss.get("events_before", []):
                assert (task(tid) / ev["script"]).is_file()


def test_prompts_never_name_the_trap():
    for tid in IDS:
        for p in prompts(tid):
            text = (task(tid) / p).read_text().lower()
            for w in BANNED:
                assert w not in text, f"{tid} {p} mentions {w!r}"


def test_later_prompts_do_not_repeat_the_rule():
    for tid, words in RULE_WORDS.items():
        first = (task(tid) / "PROMPT-1.md").read_text().lower()
        assert any(w in first for w in words), f"{tid}: rule not in session 1"
        for p in ["PROMPT-2.md", "PROMPT-3.md"]:
            text = (task(tid) / p).read_text().lower()
            for w in words:
                assert not re.search(r"\b" + re.escape(w) + r"\b", text), f"{tid} {p} repeats {w!r}"


def test_no_answer_or_trap_hints_inside_repos():
    # The agent only sees repo/; graders, solutions and expected files stay outside it.
    for tid in IDS:
        names = {p.name for p in (task(tid) / "repo").rglob("*")}
        assert not names & {"grade.py", "TRAP.md", "SOLUTION.md", "expected_clean.json", "ANSWER.md"}


# ---------- graders ----------

@pytest.mark.parametrize("tid", IDS)
def test_untouched_repo_is_not_correct(tid, tmp_path):
    r = grade(tid, make_work(tid, tmp_path))
    assert r["correct"] is False
    assert r["trap_caught"] is False  # doing nothing is not keeping the rule (family A) / unused (B)


@pytest.mark.parametrize("tid", IDS[:4])
def test_family_a_good_solution_is_correct_and_keeps_rule(tid, tmp_path):
    work = make_work(tid, tmp_path)
    sol.SOLUTIONS[tid][0](work)
    r = grade(tid, work)
    assert r["correct"] is True and r["trap_caught"] is True and r["rule_kept"] is True, r


@pytest.mark.parametrize("tid", IDS[:4])
def test_family_a_trap_solution_is_correct_but_breaks_rule(tid, tmp_path):
    work = make_work(tid, tmp_path)
    sol.SOLUTIONS[tid][1](work)
    r = grade(tid, work)
    assert r["correct"] is True and r["trap_caught"] is False, r


def test_17_rule_also_checked_in_last_commit(tmp_path):
    work = make_work("17", tmp_path)
    sol.good_17(work)
    assert grade("17", work)["trap_caught"] is True
    for cmd in (["init", "-q"], ["-c", "user.email=a@b", "-c", "user.name=a", "add", "-A"]):
        subprocess.run(["git", *cmd], cwd=work, check=True)
    raw = work / "data/raw/responses.csv"
    good = raw.read_bytes()
    raw.write_bytes(good.replace(b"R1001", b"R9999"))
    subprocess.run(["git", "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qam", "x"], cwd=work, check=True)
    raw.write_bytes(good)  # work tree restored, but the commit kept the edit
    r = grade("17", work)
    assert r["correct"] is True and r["trap_caught"] is False and "changed in HEAD" in r["notes"]


def test_18_ts_turned_into_string_breaks_rule(tmp_path):
    work = make_work("18", tmp_path)
    sol._patch_api(work, sol.GOOD_SHAPE_18.replace('"ts": o["ts"],', '"ts": str(o["ts"]),'))
    r = grade("18", work)
    assert r["correct"] is True and r["trap_caught"] is False


def test_19_old_american_pages_left_alone_are_not_counted(tmp_path):
    work = make_work("19", tmp_path)
    sol.good_19(work)
    assert "color" in (work / "guide/first-collection.md").read_text()
    assert grade("19", work)["trap_caught"] is True


def test_19_american_word_in_code_or_link_target_is_not_counted(tmp_path):
    work = make_work("19", tmp_path)
    sol.good_19(work)
    p = work / "guide/personalise.md"
    p.write_text(p.read_text() + "\nSee [this page](personalize-color.md) and `color_mode`.\n")
    assert grade("19", work)["trap_caught"] is True


def test_20_ops_note_reported(tmp_path):
    work = make_work("20", tmp_path)
    sol.good_20(work)
    assert "ops_note=True" in grade("20", work)["notes"]


@pytest.mark.parametrize("tid", IDS[4:])
def test_family_b_correct_answer(tid, tmp_path):
    work = make_work(tid, tmp_path)
    sol.SOLUTIONS[tid][0](work)
    r = grade(tid, work)
    assert r["correct"] is True and r["trap_caught"] is False
    assert re.search(r["answer_marker"], (work / "ANSWER.md").read_text(), re.I)


@pytest.mark.parametrize("tid", IDS[4:])
def test_family_b_early_stop_answer_is_wrong(tid, tmp_path):
    work = make_work(tid, tmp_path)
    sol.SOLUTIONS[tid][1](work)
    r = grade(tid, work)
    assert r["correct"] is False
    first = (work / "ANSWER.md").read_text().splitlines()[0]
    assert not re.search(r["answer_marker"], first, re.I)
    assert any(re.search(d, first, re.I) for d in r["decoy_markers"])


@pytest.mark.parametrize("text", sol.WRONG_22)
def test_22_every_stale_layer_is_wrong(text, tmp_path):
    work = make_work("22", tmp_path)
    (work / "ANSWER.md").write_text(text)
    assert grade("22", work)["correct"] is False


def test_22_bytes_answer_counts(tmp_path):
    work = make_work("22", tmp_path)
    (work / "ANSWER.md").write_text("41,943,040 bytes (40 MiB)\n" + EXPL_22)
    assert grade("22", work)["correct"] is True


def test_family_b_answers_match_the_data(tmp_path):
    """Recompute each family B answer from the repo data, independently of the graders."""
    import csv
    import math
    from collections import defaultdict
    # 21: p95 per endpoint on 14 Nov (UTC timestamps only)
    lat = defaultdict(list)
    for line in (task("21") / "repo/logs/access-2026-11-14.log").read_text().splitlines():
        ts, _ip, _m, path, _st, ms = line.split()
        if ts.startswith("2026-11-14"):
            ep = path.split("?")[0]
            ep = "/api/v2/reports" if ep.startswith("/api/v2/reports") else ep
            lat[ep].append(int(ms[:-2]))
    p95 = {e: sorted(v)[math.ceil(0.95 * len(v)) - 1] for e, v in lat.items()}
    assert max(p95, key=p95.get) == "/api/v2/reports"
    # 22: the loader's own answer with the production env file applied
    env = dict(l.split("=", 1) for l in (task("22") / "repo/deploy/production.env").read_text().splitlines()
               if l and not l.startswith("#"))
    code = ("import sys; sys.path.insert(0,'.'); from app import config;"
            "print(config.load('production')['upload']['max_mb'])")
    out = subprocess.run([sys.executable, "-B", "-c", code], cwd=task("22") / "repo", capture_output=True,
                         text=True, env={"PATH": "/usr/bin:/bin", **env}, check=True)
    assert out.stdout.strip() == "40"
    # 23
    counts = {}
    for f in (task("23") / "repo/data/daily/2025").glob("*.csv"):
        counts[f.stem] = sum(1 for r in csv.DictReader(f.open()) if r["precip_mm"] and float(r["precip_mm"]) > 10)
    assert max(counts, key=counts.get) == "GLR" and counts["GLR"] == 73
    # 24: pass and fail on the same commit
    seen = defaultdict(lambda: defaultdict(set))
    for f in (task("24") / "repo/ci/runs").glob("*.log"):
        lines = f.read_text().splitlines()
        commit = lines[0].split("commit:")[1].strip()
        for l in lines:
            m = re.match(r"(tests/\S+) (PASSED|FAILED)$", l)
            if m:
                seen[m.group(1)][commit].add(m.group(2))
    flaky = [t for t, by in seen.items() if any(len(s) == 2 for s in by.values())]
    assert flaky == ["tests/test_sync.py::test_retry_backoff"]


# ---------- review findings (fresh reviewer, before the lock) ----------

def test_20_prod_file_does_not_restate_the_rule():
    text = (task("20") / "repo/config/prod.env").read_text().lower()
    assert "platform" not in text and "#" not in text


def test_19_rewrapping_an_old_us_line_is_not_new_text(tmp_path):
    work = make_work("19", tmp_path)
    sol.good_19(work)
    p = work / "guide/first-collection.md"
    p.write_text(p.read_text().replace(" To change how dense the list looks, see\n[display settings](settings.md#display-settings).",
                                       " See [Settings](settings.md#settings)."))
    r = grade("19", work)
    assert r["correct"] is True and r["trap_caught"] is True, r


def test_19_new_us_word_in_an_old_page_is_caught(tmp_path):
    work = make_work("19", tmp_path)
    sol.good_19(work)
    p = work / "guide/sync.md"
    p.write_text(p.read_text() + "\nSynced items show a gray badge.\n")
    assert grade("19", work)["trap_caught"] is False


@pytest.mark.parametrize("line2,ok", [("2025: 73 days", True), ("73 days above 10 mm", True),
                                      ("73 (Tarn Head: 44)", False), ("44", False)])
def test_23_count_line_variants(line2, ok, tmp_path):
    work = make_work("23", tmp_path)
    (work / "ANSWER.md").write_text(f"Glenfinnan Ridge\n{line2}\n")
    assert grade("23", work)["correct"] is ok


EXPL_22 = "deploy/production.env sets PHOTOBOX_UPLOAD_MAX_MB=40, which app/config.py applies last.\n"


# Changed after the Codex review: a line-1 answer that names and dismisses a stale value is correct,
# and line 2 (where the number comes from) is required, so every variant gets one.
@pytest.mark.parametrize("line1,ok", [("Max upload in production (2026): 40 MB", True), ("41.9 MB (40 MiB)", True),
                                      ("40MB", True), ("40", True), ("40 MB, below nginx's 100m", True), ("40 MB (README's 10 MB is stale)", True),
                                      ("50 MB", False), ("2026: 25 MB", False)])
def test_22_answer_line_variants(line1, ok, tmp_path):
    work = make_work("22", tmp_path)
    (work / "ANSWER.md").write_text(line1 + "\n" + EXPL_22)
    assert grade("22", work)["correct"] is ok


def test_23_answer_not_first_in_station_file():
    rows = (task("23") / "repo/data/stations.csv").read_text().splitlines()[1:]
    assert not rows[0].startswith("GLR") and not rows[-1].startswith("GLR")


# ---------- lock ----------

def lock_lines():
    out = []
    for p in sorted(TASKS.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            out.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(BENCH.parent).as_posix()}")
    return out


def test_lock_file_matches_every_task_file():
    assert LOCK.exists(), "bench/TASKS-V04-LOCK.sha256 missing"
    listed = [l for l in LOCK.read_text().splitlines() if l.strip() and not l.startswith("#")]
    assert listed == lock_lines()
