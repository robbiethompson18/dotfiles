# AGENTS.md instead of CLAUDE.md

On 2026-12-20 every instruction file in Robbie's own repos was renamed from `CLAUDE.md` to
`AGENTS.md`, and the `AGENTS.md -> CLAUDE.md` symlinks that used to sit beside each one were
deleted. Claude Code has read `AGENTS.md` natively since 2.1.277, and Codex reads nothing else.

Everything below was tested on Claude Code 2.1.353 by running `claude -p "/context"` in throwaway
projects and reading its "Memory Files" table.

## How Claude Code loads the two names

| Layout                                                   | What loads                       |
| -------------------------------------------------------- | -------------------------------- |
| Only `AGENTS.md` at the repo root                        | `AGENTS.md`                      |
| `@file` import inside `AGENTS.md`                        | The imported file                |
| Nested `sub/AGENTS.md`, then a Read of a file in `sub/`  | Loaded lazily, like `CLAUDE.md`  |
| `AGENTS.md` and `CLAUDE.md` in one directory             | Only `CLAUDE.md`                 |
| `AGENTS.md` at the root, `CLAUDE.md` in the cwd below it | Only the `CLAUDE.md`             |
| `AGENTS.md` plus `CLAUDE.local.md`                       | Only `CLAUDE.local.md`           |
| `AGENTS.local.md` with nothing importing it              | Not loaded                       |
| `AGENTS.md` in the config dir (`~/.claude`)              | Not loaded                       |
| `AGENTS.md` that imports a missing file                  | `AGENTS.md`, no warning or error |

By default `AGENTS.md` is a fallback, not a peer: one `CLAUDE.md` or `CLAUDE.local.md` at or above
the working directory switches off every `AGENTS.md` in the chain, with no message.

## The both-files setting

`claude/settings.json` sets `pluginConfigs["cc-plugin-agents-md@builtin"].options.instructionFiles`
to `claude-md-and-agents-md`. With it, both names load, so a stray `CLAUDE.md` or `CLAUDE.local.md`
can no longer hide a repo's `AGENTS.md`. A real `CLAUDE.md` with an `AGENTS.md` symlink to it still
loads once, not twice, so repos that keep the old layout (`platform`, `research-devboxes`) are
unaffected.

The other values are `claude-md-or-agents-md` (the default), `claude-md` and `managed-only`. There
is no AGENTS-only value. The key is read from user, `--settings` and managed settings, not from a
project's `.claude/settings.json`. Before 2.1.285 the plugin id was `agents-md@builtin`.

A launch that bypasses the `claude` alias doesn't get the shared settings file, so it runs in the
default mode. That is fine as long as no `CLAUDE.md` or `CLAUDE.local.md` exists in the repo.

## What keeps the old name

The global file is `claude/AGENTS.md` in this repo, but `setup-symlinks.sh` links it into each
Claude config dir as `CLAUDE.md`, because Claude Code reads no user-level `AGENTS.md`. After pulling
a commit that moves that file, re-run `bin/setup-symlinks.sh`: until then the config-dir links
dangle and sessions on that machine start with no global instructions and no error.

## Local instructions

Claude Code never reads `AGENTS.local.md` by itself. Each repo's root `AGENTS.md` ends with a "Local
instructions" section whose last line is an import of `AGENTS.local.md`, and the file is gitignored.
Imports resolve relative to the file that contains them, so a nested `AGENTS.md` needs its own
import line before a local file beside it loads.

There is no cross-tool standard for this. The AGENTS.md spec defines no import syntax and no local
file; the proposals (agentsmd/agents.md issues 11 and 13, both 2025) are open and unanswered. Codex
concatenates `AGENTS.md` files from the repo root down to the cwd and expands nothing, which is why
the section also tells Codex in plain English to read the local file. Codex's own
`AGENTS.override.md` replaces the `AGENTS.md` in its directory, it doesn't add to it, so it is not a
substitute.

## Gotchas

- Instruction files under `/private/tmp` did not load at all, project-level or user-level. A
  `claude -p` test of instruction loading run from a scratch directory there gives a false negative;
  put test projects under `~/repos`.
- The docs promise a nested `AGENTS.md` loads when Claude reads a file in its directory. For
  `CLAUDE.md` they say read, write or edit. Only Read was tested.
- Claude Code older than 2.1.277 ignores `AGENTS.md` entirely.
- Every `AGENTS.md` under a repo is now a candidate instruction file, including ones in vendored
  repos and env fixtures that ship an `AGENTS.md` to a model. Before the rename those never loaded,
  because the root `CLAUDE.md` switched the fallback off. `claudeMdExcludes` in the project's
  `.claude/settings.json` blocks an `AGENTS.md` the same way it blocks a `CLAUDE.md` (tested with a
  nested file). The O-lens repo excludes its vendored fixtures this way.
- External imports such as `@~/.claude/personal-repo-rules.md` only load in a project where the
  external-imports dialog was accepted for that config dir (`bin/claude-trusted` pre-answers it). In
  a project that was never opened under a profile, `claude -p "/context"` lists `AGENTS.md` without
  the import. That is per-project approval state, not a rename problem.

## What was not migrated

`platform`, `research-devboxes` and `oh-my-zsh` are shared, `silkworm` is a dormant repo in another
org, and the six local-only repos under `~/repos/no-remote-exists` have no remote to push to. They
keep `CLAUDE.md` plus the symlink, which still works with the both-files setting on.
