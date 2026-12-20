# Personal-repo conventions

> Rules that apply in repos Robbie owns, not in work repos. Pulled into each personal repo's
> `AGENTS.md` via `@~/.claude/personal-repo-rules.md`. Global rules that apply everywhere live in
> `~/.claude/CLAUDE.md`.

## Memory and docs

Durable context lives in git, not in Claude Code's machine-local memory system. Storage locations,
by content type:

- **One-line behavioral rules** (dos/don'ts, conventions) → the current repo's `AGENTS.md`, or
  `AGENTS.local.md` for machine-specific/personal rules (gitignored).
- **Longer reference docs** (5–300 lines: incident writeups, architecture, gotchas, repros) →
  `docs/*.md` in the current repo. Flat by default; add a topic subfolder (`docs/runbooks/`,
  `docs/investigations/`) only once several docs of one kind pile up. Local-only docs go in
  `docs/local/` (gitignored).
- **How to use one directory's code** (commands, formats, conventions, nothing dated) → that
  directory's `AGENTS.md`. Claude Code loads a nested `AGENTS.md` whenever an agent reads a file in
  that directory, so keep it to usage and keep it short.
- **No `README.md` files.** Agents are the readers, not GitHub visitors. Usage goes in the nearest
  `AGENTS.md`, results and write-ups go in `docs/`. A results table beside the code rots unseen,
  because whoever makes the next run never looks there. Env fixtures that ship a README to a model
  are not docs and keep their name.
- **Cross-project rules** → `~/.claude/CLAUDE.md` (global) or this file (personal repos only). Only
  when Robbie explicitly asks — don't assume something is global.

Agent-written docs go in `docs/` alongside human docs. Make sure `docs/` isn't a published site
(Mintlify `docs.json`, `mkdocs.yml`).

Every agent-relevant doc must be indexed by a one-line reference under a `## Docs` section in the
nearest `AGENTS.md`, so future sessions know the file exists:

```
- [Title — when to read this](docs/thing.md) — short gloss of contents
```

Behavioral rules (one-liners) do **not** go into docs — docs are lazy-loaded, but behavioral rules
need to always apply, so they go directly in `AGENTS.md`.

Instruction files are named `AGENTS.md`, never `CLAUDE.md`, and there are no symlinks between the
two names. Claude Code reads `AGENTS.md` natively, and Codex reads nothing else. A `CLAUDE.md` or
`CLAUDE.local.md` anywhere at or above the working directory makes Claude Code stop loading every
`AGENTS.md` unless the both-files setting is on, so don't create one. Claude Code never reads
`AGENTS.local.md` on its own: each repo's root `AGENTS.md` ends with an `@AGENTS.local.md` import
line, and a nested `AGENTS.md` needs its own import line before a local file beside it loads. The
one exception to the naming is the global file, which Claude Code only finds as
`~/.claude/CLAUDE.md`.

Agents underuse `CODE_SMELL.md`; when you notice or leave debt, add a dated note to the current
repo's top-level `CODE_SMELL.md` instead of relying on memory.

## Shipping

If asked to ship any changes, also ship unstaged or committed changes to markdown files, possibly in
a separate commit. Do not worry about stashing these changes.

When working in `/Users/robbie/repos/dotfiles` or `/Users/robbie/repos/dotfiles-private`, after
making a change, you are welcome to ship it without waiting for a separate ship request.

## Other agents

Other agents might be editing the same checkout as you. Do not use worktrees. Don't stash changes of
a live working agent. Depending on the repo and context, the best course is one of:

1. Create a fresh checkout of the repo
2. Just keep working in the same checkout, ship everything all at once with little regard for clean
   commits
3. Ship existing work, discard it, or put it on a closed PR.

If it's not obvious which, ask Robbie.

## Tooling

- Use Ruff exclusively for Python linting and formatting.
- Repos use `.envrc` and `.envrc.local` (direnv).

## Development server

- Robbie will typically use `prd` to start the dev server.
- This runs `pnpm run dev` and logs output to a directory-specific path.
- Logs are written to `/tmp{PWD minus HOME}/dev-output.log` (e.g., `~/repos/platform` →
  `/tmp/repos/platform/dev-output.log`).
- These are **local dev server logs only**, not production logs. There is no access to production
  logs from here.
- You should check these logs when you're helping the user debug local dev issues.
- To find the log file for the current project, check `/tmp/repos/<project-name>/dev-output.log`.
