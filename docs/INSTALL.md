# Install

Repo: `JLFinance25/straight-line` today; it will be renamed `anti-sabotage`. Until the rename, use the current name in the commands below (GitHub redirects after a rename, but do not rely on that before it happens).

The skill files live in `skills/anti-sabotage/`. `AGENTS.md` stays at the repo root.

## 1. Claude Code plugin (VERIFIED in official docs, validated locally)

```
/plugin marketplace add JLFinance25/anti-sabotage
/plugin install anti-sabotage@anti-sabotage
```

Shell form: `claude plugin marketplace add <owner>/<repo>` then `claude plugin install anti-sabotage@anti-sabotage`.
Source: code.claude.com/docs/en/plugins/create-marketplace. Format (`.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `skills/<name>/SKILL.md` at the plugin root, `"source": "./"`) is from the plugin manifest reference. `claude plugin validate .` passed. Not tested: an actual install from GitHub (the repo is private; needs push access and git credentials).

## 2. `npx skills add` (vercel-labs/skills) (VERIFIED for discovery, UNVERIFIED by a real run)

```
npx skills add JLFinance25/anti-sabotage
```

The skills repo's docs/creating-skills.md says the CLI searches `skills/` (and the repo root, and plugin manifests) for `SKILL.md`. The command syntax `npx skills add <owner>/<repo>` is from its README. I did not run it (it would install to this machine).

## 3. Codex (UNVERIFIED in part)

`.codex-plugin/plugin.json` is included with `name`, `version`, `description`, `skills: "./skills/"`. OpenAI's Codex docs (developers.openai.com/codex/plugins/build) confirm `.codex-plugin/plugin.json`, the `skills` field and that `name`, `version`, `description` appear in examples, but give no formal required-field list and no complete example. Codex installs go through a marketplace file at `.agents/plugins/marketplace.json` (needs `policy` and `category` per entry); that file is NOT included, so there is no verified one-line Codex install. Codex also reads `AGENTS.md` at the repo root, so the plain copy below works.

## 4. Plain copy (Codex, Cursor, any agent that reads AGENTS.md) (VERIFIED by the repo's own design, not an official doc)

Copy `AGENTS.md` to your project root, and copy `skills/anti-sabotage/` to `.anti-sabotage/` in the project (AGENTS.md points to `.anti-sabotage/SKILL.md` and `.anti-sabotage/scripts/`). For Claude Code only, copying it to `.claude/skills/anti-sabotage/` also works (Claude Code skills docs).
