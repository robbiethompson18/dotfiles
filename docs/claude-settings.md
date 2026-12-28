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

Effort is one case of that. Since 2026-12-27 the shared file has no top-level `effortLevel`, only
per-model entries under `modelSettings`: `high` for Fable 5.2 and 5.1, `medium` for Opus 5.6 and
5.5, Sonnet 5.6 and Haiku 5.5. Those are the API's own defaults, which is what Robbie wants
everywhere. Claude Code's built-in default differs for one model: it sends `medium` for Fable 5.2.
Before that date the shared file had a top-level `effortLevel: "high"`, which put every model at
`high`, because a top-level key in a `--settings` file beats a per-model key in a profile's own
file.

- Keys are full model IDs, so a new model needs a new entry. Without one it gets Claude Code's
  built-in default.
- `/effort <level>`, or Enter in the `/effort` or `/model` slider, saves the pick to the profile's
  own file under `modelSettings`. The shared entry for that model shadows it, so the save does
  nothing at the next launch through the alias. Shift+Up/Down, `s` in the slider and `--effort` are
  for the session only and save nothing (per the docs, not tested here). There is no setting that
  turns saving off.
- `CLAUDE_CODE_EFFORT_LEVEL=auto` (shell or the settings `env` block) makes Claude Code send no
  effort at all, so the API default applies to every model, current and future. Not used, because
  the variable also beats `--effort` and, per the docs, `/effort`: effort could not be changed in a
  session.
- A top-level `effortLevel` in a profile's own file is ignored for Opus 5.5, Sonnet 5.5, Haiku 5.5,
  Fable 5.2 and newer (by design, per the settings reference; tested 2026-12-17 on 2.1.352). The
  per-model key works there. So for launches that bypass the alias, each profile's own file carries
  `"modelSettings": {"claude-fable-5-2": {"effortLevel": "high"}}`, set by hand on one Mac, not by
  `setup-symlinks.sh`.
- `echo $CLAUDE_EFFORT` in a session shows the level, except under `CLAUDE_CODE_EFFORT_LEVEL=auto`,
  where it prints `high` for every model although nothing is sent. To see what is really sent,
  point `ANTHROPIC_BASE_URL` at a local server that logs `output_config` from the request body
  (how the above was tested, 2026-12-27 on 2.1.358).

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
