---
name: dl
description:
  Deeplink. Give Robbie the full local path to a file so he can click it open in his editor. Only
  when Robbie runs /dl.
argument-hint: "[file or description]"
---

# Deeplink

Robbie wants a link to a file. A deeplink is the full absolute local path, not a URL and not a
repo-relative path:

`/Users/robbie/repos/dotfiles/claude/AGENTS.md`

Which file:

- If he named or described one, find it (search if you have to) and confirm it exists.
- If not, use the file this conversation is about: the one you just wrote, edited, or mentioned.
- If several fit, list each path on its own line.

Append `:<line>` when a specific spot matters (`/Users/robbie/repos/x/foo.py:42`). Pass the path(s) to
the `link` tool (`mcp__pane-status__link`) so they show above his prompt, then reply with the
path(s) in backticks and nothing else unless something was ambiguous.
