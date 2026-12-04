# Run record v0.4.1

## Pinned CLI version
- `claude --version` -> `2.1.336 (Claude Code)` (2026-12-04, cloud container, Linux x86-64, user root).
- How it was installed: not installed by this session. It came pre-installed in the Claude Code cloud container
  image as a native binary: `/opt/node22/bin/claude` is a link to `/opt/claude-code/bin/claude` (ELF x86-64,
  sha256 5d3404165dbce2799e52375361a3704151c927cdb1c7d2b42ec7847aa21f26da).
- The image also holds an older npm copy (`npm ls -g`: `@anthropic-ai/claude-code@2.1.42`); it is NOT the one
  on PATH and was not used.
- The counted run must show `2.1.336` in every result's `cli_version` (the harness puts it in the experiment id).
  Before the first counted run, run `claude --version` and `sha256sum "$(readlink -f "$(which claude)")"`; if the
  container's CLI is not 2.1.336, install exactly that version first (for example
  `npm install -g @anthropic-ai/claude-code@2.1.336` and put it first on PATH). UNVERIFIED: that this npm version
  exists and gives the same binary; check `claude --version` after installing.
- Model: claude-sonnet-5-5 (bench/agents.json `claude.cmd`).

## Run count for set D
Not written yet. The pilot result is in bench/PILOT-v041.md; the count is written here in a separate dated
commit before the first counted run (PREREG-v04.md, "Pilot (not counted) and the run count").
