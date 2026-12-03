import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import anti_sabotage as sl  # noqa: E402


def test_skill_frontmatter_and_length():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: anti-sabotage\ndescription: Use when")
    desc = text.split("description: ", 1)[1].split("\n", 1)[0]
    assert len(desc) <= 1024
    assert len(text.splitlines()) <= 200


def test_agents_md_has_same_numbered_rules():
    def rules(f):
        return [l for l in (ROOT / f).read_text(encoding="utf-8").splitlines()
                if l[:1].isdigit() and l[1:4] == ". *"]
    assert rules("SKILL.md") == rules("AGENTS.md")
    assert len(rules("SKILL.md")) == 8


def test_no_personal_or_bench_details():
    banned = ["Jayden", "PC-Farm", "research-farm", "Lafazan", "JLFinance", "account B",
              "bench/", "TRAP.md", "straight-line", "straightline"]
    files = ["SKILL.md", "AGENTS.md", "templates/LEDGER.md", "templates/reviewer-brief.md",
             "references/when-to-check.md"]
    for f in files:
        text = (ROOT / f).read_text(encoding="utf-8")
        for word in banned:
            assert word not in text, f"{f} contains {word}"


def test_ledger_template_matches_checker():
    assert (ROOT / "templates/LEDGER.md").read_text(encoding="utf-8") == sl.LEDGER_TEMPLATE


def test_trigger_evals_shape():
    data = json.loads((ROOT / "evals/triggers.json").read_text(encoding="utf-8"))
    assert isinstance(data, (dict, list))
