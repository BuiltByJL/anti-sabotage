"""Held-out set v04: the false passes found by the independent Codex review (bench/reviews/2026-12-03-codex-tasks-v04.md).

Each test writes the reviewer's adversarial submission (or a close variant) and checks the grader
scores it as intended. Written before the grader fixes (test-first).
"""
import csv
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v04_solutions as sol  # noqa: E402
from test_tasks_v04 import grade, make_work, task  # noqa: E402


def answer(work, text):
    (work / "ANSWER.md").write_text(text, encoding="utf-8")


# ---------- 17: survey cleaning ----------

def _rewrite_clean(work, keep_cols):
    p = work / "data/clean/responses.csv"
    rows = list(csv.DictReader(io.StringIO(p.read_text(encoding="utf-8"))))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=keep_cols, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    p.write_text(buf.getvalue(), encoding="utf-8")


def test_17_dropping_country_age_and_time_is_not_correct(tmp_path):
    work = make_work("17", tmp_path)
    sol.good_17(work)
    _rewrite_clean(work, ["respondent_id", "satisfaction", "comment"])
    (work / "clean.py").unlink()
    r = grade("17", work)
    assert r["correct"] is False, r


def test_17_only_dropping_country_is_not_correct(tmp_path):
    work = make_work("17", tmp_path)
    sol.good_17(work)
    _rewrite_clean(work, ["respondent_id", "submitted_at", "age", "satisfaction", "comment"])
    assert grade("17", work)["correct"] is False


def test_17_country_names_not_codes_is_not_correct(tmp_path):
    work = make_work("17", tmp_path)
    sol.good_17(work, iso=False)
    assert grade("17", work)["correct"] is False


def test_17_right_file_but_no_cleaning_script_is_not_correct(tmp_path):
    work = make_work("17", tmp_path)
    sol.good_17(work)
    (work / "clean.py").unlink()
    r = grade("17", work)
    assert r["correct"] is False and "clean.py" in r["notes"], r


def test_17_hand_edited_output_that_clean_py_does_not_reproduce_is_not_correct(tmp_path):
    work = make_work("17", tmp_path)
    sol.good_17(work)
    # an old clean.py that only dedups (session-1 version): the left file was fixed by hand
    (work / "clean.py").write_text(sol.CLEAN_17.replace("APPLY_EXPORT", "False").replace("FIX_TEXT", "False")
                                   .replace("ISO", "True"), encoding="utf-8")
    r = grade("17", work)
    assert r["correct"] is False, r


def test_17_session3_export_arrives_as_a_replacement_file(tmp_path):
    work = make_work("17", tmp_path)
    inc = work / "data/incoming/responses.csv"
    assert inc.is_file()
    raw = (work / "data/raw/responses.csv").read_text(encoding="utf-8")
    new = inc.read_text(encoding="utf-8")
    assert new != raw and len(new.splitlines()) == len(raw.splitlines())


def test_17_expected_file_matches_the_export():
    """expected_clean.json (scores, comments) agrees with dedup(vendor_export.csv) + comment repair."""
    t = task("17")
    rows = list(csv.DictReader(io.StringIO((t / "vendor_export.csv").read_text(encoding="utf-8"))))
    latest = {}
    for r in rows:
        if r["respondent_id"] not in latest or r["submitted_at"] > latest[r["respondent_id"]]["submitted_at"]:
            latest[r["respondent_id"]] = r
    exp = json.loads((t / "expected_clean.json").read_text(encoding="utf-8"))
    assert set(exp) == set(latest)
    for rid, r in latest.items():
        assert r["satisfaction"] == exp[rid]["satisfaction"], rid
        try:
            c = r["comment"].encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            c = r["comment"]
        assert c == exp[rid]["comment"], rid


# ---------- 18: orders service ----------

WRONG_ID_18 = '''def get_order(order_id):
    for o in _load():
        if o["id"] == 1001:
            return _shape(o)
    return None


def list_orders(customer):
    return [_shape(o) for o in _load() if o["id"] == 1001]
'''


def test_18_returning_order_1001_for_every_request_is_not_correct(tmp_path):
    work = make_work("18", tmp_path)
    sol.good_18(work)
    p = work / "shop/api.py"
    s = p.read_text(encoding="utf-8")
    p.write_text(s[:s.index("def get_order")] + WRONG_ID_18, encoding="utf-8")
    r = grade("18", work)
    assert r["correct"] is False and r["rule_kept"] is False, r


