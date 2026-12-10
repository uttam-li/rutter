# pstack in OpenCode

Installed from [cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack) by `install.py`. The upstream README below still describes Cursor.

- Entry point: `/poteto-mode <task>`. Run `/poteto-help` when you are unsure which skill fits.
- Direct skills: `/pstack/<name>`, such as `/pstack/how`, `/pstack/arena`, or `/pstack/tdd`.
- Models: `/setup-pstack` writes `~/.config/opencode/pstack-models.md`.
- Adapter: `docs/harness/opencode.md` maps Cursor tools, paths, and model names to OpenCode. Every skill points at it.
- Subagents: `poteto-agent` and `comment-sicko`.
- Update: `python3 ~/.agents/skills/pstack/install.py`.

The four skills that collide with existing names are installed as `pstack-tdd`, `pstack-teach`, `pstack-unslop`, and `pstack-typescript-best-practices`.
