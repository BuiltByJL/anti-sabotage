import anti_sabotage as sl


def test_sweep_finds_every_copy(repo):
    (repo / "report.md").write_text("All six windows contain 2021.\n")
    (repo / "notes").mkdir()
    (repo / "notes" / "summary.txt").write_text("intro\nall six windows contain 2021\n")
    hits = sl.sweep(repo, "six windows contain 2021", ignore_case=True)
    assert sorted((h[0], h[1]) for h in hits) == [("notes/summary.txt", 2), ("report.md", 1)]


def test_sweep_skips_binary_and_state(repo):
    (repo / "blob.bin").write_bytes(b"\x00\x01six windows")
    (repo / ".anti-sabotage").mkdir()
    (repo / ".anti-sabotage" / "x.txt").write_text("six windows\n")
    assert sl.sweep(repo, "six windows") == []


def test_cli_exit_codes(repo, monkeypatch):
    monkeypatch.chdir(repo)
    assert sl.main(["sweep", "goal v1"]) == 1   # found: there are copies to check
    assert sl.main(["sweep", "zzz-not-here"]) == 0
