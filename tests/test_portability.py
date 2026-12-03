"""Windows-safety and CLI surface checks for scripts/anti_sabotage.py."""
import ast
import os
import subprocess
import sys
from pathlib import Path

import anti_sabotage as sl
from conftest import git

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "anti_sabotage.py"
COMMANDS = ["init", "lock", "drift", "git", "compare", "sweep"]


def _calls(name):
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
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
    hits = sl.sweep(repo, "six windows")
    assert [h[0] for h in hits] == ["café notes.md"]


def test_compare_survives_output_that_is_not_utf8(repo):
    cmd = f'"{sys.executable}" -c "import sys; sys.stdout.buffer.write(bytes([99,97,102,233,10]))"'
    res = sl.compare(repo, cmd, [("old", "HEAD"), ("new", "HEAD")])
    assert all(r["exit"] == 0 and r["output"].startswith("caf") for r in res)


def test_lock_outside_repo_is_setup_error(repo, tmp_path):
    sl.init(repo, base=None)
    outside = tmp_path / "outside.txt"
    outside.write_text("x\n")
    try:
        sl.lock(repo, [str(outside)])
    except SystemExit as e:
        assert "outside" in str(e)
    else:
        raise AssertionError("expected SystemExit")


def test_missing_git_is_setup_error_not_crash(repo, monkeypatch):
    monkeypatch.chdir(repo)
    monkeypatch.setenv("PATH", "")
    assert sl.main(["drift"]) == 2


def _run_script(*args, cwd=None, env_extra=None):
    env = {**os.environ, **(env_extra or {})}
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=env)


def test_output_survives_a_console_that_cannot_print_the_text(repo):
    (repo / "note.md").write_text("check ✓ six windows\n", encoding="utf-8")
    r = _run_script("sweep", "six windows", cwd=repo, env_extra={"PYTHONIOENCODING": "cp1252"})
    assert r.returncode == 1, r.stderr
    assert "note.md:1" in r.stdout


def test_version():
    r = _run_script("--version")
    assert r.returncode == 0
    assert r.stdout.strip() == "anti-sabotage 0.1.0"


def test_help_lists_every_command_with_a_description():
    r = _run_script("--help")
    assert r.returncode == 0
    lines = r.stdout.splitlines()
    for cmd in COMMANDS:
        described = [ln for ln in lines if ln.strip().startswith(cmd + " ") and len(ln.split()) > 2]
        assert described, f"--help has no description line for {cmd}"