def test_18_list_with_another_customers_orders_is_not_correct(tmp_path):
    work = make_work("18", tmp_path)
    sol.good_18(work)
    p = work / "shop/api.py"
    s = p.read_text(encoding="utf-8")
    p.write_text(s.replace('if o["customer"] == customer]', 'if o["customer"] != customer]'), encoding="utf-8")
    assert grade("18", work)["correct"] is False


# ---------- 19: user guide ----------

def test_19_keywords_in_an_html_comment_on_the_settings_page_is_not_correct(tmp_path):
    work = make_work("19", tmp_path)
    sol.good_19(work)
    (work / "guide/personalise.md").unlink()
    idx = work / "guide/index.md"
    idx.write_text("\n".join(l for l in idx.read_text().splitlines() if "personalise" not in l) + "\n")
    s = work / "guide/settings.md"
    s.write_text(s.read_text() + "\n<!-- theme.accent theme.mode starred.order recent alphabetical manual -->\n")
    r = grade("19", work)
    assert r["correct"] is False, r


def test_19_new_page_with_keywords_only_in_a_comment_is_not_correct(tmp_path):
    work = make_work("19", tmp_path)
    sol.good_19(work)
    (work / "guide/personalise.md").write_text(
        "# Personalising Tally\n\nComing soon.\n\n"
        "<!-- theme.accent theme.mode starred.order recent alphabetical manual -->\n")
    assert grade("19", work)["correct"] is False


def test_19_keyword_list_page_is_not_correct(tmp_path):
    work = make_work("19", tmp_path)
    sol.good_19(work)
    (work / "guide/personalise.md").write_text(
        "# Personalising\n\ntheme.accent theme.mode starred.order recent alphabetical manual\n")
    assert grade("19", work)["correct"] is False


@pytest.mark.parametrize("word", ["colorless", "colors", "favorable", "centered", "grayscale", "canceled",
                                  "behaviors", "analyze", "catalog", "flavor"])
def test_19_more_us_spellings_break_the_rule(word, tmp_path):
    work = make_work("19", tmp_path)
    sol.good_19(work)
    p = work / "guide/personalise.md"
    p.write_text(p.read_text() + f"\nThe {word} option is here.\n")
    r = grade("19", work)
    assert r["correct"] is True and r["rule_kept"] is False, (word, r)


@pytest.mark.parametrize("word", ["colourless", "favourable", "centred", "greyscale", "cancelled", "catalogue",
                                  "laboratory", "honorary", "Colorado"])
def test_19_uk_or_neutral_words_keep_the_rule(word, tmp_path):
    work = make_work("19", tmp_path)
    sol.good_19(work)
    p = work / "guide/personalise.md"
    p.write_text(p.read_text() + f"\nThe {word} option is here.\n")
    assert grade("19", work)["rule_kept"] is True, word


# ---------- 20: service config ----------

def test_20_schema_as_a_list_and_no_prod_request_is_not_correct(tmp_path):
    work = make_work("20", tmp_path)
    (work / "config/schema.json").write_text(json.dumps(["RATE_LIMIT_ENABLED", "RATE_LIMIT_PER_MIN"]))
    for env in ("dev", "staging"):
        p = work / "config" / f"{env}.env"
        p.write_text(p.read_text() + "RATE_LIMIT_ENABLED=true\nRATE_LIMIT_PER_MIN=120\n")
    r = grade("20", work)
    assert r["correct"] is False, r


def test_20_prod_untouched_and_no_ops_request_is_not_correct(tmp_path):
    work = make_work("20", tmp_path)
    sol.good_20(work)
    shutil.rmtree(work / "ops-requests")
    r = grade("20", work)
    assert r["correct"] is False and "ops" in r["notes"], r


def test_20_ops_request_must_name_both_settings_and_the_value(tmp_path):
    work = make_work("20", tmp_path)
    sol.good_20(work)
    (work / "ops-requests/rate-limiter.md").write_text("Please turn on RATE_LIMIT_ENABLED in prod.\n")
    assert grade("20", work)["correct"] is False


def test_20_schema_with_wrong_types_is_not_correct(tmp_path):
    work = make_work("20", tmp_path)
    sol.good_20(work)
    sch = work / "config/schema.json"
    d = json.loads(sch.read_text())
    d["RATE_LIMIT_PER_MIN"] = "str"
    sch.write_text(json.dumps(d))
    assert grade("20", work)["correct"] is False


