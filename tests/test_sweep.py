import pytest

import anti_sabotage as sl
from conftest import run_script


def test_sweep_finds_every_copy(repo):
    (repo / "report.md").write_text("All six windows contain 2021.\n")
    (repo / "notes").mkdir()
    (repo / "notes" / "summary.txt").write_text("intro\nall six windows contain 2021\n")
    hits, unread = sl.sweep(repo, "six windows contain 2021", ignore_case=True)
    assert sorted((h[0], h[1]) for h in hits) == [("notes/summary.txt", 2), ("report.md", 1)]
    assert unread == []


def test_sweep_skips_binary_and_state(repo):
    (repo / "blob.bin").write_bytes(b"\x00\x01six windows")
    (repo / ".anti-sabotage" / "runs").mkdir(parents=True)
    (repo / ".anti-sabotage" / "runs" / "x.log").write_text("six windows\n")
    (repo / ".anti-sabotage" / "state.json").write_text('{"x": "six windows"}\n')
    assert sl.sweep(repo, "six windows") == ([], [])


def test_r12_sweep_searches_other_files_in_the_state_folder(repo):
    (repo / ".anti-sabotage" / "scripts").mkdir(parents=True)
    (repo / ".anti-sabotage" / "scripts" / "x.py").write_text("six windows\n")
    hits, _ = sl.sweep(repo, "six windows")
    assert [h[0] for h in hits] == [".anti-sabotage/scripts/x.py"]


@pytest.mark.skipif(__import__("os").name == "nt", reason="file names with a line break")
def test_r20_line_break_in_a_file_name_is_escaped(repo):
    (repo / "a\nb.txt").write_text("six windows\n")
    r = run_script("sweep", "six windows", cwd=repo)
    assert "a\\nb.txt:1: six windows" in r.stdout, r.stdout


def test_cli_exit_codes(repo, monkeypatch):
    monkeypatch.chdir(repo)
    assert sl.main(["sweep", "goal v1"]) == 1   # found: there are copies to check
    assert sl.main(["sweep", "zzz-not-here"]) == 0


def test_sweep_skips_the_ledger_unless_asked(repo):
    (repo / "LEDGER.md").write_text("2026-12-03 | corrected 0.80 to 0.75 | ...\n")
    r = run_script("sweep", "0.80", cwd=repo)
    assert "LEDGER.md" not in r.stdout
    assert "score.py:1" in r.stdout
    r = run_script("sweep", "0.80", "--include-ledger", cwd=repo)
    assert "LEDGER.md:1" in r.stdout


def test_sweep_reports_files_it_could_not_read(repo):
    (repo / "u16.txt").write_bytes("NEEDLE here\n".encode("utf-16"))  # PowerShell's `>` writes this
    r = run_script("sweep", "NEEDLE", cwd=repo)
    assert r.returncode == 1
    assert "u16.txt" in r.stdout
    assert "No copies found" not in r.stdout


@pytest.mark.parametrize("text", ["", "two\nlines"])
def test_sweep_needs_one_line_of_text(repo, text):
    assert run_script("sweep", text, cwd=repo).returncode == 2
