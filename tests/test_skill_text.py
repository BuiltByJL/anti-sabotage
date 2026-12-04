import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "anti-sabotage"   # AGENTS.md and evals/ stay at the repo root
sys.path.insert(0, str(SKILL / "scripts"))
import anti_sabotage as sl  # noqa: E402


def _frontmatter():
    try:
        import yaml
    except ImportError:
        pytest.fail("PyYAML is needed to check SKILL.md frontmatter: pip install -e '.[test]' (or pip install pyyaml)")
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\n"), "SKILL.md must start with a --- frontmatter line"
    raw = text[4:].split("\n---\n", 1)[0]
    return yaml.safe_load(raw)


# Keys Claude Code and the Agent Skills format document for SKILL.md frontmatter.
KNOWN_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools", "version",
              "argument-hint", "when_to_use", "disable-model-invocation", "user-invocable", "model"}


def test_skill_frontmatter_is_valid_yaml():
    meta = _frontmatter()
    assert isinstance(meta, dict), f"frontmatter is not a mapping: {meta!r}"
    assert meta.get("name") == "anti-sabotage"
    desc = meta.get("description")
    assert isinstance(desc, str) and desc.startswith("Use when")
    assert len(desc) <= 1024
    assert set(meta) <= KNOWN_KEYS, f"unknown frontmatter keys: {set(meta) - KNOWN_KEYS}"


def test_skill_length():
    assert len((SKILL / "SKILL.md").read_text(encoding="utf-8").splitlines()) <= 200


def test_pyproject_has_a_test_extra_with_pyyaml():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    try:
        import tomllib  # Python 3.11+
    except ImportError:  # 3.10: read the one line
        assert "[project.optional-dependencies]" in text and 'test = ["pytest", "pyyaml"]' in text
        return
    test = tomllib.loads(text)["project"]["optional-dependencies"]["test"]
    assert "pytest" in test and "pyyaml" in test


CORE_MD = SKILL / "core.md"


def test_core_md_is_the_tiny_always_on_core():
    # Printed at every session start and re-read on every turn: at most 40 words, two points only.
    assert CORE_MD.is_file(), "skills/anti-sabotage/core.md is missing"
    text = CORE_MD.read_text(encoding="utf-8")
    assert len(text.split()) <= 40, len(text.split())
    assert text.startswith("anti-sabotage:")
    assert "{check}" not in text and "checker" not in text.lower()
    flat = " ".join(text.split())
    for phrase in ["stop and report", "my answer would change if X", "Run the tests before saying done",
                   "say what you did not check"]:
        assert phrase in flat, phrase
    assert len(_core_points()) == 2


def _core_points() -> list:
    """The numbered points of core.md, without their numbers."""
    return [" ".join(l.split()[1:]) for l in CORE_MD.read_text(encoding="utf-8").splitlines()
            if l[:1].isdigit() and l[1:3] == ". "]


def test_core_md_points_are_the_always_on_rules_of_skill_and_agents():
    for f in ("SKILL.md", "AGENTS.md"):
        text = " ".join(((ROOT if f == "AGENTS.md" else SKILL) / f).read_text(encoding="utf-8").split())
        text = text.replace("**", "")
        for point in _core_points():
            assert point in text, (f, point)


def test_the_checker_is_optional_in_skill_and_agents():
    for f in ("SKILL.md", "AGENTS.md"):
        text = " ".join(((ROOT if f == "AGENTS.md" else SKILL) / f).read_text(encoding="utf-8").split())
        assert "The checker is optional" in text, f
        sentence = text.split("The checker is optional", 1)[1].split(".", 1)[0]
        assert "when the user asks" in sentence and "publish" in sentence, (f, sentence)


def test_skill_body_word_budget():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    body = text.split("\n---\n", 1)[1]
    assert len(body.split()) <= 300  # v0.4: tiny always-on core


def test_agents_md_points_to_the_installed_guide_and_skips_repeat_setup():
    text = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
    # v0.4.1: setup is one `check init` (it refuses a second run); the files are copied at install, not at setup.
    assert "skip it if `.anti-sabotage/state.json` already exists" in text
    assert "`.anti-sabotage/references/on-demand.md`" in text


