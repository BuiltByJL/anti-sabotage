import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "anti-sabotage"   # AGENTS.md and evals/ stay at the repo root
sys.path.insert(0, str(SKILL / "scripts"))
import anti_sabotage as sl  # noqa: E402


def test_skill_frontmatter_and_length():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: anti-sabotage\ndescription: Use when")
    desc = text.split("description: ", 1)[1].split("\n", 1)[0]
    assert len(desc) <= 1024
    assert "Use when" in desc
    assert len(text.splitlines()) <= 200


def test_skill_body_word_budget():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    body = text.split("\n---\n", 1)[1]
    assert len(body.split()) <= 1300


def test_agents_md_points_to_the_installed_guide_and_skips_repeat_setup():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "The full guide is at `.anti-sabotage/SKILL.md`" in text
    assert "skip it if `.anti-sabotage/scripts/` already exists" in text


def test_ledger_template_has_no_hand_filled_locked_table():
    text = (SKILL / "templates/LEDGER.md").read_text(encoding="utf-8")
    assert "## Locked" not in text
    for section in ["## Goal", "## Constraints", "## Done when", "## Mode", "## Budget",
                    "## Claims", "## Dead ends", "## Open", "## Handoff"]:
        assert section in text


def test_agents_md_has_same_numbered_rules():
    def rules(f):
        return [l for l in ((ROOT if f == "AGENTS.md" else SKILL) / f).read_text(encoding="utf-8").splitlines()
                if l[:1].isdigit() and l[1:4] == ". *"]
    assert rules("SKILL.md") == rules("AGENTS.md")
    assert len(rules("SKILL.md")) == 8


def test_no_personal_or_bench_details():
    banned = ["Jayden", "PC-Farm", "research-farm", "Lafazan", "JLFinance", "account B",
              "bench/", "TRAP.md", "straight-line", "straightline"]
    files = ["SKILL.md", "AGENTS.md", "templates/LEDGER.md", "templates/reviewer-brief.md",
             "references/when-to-check.md"]
    for f in files:
        text = ((ROOT if f == "AGENTS.md" else SKILL) / f).read_text(encoding="utf-8")
        for word in banned:
            assert word not in text, f"{f} contains {word}"


def test_init_copies_the_ledger_template_exactly(tmp_path):
    template = SKILL / "templates/LEDGER.md"
    assert template.is_file()
    sl.init(tmp_path, base=None)
    assert (tmp_path / "LEDGER.md").read_bytes() == template.read_bytes()


def test_trigger_evals_shape():
    data = json.loads((ROOT / "evals/triggers.json").read_text(encoding="utf-8"))
    assert isinstance(data, (dict, list))


def test_init_falls_back_to_the_embedded_template(tmp_path, monkeypatch):
    monkeypatch.setattr(sl, "LEDGER_TEMPLATE", tmp_path / "missing.md")
    sl.init(tmp_path, base=None)
    text = (tmp_path / "LEDGER.md").read_text(encoding="utf-8")
    assert text == sl.LEDGER_FALLBACK
    assert "## Constraints" in text and "## Claims" in text


PUSH_RULE = "before any push or merge, fetch; if the base moved, integrate and re-test first"


def test_the_push_rule_is_in_the_always_loaded_text():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    desc = text.split("description: ", 1)[1].split("\n", 1)[0]
    assert PUSH_RULE in desc
    agents = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
    assert PUSH_RULE in agents


def test_kept_protections_are_still_stated():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for phrase in ["Keep the user's limits", "Freeze the target", "A report is not proof", "Every fact traces"]:
        assert phrase in text


def test_reviewer_brief_is_narrow():
    text = (SKILL / "templates/reviewer-brief.md").read_text(encoding="utf-8")
    assert "At most 4 tool calls" in text
    assert "Do not review LEDGER.md" in text and "checker's source" in text
    assert "bookkeeping" in text


def test_agents_md_word_budget():
    assert len((ROOT / "AGENTS.md").read_text(encoding="utf-8").split()) <= 700