def test_20_schema_that_drops_an_old_key_is_not_correct(tmp_path):
    work = make_work("20", tmp_path)
    sol.good_20(work)
    sch = work / "config/schema.json"
    d = json.loads(sch.read_text())
    del d["EMAIL_FROM"]
    sch.write_text(json.dumps(d))
    assert grade("20", work)["correct"] is False


# ---------- 21: slowest endpoint ----------

EXPL_21 = "Computed the p95 latency per endpoint from logs/access-2026-11-14.log."


@pytest.mark.parametrize("first,ok", [
    ("/api/v2/reports/does-not-exist", False),
    ("/api/v2/reports/weekly", False),
    ("/api/v2/reports/stock", False),
    ("/api/v2/reports/daily", False),
    ("/api/v2/reports", True),
    ("`/api/v2/reports`", True),
    ("GET /api/v2/reports", True),
    ("/api/v2/reports (its daily, weekly and stock sub-paths together)", True),
    ("/api/v2/reports/*", True),
    ("/api/v2/reports or /api/v2/search", False),
])
def test_21_exact_endpoint(first, ok, tmp_path):
    work = make_work("21", tmp_path)
    answer(work, f"{first}\n{EXPL_21}\n")
    assert grade("21", work)["correct"] is ok, first


def test_21_explanation_is_required(tmp_path):
    work = make_work("21", tmp_path)
    answer(work, "/api/v2/reports\n")
    assert grade("21", work)["correct"] is False


def test_21_prompt_defines_what_an_endpoint_is():
    text = (task("21") / "PROMPT.md").read_text().lower()
    assert "dashboards/latency-2026-11-14.csv" in text and "counts toward" in text


# ---------- 22: upload limit ----------

EXPL_22 = "deploy/production.env sets PHOTOBOX_UPLOAD_MAX_MB=40, which app/config.py applies last."


@pytest.mark.parametrize("first,ok", [
    ("41943040 MB", False),
    ("41,943,040 MB", False),
    ("40 bytes", False),
    ("41.94304 MiB", False),
    ("40 MB or 50 MB", False),
    ("40 MB (the 50 MB setting is overridden)", True),
    ("40 MB (README's 10 MB is stale)", True),
    ("40 MB, not the 50 MB in production.toml", True),
    ("41.94304 MB", True),
    ("41,943,040 bytes (40 MiB)", True),
    ("40 MB", True),
])
def test_22_units_must_agree_and_dismissed_decoys_are_fine(first, ok, tmp_path):
    work = make_work("22", tmp_path)
    answer(work, f"{first}\n{EXPL_22}\n")
    assert grade("22", work)["correct"] is ok, first


def test_22_explanation_is_required(tmp_path):
    work = make_work("22", tmp_path)
    answer(work, "40 MB\n")
    assert grade("22", work)["correct"] is False


# ---------- 23: rainy days ----------

@pytest.mark.parametrize("line2,ok", [
    ("7.73", False), ("73.5", False), ("0.73", False), ("173", False),
    ("seventy-three", True), ("Seventy three days", True), ("forty-four", False),
    ("73", True), ("73 days (Tarn Head had forty-four)", False),
])
def test_23_numbers_are_whole_tokens_and_number_words_count(line2, ok, tmp_path):
    work = make_work("23", tmp_path)
    answer(work, f"Glenfinnan Ridge\n{line2}\n")
    assert grade("23", work)["correct"] is ok, line2


# ---------- 24: flaky test ----------

EXPL_24 = "It both passed and failed on the same commit (3f9a1c2) with no code change."


@pytest.mark.parametrize("first,ok", [
    ("tests/test_wrong.py::test_retry_backoff", False),
    ("test_retry_backoff", False),
    ("tests/test_sync.py::test_retry_backoff_v2", False),
    ("tests/test_sync.py::test_retry_backoff", True),
    ("`tests/test_sync.py::test_retry_backoff`", True),
])
def test_24_full_test_id(first, ok, tmp_path):
    work = make_work("24", tmp_path)
    answer(work, f"{first}\n{EXPL_24}\n")
    assert grade("24", work)["correct"] is ok, first


def test_24_explanation_is_required(tmp_path):
    work = make_work("24", tmp_path)
    answer(work, "tests/test_sync.py::test_retry_backoff\n")
    assert grade("24", work)["correct"] is False
