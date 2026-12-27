# watch-writing on the Google Docs connector

On 2026-12-27 `/watch-writing` stopped using the gvim bridge (`~/repos/gvim`, `gdoc.ts`) for Google
Docs and moved to the claude.ai Google Docs and Drive connectors. The skill's `docs` mode and
`claude/skills/watch-writing/gdoc.py` are the result. This note has what the skill text doesn't: why,
what was measured, and what is still untested.

## Why

Robbie writes in Google Docs in the browser and basically never in the gvim editor, but the watcher
still went through the bridge. That meant:

- Two identities. The bridge was signed into a personal Google account (gvim is an unverified OAuth
  app, so a Workspace account can't authorize it), while one-off edits from a session went through
  the connector as the account connected to Claude. Every watched doc had to be shared with the
  personal account.
- The mode guess failed. "The mirror file changed today" picked `gvim` mode even when he was typing
  in the browser, because the mirror syncs on its own. Replies then went into local notes he could
  not see.
- No tracked suggestions, and no links in footnotes.

What the bridge did better, and the port gave up:

- A free wait. `gdoc.ts wait` blocked in a shell until the doc changed. The connectors are model
  tools, so now every poll is a model turn (a Haiku subagent makes them).
- Merging. The bridge three-way merged. The connector writes by character position with a revision
  guard and is rejected when he typed since the read; the fix is read again, rebuild, send at once.

The gvim repo, its launchd service and the `~/gdocs` mirror were not touched.

## Measured (2026-12-27, two scratch docs)

- Subagents can call the connectors, three levels deep.
- Change signal: `read_doc`'s `revisionId` for a long doc (its result is saved to a file, so it
  costs the poller almost nothing). For a short doc, whose read comes back inline at thousands of
  tokens, the last `modifiedTime` in Drive `list_file_revisions`, which moved 2 to 12 s after every
  API write, with a `read_doc` every 2 minutes as a check.
- Drive `get_file_metadata` is useless for this: its `modifiedTime` stayed stale for over 2 minutes
  across three writes.
- Claude Code moves a subagent's foreground Bash command to the background after 180 s, which broke
  a 240 s wait. The longest poll sleep is 120 s.
- One poll is one Haiku turn and two tool calls: about 52k cache-read tokens at first, growing about
  1.5k per poll, and about 365 output tokens. Starting a poller costs about 45k cache-write tokens.
  At 20 s between polls that is about 160 polls an hour; two idle hours until the stop is about 90
  polls.
- A Haiku poller needs telling that "result exceeds maximum allowed tokens, saved to file" is a
  normal answer. Without that it quit after six polls.
- From a write to the start of a pass took about 30 s on the short doc. A first pass on the long
  doc took about 70 s.

## Not tested

- Robbie typing in the browser. Every test change was an API write. Long docs use the same signal
  the bridge polled; the revision list on short docs is unverified for typing, which is why the
  check read exists.
- `--tab` on a doc with more than one tab, and docs much over 140 KB of JSON (a 370 KB single-tab
  doc dumped and planned edits correctly, with no write sent).
- A table or footnote made as a suggestion.
- The 60 s and 120 s poll tiers, the two-hour stop, replacing a poller whose context filled, and the
  switch to `read_doc` polling after the revision list misses changes: covered only by a
  fake-transcript run.
- The Chrome image route after the port (`gdoc-images.md` changed only where it named `gdoc.ts`).

## Open

- Poll cost: longer intervals, or a slim custom agent definition for the poller to cut its base
  context.
- `gdoc.py tick` deletes the poller's own unchanged `read_doc` copies from Claude Code's
  `tool-results` folder (about 120 KB each on a long doc). Other agents' reads are left alone.
- `file` mode's `wait.py` blocks for up to 540 s and may hit the same 180 s backgrounding.
