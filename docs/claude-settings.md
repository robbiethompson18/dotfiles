# Claude Code settings in this repo

## This repo is public

Assume anything committed here is world-readable. Notes that name real infrastructure (AWS account
IDs, root emails, IAM users, bucket names, work hosts, billing accounts) go in the private companion
repo `~/repos/dotfiles-private/claude-notes/`, symlinked to `~/.claude/docs/` by
`bin/setup-symlinks.sh`, which clones the private repo if missing and skips the symlink if you have
no access.

It is a separate repo, not a gitignored directory, because gitignored files do not sync between
machines, which is exactly how the notes ended up in the public repo the first time.

On 2026-09-07 `claude/.claude/notes/` and `claude/projects/` were purged from this repo's history
with `git filter-repo` and force-pushed. Any clone from before that date has divergent history and
must be re-cloned; `git pull --ff-only` will refuse to update it.

## Edit files here, not in ~/.claude

`bin/setup-symlinks.sh` links these into each of `~/.claude`, `~/.claude-rwrs` and
`~/.claude-spar` (one dir per account; Claude Code keys the Keychain credential, `.claude.json` and
session history to `CLAUDE_CONFIG_DIR`):

- `settings.json` is **not** symlinked; see below.
- `CLAUDE.md` → `claude/AGENTS.md`: global instructions. Also linked as `AGENTS.md` into
  `~/.codex` and `~/.codex-rwrs`. The link keeps the name `CLAUDE.md` because Claude Code reads no
  user-level `AGENTS.md`; see [agents-md.md](agents-md.md).
- `personal-repo-rules.md` → `claude/personal-repo-rules.md`: imported by personal repos' AGENTS.md.
- `skills/` → `claude/skills/`. Mirrored into Codex by `bin/sync-codex-claude-skills`.
- `codex/config.toml` → `~/.codex/config.toml` and `~/.codex-rwrs/config.toml`, but gitignored:
  Codex rewrites it in place with per-repo trust entries, so it is per machine, not synced.
- `docs/` → `~/repos/dotfiles-private/claude-notes/` (private).
- `plugins/blocklist.json`, `plugins/config.json` → `claude/plugins/`. The rest of
  `~/.claude/plugins/` (`cache/`, `marketplaces/`, `installed_plugins.json`,
  `known_marketplaces.json`) is runtime state Claude Code regenerates per machine.

## settings.json: shared via `--settings`, not a symlink

`claude/settings.json` (permissions, env vars, hooks, plugins, effort, theme) reaches every
profile through `--settings $HOME/repos/dotfiles/claude/settings.json` on the `claude` alias
(`shell/common.sh`, and the `--chrome` variant in `.zshrc`). Each `~/.claude*/settings.json` is a
small real file that `setup-symlinks.sh` seeds with `{}`.

One shared key does not work from the shared file: `skipDangerousModePermissionPrompt`, the saved
"yes" to the bypass-permissions warning dialog. On 2026-12-09 a session on Claude Code 2.1.341
started without bypass and printed "Bypass permissions was requested at launch and ignored ·
~/.claude/settings.json needs "skipDangerousModePermissionPrompt": true", although the shared file
has had the key since 2026-03-27. So `setup-symlinks.sh` also writes it into each profile's own
file. The copy in `claude/settings.json` was left in place; whether any launch path still reads it
is untested.

Why: `/model` and `/config` write to the user settings file. When that file was a symlink into the
repo, picking a default model in one profile changed it for all three (2026-10-31). `--settings`
sits above user settings in the precedence stack, so the shared keys still win, while the `model`
key is deliberately absent from the shared file and lives per profile.

Costs: the shared layer also sits above a repo's `.claude/settings.json`, so a project can't
override a shared scalar key (lists like `permissions.allow` still merge). Launches that bypass the
alias (IDE extension, desktop app, scripts calling the binary) see only the per-profile file.