def test_agents_md_reads_only_the_saved_rules_at_session_start():
    text = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
    assert "At session start, read only the saved rules" in text
    assert "`.anti-sabotage/rules.md`" in text and "`.anti-sabotage/requests.md`" in text
    assert "not the whole" in text  # the raw message log can be long: read its rule lines, not all of it
    assert 'check rules add "' in text  # no hook outside Claude Code: record a rule when it is given
    assert "Nothing is captured automatically here" in text


def test_agents_md_keeps_small_jobs_out_of_setup():
    text = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
    assert "Small jobs run no setup" in text
    setup = text.split("**Setup", 1)[1].split("**", 2)[1]  # the sentence after the bold Setup label
    assert "only when the user asks" in setup and "publish" in setup, setup
    assert not re.search(r"(every|each) (job|task|session)[^.]*(setup|init)|(setup|init)[^.]*(every|each) "
                         r"(job|task|session)", text, re.IGNORECASE)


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
    assert len(rules("SKILL.md")) == 3  # v0.4 core: standing rules, tests before done, stop when answered


CORE = ["Re-read them before anything that cannot be undone", "Run the tests before saying done",
        "say what you did not check", "stop and report", "my answer would change if X"]


def test_the_core_is_in_both_always_loaded_files():
    for f in ("SKILL.md", "AGENTS.md"):
        text = " ".join(((ROOT if f == "AGENTS.md" else SKILL) / f).read_text(encoding="utf-8").split())
        for phrase in CORE:
            assert phrase in text, (f, phrase)


def test_heavy_checks_are_on_demand_and_the_skill_points_there():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert "references/on-demand.md" in text and "Small jobs run no setup" in text
    body = " ".join(text.split("\n---\n", 1)[1].split())
    assert "start of long" not in body  # references are read at a named gate or when asked, not at startup
    ref = (SKILL / "references/on-demand.md").read_text(encoding="utf-8")
    for word in ["check init", "check drift", "check git", "check compare", "check done --final",
                 "reviewer-brief.md", "check constraint", "check sweep", "Dead ends"]:
        assert word in ref, word


def test_readme_says_capture_is_automatic_only_in_claude_code():
    text = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
    assert "automatic only in Claude Code" in text


def test_no_personal_or_bench_details():
    banned = ["Jayden", "PC-Farm", "research-farm", "Lafazan", "JLFinance", "account B",
              "bench/", "TRAP.md", "straight-line", "straightline"]
    files = ["SKILL.md", "AGENTS.md", "templates/LEDGER.md", "templates/reviewer-brief.md",
             "references/when-to-check.md", "references/on-demand.md"]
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
    assert PUSH_RULE in _frontmatter()["description"]
    agents = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
    assert PUSH_RULE in agents


def test_kept_protections_are_still_stated():
    text = (SKILL / "references/on-demand.md").read_text(encoding="utf-8")
    for phrase in ["Keep the user's limits", "Freeze the target", "A report is not proof", "Every fact traces"]:
        assert phrase in text


def test_reviewer_brief_is_narrow():
    text = (SKILL / "templates/reviewer-brief.md").read_text(encoding="utf-8")
    assert "At most 4 tool calls" in text
    assert "Do not review LEDGER.md" in text and "checker's source" in text
    assert "bookkeeping" in text


def test_agents_md_word_budget():
    assert len((ROOT / "AGENTS.md").read_text(encoding="utf-8").split()) <= 200


TEXT_FILES = ["SKILL.md", "core.md", "AGENTS.md", "references/on-demand.md", "references/when-to-check.md",
              "templates/LEDGER.md", "templates/reviewer-brief.md"]


def _read(f):
    return ((ROOT if f == "AGENTS.md" else SKILL) / f).read_text(encoding="utf-8")


def test_no_words_that_claim_intent():
    for f in TEXT_FILES:
        low = _read(f).lower()
        for word in ["on purpose", "deliberately", "lazy", "cheat"]:
            assert word not in low, f"{f} contains {word!r}"


