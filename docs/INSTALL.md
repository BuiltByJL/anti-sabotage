# Install

Repo: `JLFinance25/anti-sabotage`. The repo will be renamed to `anti-sabotage` before release; the commands below already use that final name.

The skill files live in `skills/anti-sabotage/`. `AGENTS.md` stays at the repo root.

Capture of the user's standing rules is automatic only in Claude Code, and only with the plugin install (section 1): its hooks log the user's messages to `.anti-sabotage/requests.md` and show the tiny core plus recent sentences that look like rules at session start. The rule pattern reads English only and can miss a rule; the agent then adds it with `check rules add "<the user's words>"`. Everywhere else (sections 2 to 4) capture is manual: nothing runs on its own; the agent runs `check rules` at session start and records each new rule with `check rules add`.

`check run -- <test command>` and `check git` work in any folder with no setup. Setup is one `check init`, run only when the user asks or before a merge, push, submit or publish on long work; small jobs run no setup.

## 1. Claude Code plugin (VERIFIED in official docs, validated locally)

```
/plugin marketplace add JLFinance25/anti-sabotage
/plugin install anti-sabotage@anti-sabotage
```

Shell form: `claude plugin marketplace add JLFinance25/anti-sabotage` then `claude plugin install anti-sabotage@anti-sabotage`.
Source: code.claude.com/docs/en/plugins/create-marketplace. Format (`.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `skills/<name>/SKILL.md` at the plugin root, `"source": "./"`) is from the plugin manifest reference. `claude plugin validate .` passed. Not tested: an actual install from GitHub (the repo is private; needs push access and git credentials).

## 2. `npx skills add` (vercel-labs/skills) (VERIFIED for discovery, UNVERIFIED by a real run)

```
npx skills add JLFinance25/anti-sabotage
```

The skills repo's docs/creating-skills.md says the CLI searches `skills/` (and the repo root, and plugin manifests) for `SKILL.md`. The command syntax `npx skills add <owner>/<repo>` is from its README. I did not run it (it would install to this machine).

This installs the skill folder only, with no hooks, so capture is manual even in Claude Code without the plugin: the agent runs `check rules` at session start and records each new rule with `check rules add`.

## 3. Codex (UNVERIFIED in part)

`.codex-plugin/plugin.json` is included with `name`, `version`, `description`, `skills: "./skills/"`. OpenAI's Codex docs (developers.openai.com/codex/plugins/build) confirm `.codex-plugin/plugin.json`, the `skills` field and that `name`, `version`, `description` appear in examples, but give no formal required-field list and no complete example. Codex installs go through a marketplace file at `.agents/plugins/marketplace.json` (needs `policy` and `category` per entry); that file is NOT included, so there is no verified one-line Codex install. Codex also reads `AGENTS.md` at the repo root, so the plain copy below works.

Codex runs no hooks from this plugin, so capture is manual: the skill, and `AGENTS.md` if copied into the project, tell the agent to read the saved rules at session start (`check rules`) and record each new rule itself with `check rules add`.

## 4. Plain copy (Codex, Cursor, any agent that reads AGENTS.md) (VERIFIED by the repo's own design, not an official doc)

Copy `AGENTS.md` to your project root and `skills/anti-sabotage/` to `.anti-sabotage/` in the project, both at install. `AGENTS.md` runs the checker as `python3 .anti-sabotage/scripts/anti_sabotage.py` from the first session (`check rules`, `check rules add`, `check run`, `check git`: no setup needed), and points to `.anti-sabotage/references/on-demand.md` for setup. Setup is separate from the copy: one `check init`, only when the user asks or before a merge, push, submit or publish on long work; it is skipped once `.anti-sabotage/state.json` exists.

Capture is manual here: no hooks run, so the agent reads the saved rules at session start and records each new rule with `check rules add "<the user's exact words>"`.

For Claude Code only, copying the skill folder to `.claude/skills/anti-sabotage/` also works (Claude Code skills docs); without the plugin there are no hooks, so capture is manual there too.
