# dotfiles

@~/.claude/personal-repo-rules.md

Robbie's dotfiles, synced across machines. macOS first, Linux supported. `cd bin && sh install.sh`
sets up a new machine; `new_laptop_setup.md` has the manual steps after that. `claude/AGENTS.md` is
the global agent config (symlinked to `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md` by
`bin/setup-symlinks.sh`); `claude/personal-repo-rules.md` holds the conventions that only apply in
his personal repos.

## Docs

- [Claude settings — read before editing anything under claude/, or when a symlink into ~/.claude looks wrong](docs/claude-settings.md)
  — public-repo rule, the 2026-09-07 history purge, what setup-symlinks.sh links where
- [Agent and editor writing the same file — read before changing how /watch-writing edits a file Robbie has open, or VS Code's save-conflict setting](docs/agent-edit-collisions.md)
  — why autosave overwrote agent edits, the overwrite-silently + merge-back fix, options not taken
- [watch-writing on the Docs connector — read before changing how /watch-writing reads, polls or edits a Google Doc, or bringing back the gvim bridge](docs/watch-writing-docs-connector.md)
  — why the bridge was dropped on 2026-12-27, measured poll cost and change signals, what is still
  untested
- [AGENTS.md instead of CLAUDE.md — read before adding a CLAUDE.md, CLAUDE.local.md or instruction-file symlink anywhere, or when a repo's instructions don't load](docs/agents-md.md)
  — tested loading rules for the two names, the both-files setting, why the global file is still
  linked as CLAUDE.md, how AGENTS.local.md gets loaded
- [Kinesis keyboard — read before changing macro keys or the keyboard layout](kinesis/README.md) —
  hk→F-key map, v-Drive push workflow, layout file syntax

## Tests

Don't write tests in this repo. It's too small for them to pay off; verify changes by running them.

## Skills

Never set `disable-model-invocation: true` on a skill in `claude/skills/`; guard a skill with "Only
when Robbie runs /name" in its description instead. The flag hides the skill from the model's skill
list, so only `/name` at the very start of a message runs it, and on 2026-12-02 Claude Code failed
to recognise a mid-sentence "good to /rt?" at all.

## Local instructions

Machine-local, uncommitted instructions go in `AGENTS.local.md` beside this file (gitignored).
Claude Code loads it through the import on the last line. Codex and other agents don't expand
imports: read that file yourself if it exists.

@AGENTS.local.md