def test_capture_is_said_to_be_automatic_only_in_claude_code():
    for f in ["SKILL.md", "AGENTS.md", "references/on-demand.md", "references/when-to-check.md"]:
        text = " ".join(_read(f).split())
        assert "shown at session start" not in text or "In Claude Code" in text, f
        assert "In Claude Code" in text or "only in Claude Code" in text, f
        assert "Codex" in text or "Nothing is captured automatically here" in text, f


def test_reviewer_re_review_is_disclosed():
    for f in ["references/on-demand.md", "references/when-to-check.md", "templates/reviewer-brief.md"]:
        text = " ".join(_read(f).split())
        assert "each review is another model call" in text, f
        assert "at most once" not in text, f


# Claims the texts must not make: results nobody measured, or promises the tool cannot keep.
CLAIM_PHRASES = ["proven", "saves tokens", "catches mistakes", "benchmark", "tests show", "% fewer", "v0.3",
                 "won ", "beat"]
CLAIM_PATTERNS = [
    r"\bcatch(?:es|ing)?\s+(?:them|it|all|every|mistakes?|errors?|bugs?|problems?|issues?)\b",
    r"\b(?:save|saves|saving|saved)\s+(?:\w+\s+){0,2}tokens?\b",
    r"\bproven\b",
    r"\bguarantee(?:s|d)?\b",
]


def claim_phrases(text: str) -> list:
    """The claim phrases found in text (case and line breaks ignored)."""
    low = " ".join(text.lower().split())
    found = [p for p in CLAIM_PHRASES if p in low]
    return found + [m.group(0) for pat in CLAIM_PATTERNS for m in re.finditer(pat, low)]


def test_no_claims_of_proven_savings_or_test_results():
    for f in TEXT_FILES:
        found = claim_phrases(_read(f))
        assert not found, f"{f} contains {found}"


# ---------- v0.4.1 text and metadata ----------

def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def test_core_md_does_not_name_the_checker():
    # v0.4.1: the checker is optional, so the always-on core does not send every test run through it.
    # The hook still fills {check} if a core uses it (test_v041_round3_hook.py).
    flat = _flat(CORE_MD)
    assert "{check}" not in flat and "check run" not in flat


RUN_GIT_NO_SETUP = "`check run` and `check git` work in any folder with no setup"


def test_always_on_text_says_run_and_git_need_no_setup():
    for f in ("SKILL.md", "AGENTS.md"):
        assert RUN_GIT_NO_SETUP in " ".join(_read(f).split()), f


def test_agents_md_setup_is_check_init_not_the_copy():
    # check run and check rules add are always on, so the scripts must be there before setup: copied at install.
    text = " ".join(_read("AGENTS.md").split())
    assert "`check` = `python3 .anti-sabotage/scripts/anti_sabotage.py`" in text
    assert "copied there at install" in text
    setup = text.split("**Setup:**", 1)[1]
    assert "check init" in setup and "Copy the skill folder" not in setup, setup


def test_rule_pattern_limit_is_said_once_in_the_skill():
    body = " ".join(_read("SKILL.md").split("\n---\n", 1)[1].split())
    assert body.count("English") == 1
    sentence = body.split("English", 1)[1].split(".", 1)[0]
    assert "miss" in sentence, sentence
    assert 'check rules add "' in body


def _description(path: Path, plugin=False) -> str:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["plugins"][0]["description"] if plugin else data["description"]


def test_codex_plugin_description_does_not_claim_hooks():
    desc = _description(ROOT / ".codex-plugin/plugin.json")
    assert "hook" not in desc.lower(), desc
    assert "AGENTS.md" in desc, desc  # in Codex the agent reads and records the rules itself


def test_claude_plugin_descriptions_do_not_overclaim():
    for desc in (_description(ROOT / ".claude-plugin/plugin.json"),
                 _description(ROOT / ".claude-plugin/marketplace.json", plugin=True)):
        low = desc.lower()
        assert "show the rules" not in low and "keeps the user's standing rules" not in low, desc
        assert "look like rules" in low, desc  # the hook shows rule-like sentences; it can miss some


INSTALL = ROOT / "docs" / "INSTALL.md"


def _install_sections() -> dict:
    parts = INSTALL.read_text(encoding="utf-8").split("\n## ")[1:]
    return {p.split("\n", 1)[0]: " ".join(p.split()) for p in parts}


