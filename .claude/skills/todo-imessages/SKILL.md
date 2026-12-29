---
name: todo-imessages
description:
  Triage the notes Robbie texts himself on iMessage since his last "done" marker. Reading
  links are already picked up by his Reader app, todos get listed in chat and worked through one at
  a time. Use
  when Robbie runs /todo-imessages or asks to go through his messages or notes to himself.
---

# todo-imessages

Robbie texts himself notes. When he has processed everything, he sends himself a marker like
`—————done—————`. This skill handles everything after the most recent marker.

This repo is public. Nothing from the notes goes into a file here.

## 1. Read the notes

```bash
python3 .claude/skills/todo-imessages/self_messages.py
```

It prints the last marker and every note since, oldest first. `--markers` lists recent markers.
Tell Robbie the marker date before anything else.

What the script already handles, so you don't redo it:

- `message.text` is NULL on recent macOS. The text is in `attributedBody`, which it decodes.
- There are two self-chats, one per handle (phone number, Apple ID email). It reads both and finds
  them from `destination_caller_id`, so no handle is hardcoded.
- Each note is stored twice (sent and received copy). It drops the second.
- iOS turns `--` into an em dash, so markers are matched on any dash type around the word "done".

`ATTACHMENT:` lines are real files (screenshots, PDFs). Read the images; they are often the note.

A long URL is sometimes split across two messages sent in the same second (the second starts
mid-token, e.g. with `.eyJ`). Treat the pair as one link.

## 2. Sort each note into one bucket

- **Reading**: articles, papers, videos, podcasts, tweets, books, and posts named without a link
  ("X post LW"). His Reader app takes these from the same notes by itself (step 3).
- **Todo**: anything with an action. Errands, people to contact, things to buy, book or apply for
  (application forms and residency pages are todos, not reading), things to look into.
- **Everything else**: blog post ideas, research ideas, journal entries, drafts of texts to other
  people, links to his own docs, chats and repos. List these under their own
  headings. Don't file them anywhere unless he asks; the Stack doc has a Blog ideas tab if he does.

Skip workout logs (lists of exercises, reps, runs) entirely. He writes them for himself; don't
list or mention them.

If a note fits two buckets (a contest announcement he probably wants to enter), treat it as reading
and also list the todo. If you can't tell what a note means, quote it and ask.

## 3. Check the reading reached the Reader

Don't file links anywhere. The Reader (`~/repos/reader`, the `reader` skill) reads these same notes
every hour and puts the reading in the app. The Reading List tab of his Stack doc was deprecated on
2026-12-28: never add to it.

For each reading link, run `uv run python -m reader.cli find "<part of the URL>"` in `~/repos/reader`.
If some are missing, run `uv run python -m reader.cli morning >> ~/Library/Logs/reader.log 2>&1`
there and look again. One that is still missing was sorted as not reading: add it with the `reader`
skill.

Work todos (Redwood, research ideas tied to his job) go in his separate Redwood stack doc, if he
asks for them to be filed. `~/.claude/docs/stack-doc.md` (private repo) has its URL, layout, and
how to add a sub-bullet. Load the `google-workspace` skill before the first Docs call.

## 4. Report

In chat, in this order: the marker date, how many reading links are in the Reader (and any that
aren't), a numbered todo list with the date of each note, then the other buckets. Group
todos that belong together. Then go through the todos with him one at a time.

## 5. Mark done

When Robbie says the batch is handled, ask. The Reader only sees notes that come after the last
marker, so first run its job once more (the `morning` command in step 3), then send the next marker:

```bash
python3 .claude/skills/todo-imessages/self_messages.py --mark-done
```

It sends `—————done as of M/D/YY—————` to the self-chat through Messages. If macOS blocks the
automation, ask Robbie to send the marker himself. Don't send it while todos are still open: the
marker is the only record of what has been processed.
