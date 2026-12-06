# Agent and editor writing the same file

Decided 2026-12-06. Read before changing how `/watch-writing` edits a file Robbie has open, or the
VS Code save-conflict setting.

## The problem

Robbie writes posts in VS Code (autosave after 1 s, Prettier on manual save) while the
`/watch-writing` subagent edits the same file. VS Code reloads a file changed on disk only when the
buffer has no unsaved edits. He's usually mid-sentence, so the buffer is dirty, and the next
autosave hits "the content of the file is newer". Before this change he got that dialog over and
over, and Overwrite threw the agent's edit away.

Only the editor knows which version the buffer started from, and VS Code doesn't expose it. The
agent can stand in for it: its own pass is the only other writer, so a save that undoes the pass
must have started from the file as it was before the pass.

## The fix

- `vscode/settings.json`, `[markdown]`: `files.saveConflictResolution: overwriteFileOnDisk`. No
  dialog; his save always wins on disk. The setting can be set per language, so it only applies to
  markdown.
- `claude/skills/watch-writing/restore.py`: the watcher snapshots the file before (`start`) and
  after (`end`) every pass. At the next pass's `start` it runs
  `git merge-file <now> <before-pass> <after-pass>`. If his save dropped the pass's edits, they come
  back, merged with what he typed. It does this once per pass, so a second revert counts as
  deliberate. Where both sides changed the same lines it runs with `--ours`: his side wins there and
  the pass's other edits still merge back. Without `--ours` most restores failed (2026-12-06): the
  "after" snapshot includes whatever he typed during the pass, so his later typing in that paragraph
  conflicted and sank unrelated fixes like a heading's capitalisation.

This is the same trick gvim's file mirrors use for Google Docs (`editedFrom` in
`~/repos/gvim/docs/file-mirror.md`), moved into the watcher so it needs no server.

## Options not taken

- Three-way merge in the editor at save time: the best fix in vim (`git merge-file` in a
  `BufWriteCmd`), but VS Code would need an extension.
- Agent edits the open buffer instead of the file: needs a VS Code extension, or Neovim's RPC.
- Agent waits until the buffer is clean: with 1 s autosave that's almost always true, and the race
  is in the second before an autosave.
- Write in Google Docs (`/watch-writing` docs mode): no collisions, but no Prettier or exact
  markdown.

## Known gaps

- The merge runs word by word (each word on its own line for `git merge-file`), because a line-level
  merge counted a whole paragraph, or a run of list items, as one block: his typing anywhere in it
  sank the agent's fix (2026-12-06, a typo fix in a list he was extending). A fix to a word he also
  changed still loses to his side and is redone next pass.
- Text he typed during a pass and then deleted before his stale save can come back. The watcher
  already avoids those paragraphs, except for `@c` notes.
- Only `/watch-writing` restores edits. Other agents editing a file he has open still lose to his
  autosave, now silently. The personal-website `CLAUDE.md` rule (check a few seconds later that the
  answer is still there) covers them.
