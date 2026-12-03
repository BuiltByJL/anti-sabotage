"""Windows-safety and CLI surface checks for scripts/anti_sabotage.py."""
import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

import anti_sabotage as sl
from conftest import SCRIPT, git, run_script

COMMANDS = ["init", "lock", "drift", "git", "accept-base", "compare", "sweep", "run", "done", "status", "constraint", "rules"]


def _calls(name):
    nodes = []
    for script in (SCRIPT, SCRIPT.parent / "anti_sabotage_hook.py"):
        nodes += list(ast.walk(ast.parse(script.read_text(encoding="utf-8"))))
    for node in nodes:
        if isinstance(node, ast.Call):
            f = node.func
            fname = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
            if fname == name:
                yield node


def _kw(node):
    return {k.arg for k in node.keywords}


def test_every_text_subprocess_call_names_its_encoding():
    # Without encoding=, Windows decodes with the locale code page (often cp1252).
    for node in _calls("run"):
        kws = _kw(node)
        if "text" in kws:
            assert "encoding" in kws and "errors" in kws, f"line {node.lineno}"


def test_every_text_file_read_and_write_names_its_encoding():
    for name in ("read_text", "write_text"):
        for node in _calls(name):
            assert "encoding" in _kw(node), f"{name} at line {node.lineno}"


def test_sweep_finds_text_in_file_with_non_ascii_name(repo):
    (repo / "café notes.md").write_text("all six windows contain 2021\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "notes")
    hits, _ = sl.sweep(repo, "six windows")
    assert [h[0] for h in hits] == ["café notes.md"]


def test_compare_survives_output_that_is_not_utf8(repo):
    cmd = f'"{sys.executable}" -c "import sys; sys.stdout.buffer.write(bytes([99,97,102,233,10]))"'
    res = sl.compare(repo, cmd, [("old", "HEAD"), ("new", "HEAD")])
    assert all(r["exit"] == 0 and r["output"].startswith("caf") for r in res)


def test_lock_outside_repo_is_setup_error(repo, tmp_path):
    sl.init(repo, base=None)
    outside = tmp_path / "outside.txt"
    outside.write_text("x\n")
    with pytest.raises(SystemExit, match="outside"):
        sl.lock(repo, [str(outside)])


def test_missing_git_is_setup_error_not_crash(repo, monkeypatch):
    monkeypatch.chdir(repo)
    monkeypatch.setenv("PATH", "")
    assert sl.main(["drift"]) == 2


def test_output_survives_a_console_that_cannot_print_the_text(repo):
    (repo / "note.md").write_text("check ✓ six windows\n", encoding="utf-8")
    r = run_script("sweep", "six windows", cwd=repo, env_extra={"PYTHONIOENCODING": "cp1252"})
    assert r.returncode == 1, r.stderr
    assert "note.md:1" in r.stdout


def test_version():
    r = run_script("--version")
    assert r.returncode == 0
    assert r.stdout.strip() == "anti-sabotage 0.4.0"


def test_help_lists_every_command_with_a_description():
    r = run_script("--help")
    assert r.returncode == 0
    lines = r.stdout.splitlines()
    for cmd in COMMANDS:
        # Python 3.10 puts the description of a long command name on the next line.
        described = [ln + nxt for ln, nxt in zip(lines, lines[1:] + [""])
                     if ln.split()[:1] == [cmd] and len((ln + " " + nxt).split()) > 2]
        assert described, f"--help has no description for {cmd}"


def test_every_flag_and_argument_has_help_text():
    parser = sl.build_parser()
    subs = [a for a in parser._actions if a.dest == "cmd"][0].choices
    assert set(subs) == set(COMMANDS)
    for name, sub in subs.items():
        for action in sub._actions:
            if action.dest != "help":
                assert action.help, f"{name} {action.dest} has no help text"


def test_hints_show_the_real_invocation(repo):
    r = run_script("init", cwd=repo)
    assert r.returncode == 0
    assert f"python3 {SCRIPT.as_posix()} lock" in r.stdout


def test_hint_uses_a_relative_path_when_the_script_is_inside_the_project(repo):
    import shutil
    skill = repo / ".claude" / "skills" / "anti-sabotage" / "scripts"
    skill.mkdir(parents=True)
    shutil.copy(SCRIPT, skill)
    r = subprocess.run([sys.executable, str(skill / "anti_sabotage.py"), "init"], cwd=repo,
                       capture_output=True, text=True, encoding="utf-8")
    assert "python3 .claude/skills/anti-sabotage/scripts/anti_sabotage.py lock" in r.stdout, r.stdout


def test_missing_data_file_with_git_in_its_path_is_not_reported_as_missing_git(monkeypatch, capsys):
    def boom(root, a):
        raise FileNotFoundError(2, "No such file", "/home/me/github/data.csv")
    monkeypatch.setattr(sl, "_cmd_drift", boom)
    with pytest.raises(FileNotFoundError):
        sl.main(["drift"])


def test_ledger_fallback_matches_the_template():
    from pathlib import Path
    import anti_sabotage as sl2
    tpl = Path(sl2.__file__).resolve().parent.parent / "templates" / "LEDGER.md"
    assert sl2.LEDGER_FALLBACK == tpl.read_text(encoding="utf-8")