Effort is one case of that. Through the alias every profile gets `effortLevel: "high"` from the
shared file. Without it Fable 5.2 starts at its built-in medium. A top-level `effortLevel` in a
profile's own file does not change that (tested 2026-12-17 on Claude Code 2.1.352 with `high` and
`xhigh`: still medium), although the same key in a `--settings` file does. Per the settings
reference this is by design: Claude Code ignores the user file's top-level `effortLevel` for Opus
5.5, Sonnet 5.5, Haiku 5.5, Fable 5.2 and newer, which all default to medium. The per-model key
works in both places and is what `/effort` writes. So `~/.claude-rwrs/settings.json` carries
`"modelSettings": {"claude-fable-5-2": {"effortLevel": "high"}}`, set by hand on one Mac, not by
`setup-symlinks.sh`. Keys are full model IDs, so a new model needs a new entry. To check what a
launch gets, have the session run `echo $CLAUDE_EFFORT`.

Claude Code does not read a user-scope `~/.claude/settings.local.json` (`settings.local.json` is
project-scope only); anything in one is inert. Delete it if a machine grows one.

`permissions.allow` is deliberately empty. Every session runs in `bypassPermissions`, so allow
rules never fire, and stale ones (renamed tools, `Grep(*)`) only produce startup warnings
(2026-11-03).

## No trust or external-imports dialogs

The `claude` alias runs `bin/claude-trusted`, which execs `claude` after pre-answering yes to the
"trust this folder" and "external CLAUDE.md imports" dialogs (added 2026-11-30). Neither dialog has a
setting or env var to turn it off: Claude Code saves each answer per project in
`$CLAUDE_CONFIG_DIR/.claude.json` (or `~/.claude.json`) under `projects[<key>]` as
`hasTrustDialogAccepted` and `hasClaudeMdExternalIncludesApproved`/`...WarningShown`. The key is
the git root, with symlinks resolved, or the directory itself outside a repo. Trust also counts if
it was given to a folder above you, but only up to the git root, so trusting `~` does not cover
repos.

- The script writes the file only when a flag is missing, because each write can drop a change a
  running session makes in the moment between our read and our rename.
- `~` itself always asks: Claude Code never saves trust for the home folder.
- Launches that bypass the alias (`bin/claude-rc`, IDE, scripts) still get the dialogs.
- `CLAUDE_CODE_SANDBOXED=1` also skips the trust check, but it changes other behaviour too, so
  it is not used here.

## Local mods

`claude/mods/` holds local plugins (`pane-status`), loaded via
`CLAUDE_CODE_PLUGIN_DIRS` in `claude/settings.json`.

## Remote Control

Two separate pieces make sessions on this machine reachable from claude.ai/code and the phone app
(set up 2026-11-18):

- `"remoteControlAtStartup": true` in `claude/settings.json` connects every interactive session you
  start in a terminal, on all three profiles. It is the `/config` item "Enable Remote Control for all
  sessions". Claude Code ignores this key in a repo's `.claude/settings.json`; only user-level
  sources can turn it on. `/rc` inside a session disconnects that one session.
- `bin/claude-rc`, kept alive by the `claude-rc` launchd agent, is the server that lets the app
  start new sessions in `~/repos`. It hands Remote Control a copy of `claude/settings.json` taken at
  start, so shared-settings edits reach app-started sessions only after a restart (command in the
  script header).

Both run the Claude process on this machine; the app is only the screen and keyboard. Nothing is
reachable while the Mac sleeps, so it never idle-sleeps, on the charger or on battery:
`sudo pmset -a sleep 0`. The display still sleeps (`displaysleep 5`). A closed lid always sleeps.
This replaced a `caffeinate -dimsu` launchd agent, which also kept the display on.

Remote Control is one connection per session id. `claude --resume <id>` on a session that is still
open elsewhere starts without it ("another Claude Code on this machine already has Remote Control
for this conversation"). Fork instead (`clpf`, i.e. `--resume --fork-session`): the copy gets a new
session id and its own connection, and forks can be forked.