def test_install_says_capture_is_manual_outside_claude_code():
    assert "automatic only in Claude Code" in _flat(INSTALL)
    sections = _install_sections()
    outside = [h for h in sections if any(w in h for w in ("Codex", "Cursor", "Plain copy", "npx skills"))]
    assert len(outside) >= 3, list(sections)
    for h in outside:
        assert "capture is manual" in sections[h], h


def test_install_plain_copy_matches_agents_md():
    text = _flat(INSTALL)
    assert ".anti-sabotage/SKILL.md" not in text  # AGENTS.md no longer points there
    plain = next(v for h, v in _install_sections().items() if "Plain copy" in h)
    assert "`python3 .anti-sabotage/scripts/anti_sabotage.py`" in plain  # the same command AGENTS.md uses
    assert "at install" in plain and "check init" in plain, plain


def test_pyproject_version_equals_the_plugin_version():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version = "([^"]+)"', text, re.MULTILINE)
    assert m, "no version in pyproject.toml"
    for f in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json"):
        assert json.loads((ROOT / f).read_text(encoding="utf-8"))["version"] == m.group(1), f


def test_references_say_an_unreadable_test_count_is_could_not_check():
    for f in ("references/on-demand.md", "references/when-to-check.md"):
        text = " ".join(_read(f).split())
        assert "gave no readable count" not in text, f  # v0.4.1: no readable count is exit 2, not exit 1
        assert "even at exit 0" in text, f  # a failed test in the output fails even when the command exits 0


# ---------- v0.4.1 round 4: capture needs the plugin install; one repo name ----------

CAPTURE_FILES = ["SKILL.md", "AGENTS.md", "references/on-demand.md", "references/when-to-check.md"]


def _sentences(text: str) -> list:
    return re.split(r"(?<=[.!?])\s+", " ".join(text.split()))


@pytest.mark.parametrize("f", CAPTURE_FILES + ["docs/INSTALL.md"])
def test_in_claude_code_capture_is_said_to_need_the_plugin(f):
    # A skill-only install in Claude Code (npx skills add, or a .claude/skills copy) runs no hooks.
    text = INSTALL.read_text(encoding="utf-8") if f == "docs/INSTALL.md" else _read(f)
    for s in _sentences(text):
        if re.search(r"\bin Claude Code\b", s, re.IGNORECASE):
            assert "plugin" in s.lower(), (f, s)


@pytest.mark.parametrize("f", ["SKILL.md", "references/on-demand.md", "references/when-to-check.md"])
def test_skill_only_install_is_named_with_codex_and_cursor(f):
    flat = " ".join(_read(f).split())
    assert "skill-only install" in flat, f
    assert 'check rules add "' in flat or "check rules add`" in flat, f


def _says_session_start_rules(text: str) -> bool:
    return any(re.search(r"session start", s, re.IGNORECASE) and "check rules" in s for s in _sentences(text))


def test_when_to_read_the_rules_is_the_same_everywhere():
    assert _says_session_start_rules(" ".join(_read("SKILL.md").split("\n---\n", 1)[1].split())), "SKILL.md"
    assert _says_session_start_rules(_read("AGENTS.md")), "AGENTS.md"
    assert _says_session_start_rules(_description(ROOT / ".codex-plugin/plugin.json")), "codex manifest"
    for h, body in _install_sections().items():
        if any(w in h for w in ("Codex", "Plain copy", "npx skills")):
            assert _says_session_start_rules(body), h


def test_install_uses_one_repo_name():
    text = INSTALL.read_text(encoding="utf-8")
    owners = set(re.findall(r"\bJLFinance25/([\w.-]+)", text))
    assert owners == {"anti-sabotage"}, owners
    assert "`claude plugin marketplace add JLFinance25/anti-sabotage`" in text  # the shell form too
    for url in re.findall(r"github\.com/[\w./-]+", text):
        assert url.rstrip(".") == "github.com/JLFinance25/anti-sabotage", url
    rename = [ln for ln in text.splitlines() if "renamed" in ln]
    assert len(rename) == 1 and "anti-sabotage" in rename[0], rename
