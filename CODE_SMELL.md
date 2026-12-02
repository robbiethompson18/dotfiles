Agents: write down any times you ran into code smell, or left some code smell to preserve backwards
compatibility, or just couldn't think of a clean way to do something, or left code smell because you
wanted to keep your changes targeted.

Use Pacific time for timestamps.

May 28 12:06pm PDT: EXAMPLE ENTRY. Left an example in CODE_SMELL.md so that other agents know what
format to follow.

Oct 31 9:03am PDT: TODO, Codex has no cc-state parity. ~/.codex/AGENTS.md (-> claude/CLAUDE.md)
tells Codex to run `cc-state`, but nothing renders the files: the banners are a Claude-only mod
(claude/mods/pane-status), and Codex's `[tui] status_line`/`terminal_title` only take built-in
items. Fix: (1) port the hooks to ~/.codex/hooks.json (same schema; no StopFailure event; verify
pkill-guard/oom-guard parse Codex's PreToolUse/PostToolUse payloads); (2) an iTerm2 Python API
AutoLaunch script that watches ~/.cache/cc-state/ and sets each pane's badge/tab color, so banners
work for both agents.

Nov 18 1:20pm PST: cc-sessions re-reads every transcript on each launch (~6s for 3.4 GB, streamed into fzf
so the picker opens at once). No cache. A queued prompt that was later merged into a typed one shows
up as two rows, because both branches are in the transcript.

Dec 2 11:32am PST: TODO, delete `~/.claude-redwood` (the old Redwood API-key Claude profile). Its `clo` aliases
and every repo reference were removed on Dec 2 (d254cbf), once the SSO profile (`clr`,
`~/.claude-rwrs`) worked. The folder was kept only because two sessions started on Nov 25 were still
running on it (security-research, sapient). Check with
`for p in $(pgrep -f claude); do ps eww -p $p | grep -q CLAUDE_CONFIG_DIR=$HOME/.claude-redwood && echo $p; done`;
once that prints nothing, `rm -rf ~/.claude-redwood`. Also decide whether
`~/.config/redwood/anthropic-api-key` is still needed: nothing in dotfiles reads it any more.
