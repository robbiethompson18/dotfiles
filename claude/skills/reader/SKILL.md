---
name: reader
description:
  Look something up in, or add links to, Robbie's Reader, the iPhone app that holds his reading
  list. Use when Robbie runs /reader, asks whether something is in his reader or reading list, or
  asks to add an article, paper or post to it.
argument-hint: "[question or search | URL to add]"
---

# Reader

`~/repos/reader` fills the app every hour from the links Robbie texts himself on iMessage or sends
Klaus on Signal. Run its commands from that folder as `uv run python -m reader.cli <command>`.

The Reading List tab of his Stack doc was the list until 2026-12-28 and is deprecated. What it held
is still in the app. Never add to it.

## Is it in there?

`find "TEXT"` searches the library as of the last sync. It lists items that match, then articles
that only mention the text: tell Robbie which of the two it is. Try a few wordings, and part of the
URL if you have it. If he describes a document without naming it, work out which one he means first,
and say so if you inferred it.

If it isn't there, give him the primary link and its publication date, and offer to add it.

## Add

Link the document itself, not coverage of it.

1. `add "URL"`, or `add "URL" a few words of his own`. Add a note only if Robbie gave one.
2. Run `morning >> ~/Library/Logs/reader.log 2>&1` in the background. It fetches the text, records
   the audio, and copies both to the phone if it's in reach (otherwise iCloud Drive does). Without
   this step the link arrives with the next hourly run, at half past.
3. When it's done, run `find` for each link. `article` means readable offline; `link` means the fetch
   failed, and `data/records.json` says why. Tell Robbie which he got.

Robbie adds links himself by texting them to himself or to Klaus; those need nothing from you.

## Priority

Every item has a priority from P0 (read first) to P3, P2 unless set, and the app lists unread items
in that order. `priority N "TEXT"` sets it for every item with TEXT in its title or URL, prints
what it changed, and publishes. Run `find "TEXT"` first to see what would match; its second column
is the current priority. Then `push` copies the list to the phone if it's in reach. Robbie also
changes priorities in the app, and the later change counts.
