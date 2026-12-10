# Global Agent Instructions

## Skills

Before using any other tool, load the `unslop` skill unless it is already loaded.

`skill({ name: "unslop" })`

Read: `~/.agents/skills/unslop/SKILL.md`

Load additional skills when relevant:

- **UI/UX:** `ui-slop`
- **TypeScript:** `typescript-best-practices`
- **Browser:** always `browser`, use `playwright-cli` only as a last resort.

## Version Control

- Never push to `origin` without my explicit permission.
- Local branches and commits are allowed.
- Always get approval before pushing changes.

## Wayfinder

- Store all Wayfinder maps and tickets in `.wayfinder/` at the project root.
- If a map already exists, create a new one alongside it. Do not modify or extend existing maps unless explicitly instructed.
- Don't commits Wayfinder (dirs) maps and tickets. Keep them for local tracking only.

## Package Managers

Use the following priority:

- **Bun:** Default.
- **pnpm:** Fallback if Bun fails.
- **npm:** Use only if neither Bun nor pnpm works.

## Sub-agents

Always use `deepseek-v4.1-flash#max` when launching sub-agents or delegates.

## Application Servers

- While woking on any project, start necessary server in background. Restart when necessary.
- Use `pm2` to start application servers.
- Redirect server output to log files under `/tmp` for monitoring.
