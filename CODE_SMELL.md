Agents: write down any times you ran into code smell, or left some code smell to preserve backwards
compatibility, or just couldn't think of a clean way to do something, or left code smell because you
wanted to keep your changes targeted.

Use Pacific time for timestamps.

May 28 12:06pm PDT: EXAMPLE ENTRY. Left an example in CODE_SMELL.md so that other agents know what
format to follow.

Oct 31 9:03am PDT: TODO, Codex has no cc-state parity. ~/.codex/AGENTS.md (-> claude/AGENTS.md)
tells Codex to run `cc-state`, but nothing renders the files: the banners are a Claude-only mod
(claude/mods/pane-status), and Codex's `[tui] status_line`/`terminal_title` only take built-in
items. Fix: (1) port the hooks to ~/.codex/hooks.json (same schema; no StopFailure event; verify
pkill-guard/oom-guard parse Codex's PreToolUse/PostToolUse payloads); (2) an iTerm2 Python API
AutoLaunch script that watches ~/.cache/cc-state/ and sets each pane's badge/tab color, so banners
work for both agents.

Nov 18 1:20pm PST: cc-sessions re-reads every transcript on each launch (~6s for 3.4 GB, streamed into fzf
so the picker opens at once). No cache. A queued prompt that was later merged into a typed one shows
up as two rows, because both branches are in the transcript.

Dec 27 11:17am PST: /watch-writing `docs` mode was ported to the Google Docs connector and tested only
with API writes, never with Robbie typing in the browser. Untested paths and open tuning (poll cost,
the 180 s Bash backgrounding that may also hit `wait.py` in `file` mode) are listed in
docs/watch-writing-docs-connector.md.
