---
name: reader
description:
  Look something up in, or add links to, Robbie's Reader, the iPhone app that holds his reading
  list. Use when Robbie runs /reader, asks whether something is in his reader or reading list, or
  asks to add an article, paper or post to it.
argument-hint: "[question or search | URL to add]"
---

# Reader

The app is filled from the Reading List tab of Robbie's Stack doc by `~/repos/reader`. Run its
commands from that folder as `uv run python -m reader.cli <command>`.

## Is it in there?

`find "TEXT"` searches the library as of the last sync. It lists items that match, then articles
that only mention the text: tell Robbie which of the two it is. Try a few wordings, and part of the
URL if you have it. If he describes a document without naming it, work out which one he means first,
and say so if you inferred it.

If it isn't there, give him the primary link and its publication date, and offer to add it.

## Add

Link the document itself, not coverage of it.

1. Call the Google Docs connector's `read_doc` on the Stack doc (ID in `~/.claude/docs/stack-doc.md`).
   The result is saved to a file because it's large.
2. `file SAVED_FILE "URL" "URL a few words of his own"` prints the arguments for `update_doc`, and
   any links that were already listed. Add a note only if Robbie gave one.
3. Call `update_doc` with exactly those arguments. If the revision is rejected, start again from 1.
4. Run `morning >> ~/Library/Logs/reader.log 2>&1` in the background. It fetches the text, records
   the audio, and copies both to the phone if it's in reach (otherwise iCloud Drive does). Without
   this step the links arrive at 5:30 the next morning.
5. When it's done, run `find` for each link. `article` means readable offline; `link` means the fetch
   failed, and `data/records.json` says why. Tell Robbie which he got.
