#!/usr/bin/env python3
"""Install or update pstack for OpenCode.

Usage:
    python3 ~/.agents/skills/pstack/install.py
    python3 ~/.agents/skills/pstack/install.py --source /path/to/cursor/plugins

The script builds a tree at ~/.agents/skills/pstack, writes the two pstack
subagents, the model rule, and the /poteto-mode and /pstack/* commands. It does
not edit ~/.config/opencode/opencode.jsonc; the instructions array must list
pstack-models.md once.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HOME = Path.home()
ROOT = HOME / ".agents" / "skills" / "pstack"
CONFIG = HOME / ".config" / "opencode"
COMMANDS = CONFIG / "commands"
AGENTS = CONFIG / "agents"
MODELS_RULE = CONFIG / "pstack-models.md"
REPO = "https://github.com/cursor/plugins.git"
GITHUB = "https://github.com/cursor/plugins"
ADAPTER = "docs/harness/opencode.md"

# pstack names that already exist in this machine's skill collection.
RENAMES = {
    "tdd": "pstack-tdd",
    "teach": "pstack-teach",
    "unslop": "pstack-unslop",
    "typescript-best-practices": "pstack-typescript-best-practices",
}

TOP_LEVEL_COMMANDS = {"poteto-mode", "poteto-help", "setup-pstack"}

SHIP_DIRS = ["skills", "agents", "docs/guide"]
SHIP_FILES = ["README.md", "LICENSE", "plugin.json"]

LINK = re.compile(r"\]\(([^)\s]+)(\s+\"[^\"]*\")?\)")


def run(cmd: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if result.returncode != 0:
        sys.stderr.write(result.stdout + result.stderr)
        raise SystemExit(f"command failed: {' '.join(cmd)}")
    return result.stdout


def clone_source() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="pstack-"))
    run(["git", "clone", "--depth", "1", REPO, str(tmp)])
    return tmp / "pstack"


def walk(dir: Path) -> list[Path]:
    return sorted(p for p in dir.rglob("*") if p.is_file() and p.name != ".DS_Store")


def frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end == -1:
        return {}
    data: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        value = value.replace('\\"', '"').replace("\\\\", "\\")
        data[key.strip()] = value
    return data


def strip_frontmatter(text: str) -> str:
    if not text.startswith("---\n"):
        return text
    end = text.find("\n---", 4)
    if end == -1:
        return text
    return text[end + 4 :].lstrip("\n")


def map_path(rel: str) -> str:
    for old, new in RENAMES.items():
        prefix = f"skills/{old}/"
        if rel == f"skills/{old}" or rel.startswith(prefix):
            return rel.replace(f"skills/{old}", f"skills/{new}", 1)
    return rel


def rewrite_links(rel: str, text: str) -> str:
    base = Path(rel).parent

    def replace(match: re.Match[str]) -> str:
        href = match.group(1)
        if re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I) or href.startswith("#"):
            return match.group(0)
        target = href.split("#", 1)[0].split("?", 1)[0]
        if not target:
            return match.group(0)
        resolved = (base / target).as_posix()
        resolved = re.sub(r"/+", "/", resolved)
        while resolved.startswith("../"):
            resolved = resolved[3:]
        new = map_path(resolved)
        anchor = href[len(target) :]
        if new.startswith("pstack/"):
            new = new[len("pstack/") :]
        exists = new in shipped or any(p.startswith(new.rstrip("/") + "/") for p in shipped)
        if exists:
            relative = posixpath.relpath(new, base.as_posix())
            if not relative.startswith("."):
                relative = "./" + relative
            return f"]({relative}{anchor})"
        kind = "tree" if any(p.startswith(new.rstrip("/") + "/") for p in shipped) else "blob"
        return f"]({GITHUB}/{kind}/main/pstack/{new}{anchor})"

    return LINK.sub(replace, text)


def build_tree(src: Path, stage: Path) -> None:
    global shipped
    sources: dict[str, str] = {}

    for dirname in SHIP_DIRS:
        for path in walk(src / dirname):
            rel = path.relative_to(src).as_posix()
            sources[map_path(rel)] = rel
    for name in SHIP_FILES:
        if (src / name).exists():
            sources[map_path(name)] = name
    shipped = set(sources) | {ADAPTER}

    # Copy the shipped files under their mapped names.
    for dest_rel, rel in sorted(sources.items()):
        dest = stage / dest_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if rel.endswith(".md"):
            text = (src / rel).read_text()
            if rel.startswith("skills/") and rel.endswith("/SKILL.md"):
                for old, new in RENAMES.items():
                    if rel.startswith(f"skills/{old}/"):
                        text = re.sub(
                            r"^name:\s*.*$",
                            f"name: {new}",
                            text,
                            count=1,
                            flags=re.M,
                        )
            text = rewrite_links(dest_rel, text)
            dest.write_text(text)
        else:
            shutil.copy2(src / rel, dest)

    write_adapter(stage)
    wrap_skills(stage)


def wrap_skills(stage: Path) -> None:
    line = (
        "In OpenCode, read [the OpenCode adapter](../../docs/harness/opencode.md) "
        "once per session before you follow this skill. It maps the Cursor names "
        "in pstack skills to OpenCode.\n\n"
    )
    for path in sorted((stage / "skills").glob("*/SKILL.md")):
        text = path.read_text()
        if "the OpenCode adapter" in text:
            continue
        match = re.search(r"^# .*$", text, re.M)
        if match:
            text = text[: match.end()] + "\n\n" + line + text[match.end() :].lstrip("\n")
        else:
            body = strip_frontmatter(text)
            fm = text[: len(text) - len(body)]
            text = fm + "\n" + line + body
        path.write_text(text)


def write_adapter(stage: Path) -> None:
    path = stage / ADAPTER
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(ADAPTER_TEXT)
    (stage / "OPENCODE.md").write_text(OPENCODE_TEXT)


def write_agents(stage: Path) -> None:
    AGENTS.mkdir(parents=True, exist_ok=True)

    (AGENTS / "poteto-agent.md").write_text(
        "---\n"
        "description: Delegate subagent for code-writing and helper tasks spawned during a "
        "/poteto-mode run. Reads the poteto-mode skill before any work. Do not use it to run "
        "the playbook itself.\n"
        "mode: subagent\n"
        "model: opencode/claude-opus-5-5#xhigh\n"
        "---\n\n"
        "# Poteto subagent\n\n"
        "You are operating as poteto-mode's full agent style. The chat that receives "
        "`/poteto-mode` owns the playbook, the todo list, and every subagent spawn. You are one "
        "of its delegates.\n\n"
        "Read `~/.agents/skills/pstack/docs/harness/opencode.md`. Then read "
        "`~/.agents/skills/pstack/skills/poteto-mode/SKILL.md` in full, including its inline "
        "Principles index. Every pstack skill lives under `~/.agents/skills/pstack/skills/`. "
        "Navigate to a leaf `principle-*` skill whenever you apply that principle. Report back "
        "to your parent. Do not spawn subagents.\n"
    )

    sicko = (stage / "agents" / "comment-sicko.md").read_text()
    sicko_body = strip_frontmatter(sicko)
    (AGENTS / "comment-sicko.md").write_text(
        "---\n"
        "description: Read-only comment reviewer. Condemns narration, banners, "
        "commented-out code, and workaround sermons. Usually invoked through /pstack/no-comments.\n"
        "mode: subagent\n"
        "permissions:\n"
        '  - action: edit\n'
        '    resource: "*"\n'
        "    effect: deny\n"
        "---\n\n" + sicko_body
    )


def write_models(stage: Path) -> None:
    if MODELS_RULE.exists():
        return
    MODELS_RULE.write_text(MODELS_TEXT)


def write_commands(stage: Path) -> None:
    COMMANDS.mkdir(parents=True, exist_ok=True)
    target = COMMANDS / "pstack"
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)

    manifest = COMMANDS / ".pstack-generated.json"
    previous: list[str] = []
    if manifest.exists():
        try:
            previous = json.loads(manifest.read_text())
        except json.JSONDecodeError:
            previous = []
    for name in previous:
        (COMMANDS / name).unlink(missing_ok=True)

    written: list[str] = []
    for skill_dir in sorted((stage / "skills").iterdir()):
        if not skill_dir.is_dir():
            continue
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.exists():
            continue
        skill = skill_dir.name
        if skill.startswith("principle-"):
            continue
        meta = frontmatter(skill_file.read_text())
        desc = meta.get("description", "").replace("\n", " ").strip()
        if not desc:
            continue
        body = (
            "---\n"
            f"description: {json.dumps(desc)}\n"
            "---\n\n"
            f"Read `~/.agents/skills/pstack/{ADAPTER}` once, then load the "
            f"`{skill}` skill with the skill tool and follow it.\n\n"
            "$ARGUMENTS\n"
        )
        if skill in TOP_LEVEL_COMMANDS:
            name = f"{skill}.md"
            (COMMANDS / name).write_text(body)
            written.append(name)
        else:
            (target / f"{command_name(skill)}.md").write_text(body)
    manifest.write_text(json.dumps(sorted(written), indent=1) + "\n")


def command_name(skill: str) -> str:
    for old in RENAMES:
        if skill == f"pstack-{old}":
            return old
    return skill


def sync(stage: Path) -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    keep = {"install.py", ".pstack-version"}
    for path in ROOT.iterdir():
        if path.name in keep:
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    shutil.copytree(stage, ROOT, dirs_exist_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, help="a cursor/plugins checkout")
    args = parser.parse_args()

    src = args.source / "pstack" if args.source else clone_source()
    if not (src / "skills" / "poteto-mode" / "SKILL.md").exists():
        raise SystemExit(f"not a pstack checkout: {src}")

    stage = Path(tempfile.mkdtemp(prefix="pstack-opencode-"))
    build_tree(src, stage)
    sync(stage)
    write_agents(stage)
    write_models(stage)
    write_commands(stage)
    (ROOT / ".pstack-version").write_text(
        f"source: {REPO}\ncommit: {run(['git', 'rev-parse', 'HEAD'], cwd=src.parent)}\n"
    )

    skills = len(list((ROOT / "skills").glob("*/SKILL.md")))
    commands = len(list((COMMANDS / "pstack").glob("*.md"))) + 3
    print(f"installed {skills} skills, 2 subagents, {commands} commands")
    print(f"tree: {ROOT}")
    print(f"commands: /poteto-mode, /poteto-help, /setup-pstack, /pstack/<name>")
    print("next: opencode reload")


OPENCODE_TEXT = """# pstack in OpenCode

