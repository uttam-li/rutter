# pstack in OpenCode

pstack skills use Cursor names. Read this file once per session, then map each Cursor name with the tables below. `<pstack>` means `~/.agents/skills/pstack`.

## Tools

| Cursor | OpenCode |
| --- | --- |
| `Task` | `subagent` tool. It always runs in the background, so ignore `run_in_background`. Issue several `subagent` calls in one message to run them in parallel. |
| `subagent_type: generalPurpose` | `agent: "general"` |
| `subagent_type: "poteto-agent"`, `"comment-sicko"` | `agent: "poteto-agent"`, `agent: "comment-sicko"` |
| `readonly: true` | `agent: "explore"`. Add "do not edit files" to the brief. |
| `readonly: false` | `agent: "general"` |
| `resume` | Pass the earlier child's `sessionID` to `subagent`. |
| `file_attachments` | List the absolute paths in the prompt. |
| `environment: "local"` | Omit. |
| `environment: "cloud"`, `cloud_base_branch` | Create a worktree with `git worktree add` (or `tools.opencode.worktree_create` when available), put its absolute path in the brief, and tell the worker to run every command there. Skip a step that needs the Cursor cloud dashboard. |
| `AskQuestion` | `question` tool. |
| Open a todolist, or copy steps into the todolist tool | `todowrite`. |
| `Grep`, `Glob` | `grep`, `glob`. |
| Run another pstack skill (`/name` or "the **name** skill") | Call the `skill` tool with the skill ID, or read `<pstack>/skills/<name>/SKILL.md`. The skill catalog hides most pstack skills, so a missing catalog entry does not mean the skill is absent. |
| Tell the user to type a pstack command | Write `/pstack/<name>`. The exceptions are `/poteto-mode`, `/poteto-help`, and `/setup-pstack`. |

## Skill IDs

Four pstack skills collide with skills already installed on this machine, so they carry a `pstack-` prefix. When a pstack skill names one of them, load the prefixed ID.

| pstack name | OpenCode skill ID |
| --- | --- |
| `tdd` | `pstack-tdd` |
| `teach` | `pstack-teach` |
| `unslop` | `pstack-unslop` |
| `typescript-best-practices` | `pstack-typescript-best-practices` |

Every other pstack skill uses its own name as the ID.

## Subagent fields

The `subagent` tool takes `agent`, `description`, `prompt`, `model`, and `sessionID`. It does not take `readonly`, `environment`, `run_in_background`, `resume`, or `file_attachments`. Translate them with the Tools table and drop the rest. Never pass a field the tool rejects.

Every subagent brief starts with `Read ~/.agents/skills/pstack/docs/harness/opencode.md first.` A worker that skips it will use Cursor tool names and fail.

## Models

pstack names Cursor slugs. Map them to OpenCode references. Drop `-fast`; OpenCode has no fast variant.

| Cursor | OpenCode |
| --- | --- |
| `claude-opus-5-5-xhigh-fast` | `opencode/claude-opus-5-5#xhigh` |
| `claude-opus-5-5-high-fast` | `opencode/claude-opus-5-5#high` |
| `claude-opus-5-5-medium-fast` | `opencode/claude-opus-5-5#medium` |
| `claude-opus-5-5-low-fast` | `opencode/claude-opus-5-5#low` |
| `claude-fable-5-2-high` | `opencode/claude-fable-5-2#high` |
| `gemini-4-neon-xhigh` | `opencode/gemini-4-neon#xhigh` |
| another `claude-<family>-<version>-<effort>[-fast]` | `opencode/claude-<family>-<version>#<effort>` when `opencode models` lists that model |
| another `grok-*` or `gpt-*` slug | Not available. Use the role's line from `pstack-models.md`, or ask the user which model to use. |
| `auto`, `inherit-parent` | Omit `model` so the child inherits the parent. |

Run `opencode models` before writing a model. Run `opencode api get /api/model` to see the variants a model offers. An unknown variant is an error. The current catalog offers `low`, `medium`, `high`, `xhigh`, and `max` for Opus 5.5, and `low` through `xhigh` for Gemini 4 Neon.

Family checks in `arena` and `interrogate` look at the model after `opencode/`: `claude-*` is Claude, `claude-fable-*` is Fable, and `gemini-*` is Gemini. A leading `opencode/` and a trailing `#variant` do not change the family.

The role rule lives at `~/.config/opencode/pstack-models.md`, not `~/.cursor/rules/pstack-models.mdc`. OpenCode loads it through the `instructions` array. Read it if it is not in context. If a role has no line, use the skill default. If the file is missing, run `/setup-pstack`.

## setup-pstack

`pstack-models.md` is listed in the `instructions` array of `~/.config/opencode/opencode.jsonc`, so its role lines are already in context. Follow the skill with these changes:

- Detect. Run `opencode models`. Do not write a model that is not in that list. Use `provider/model#variant`.
- Write. Write `~/.config/opencode/pstack-models.md` with no frontmatter, then the comment lines, the `# budget` line, and one line per role. Overwrite the whole file. Never put the role lines in `AGENTS.md`.
- Budget. The ladder is `xhigh` > `high` > `medium` > `low`. `max` exists on some models but no role runs above `xhigh`, so do not use it as a budget target. `max` sitting above `xhigh` in a model's catalog does not change this.

## Paths

| Cursor | OpenCode |
| --- | --- |
| `.cursor/skills/`, `~/.cursor/skills/` | `.opencode/skills/`, `~/.config/opencode/skills/` |
| `.cursor/rules/*.mdc`, always-applied rules | `AGENTS.md`, or a file listed in the `instructions` array |
| `~/.cursor/plugins/` | `<pstack>` |
| `https://github.com/cursor/plugins/blob/main/pstack/<path>` | `<pstack>/<path>` when that file exists. Otherwise fetch the URL. |
| `~/.cursor/projects/<slug>/agent-transcripts/` | Skip transcript mining unless the user names a readable export. OpenCode keeps sessions outside the workspace in a different format. Use `opencode session list` to find a session, or ask the user. |

## Cursor-only features

OpenCode has no Cursor Automations, Bugbot, cloud agents, or built-in PR tool. When a step needs one, write one line, `Skipped in OpenCode: <step>. <reason>.`, then go to the next step. Do not stop, ask, or retry. For a PR, use the forge command the step gives, such as `gh pr create`. That is not a skip, so write no line.

| Cursor | OpenCode |
| --- | --- |
| Cursor Automations, routines, `update_state`, `api2.cursor.sh` webhooks, `SendToUser` | Skip with the line. The `automation` tool can schedule a plain prompt, but it does not run pstack routines. |
| Bugbot | Triage ordinary review threads with `gh`. Skip a step that waits for or configures Bugbot when the PR has no Bugbot check or comment. |
| Cursor cloud agents | Use a git worktree, as in Tools. Skip a step that needs the cloud agent dashboard. |
| Built-in PR tool | `gh pr create`, `gh pr edit`, `gh pr view`. |
| `/loop` | Rerun the command, or use the `automation` Code Mode tool (`tools.automation.create`) through `execute` with a prompt that stands alone. |

## Verification

"Prove it works" means run the real command or drive the app. A passing typecheck is not behavior. If a step asks for evidence, paste the command and its output, or link the artifact.