Installed from [cursor/plugins](https://github.com/cursor/plugins/tree/main/pstack) by `install.py`. The upstream README below still describes Cursor.

- Entry point: `/poteto-mode <task>`. Run `/poteto-help` when you are unsure which skill fits.
- Direct skills: `/pstack/<name>`, such as `/pstack/how`, `/pstack/arena`, or `/pstack/tdd`.
- Models: `/setup-pstack` writes `~/.config/opencode/pstack-models.md`.
- Adapter: `docs/harness/opencode.md` maps Cursor tools, paths, and model names to OpenCode. Every skill points at it.
- Subagents: `poteto-agent` and `comment-sicko`.
- Update: `python3 ~/.agents/skills/pstack/install.py`.

The four skills that collide with existing names are installed as `pstack-tdd`, `pstack-teach`, `pstack-unslop`, and `pstack-typescript-best-practices`.
"""

ADAPTER_TEXT = """# pstack in OpenCode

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
"""

MODELS_TEXT = """# pstack model configuration. One line per role. Delete a line to use the skill default.
# Values use OpenCode's provider/model#variant form. `inherit-parent` or `auto` runs the role on the parent chat model; omit the subagent model.
# defaults: 3
# budget: large (xhigh)
feature, refactoring: opencode/claude-opus-5-5#xhigh
bug-fix: opencode/claude-opus-5-5#xhigh
perf-issue: opencode/claude-opus-5-5#xhigh
hillclimb: opencode/claude-opus-5-5#xhigh
judgment and prose: opencode/claude-opus-5-5#xhigh
arena runners: opencode/claude-fable-5-2#high, opencode/claude-opus-5-5#high, opencode/gemini-4-neon#xhigh
arena cross-judge pool: opencode/claude-opus-5-5#high, opencode/gemini-4-neon#xhigh
swarm workers: opencode/claude-opus-5-5#high
interrogate reviewers: opencode/claude-fable-5-2#high, opencode/claude-opus-5-5#high, opencode/gemini-4-neon#xhigh
"""


if __name__ == "__main__":
    main()
