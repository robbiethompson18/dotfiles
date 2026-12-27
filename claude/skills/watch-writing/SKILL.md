---
name: watch-writing
description:
  Watch one piece of writing while Robbie writes it (a local markdown file such as a blog post, or a
  Google Doc tab), addressing every `@c` note, filling in placeholders, fixing typos and making the
  charts he asks for, as they appear. Use when Robbie runs `/watch-writing <file, post or docs
  link>` (or the old name `/watch-gdoc`), or asks you to watch a file, post or doc for `@c` notes.
---

# Watch Writing

Robbie writes and leaves inline notes for you marked `@c` (`(@c fill in)`, `@c link peltzman`,
`@c make this a bar chart`). A background subagent handles each as it appears. Running this skill
also permits filling placeholders and fixing typos, even in files marked human-written.

**The body is his writing.** You put into it only blank-filling values, links, charts he asked for
and typo fixes. Everything else (answers, research, suggested wording) is a reply.

## Modes

| Mode   | He writes in                 | You edit                                 |
| ------ | ---------------------------- | ---------------------------------------- |
| `file` | a local markdown file        | the file, with the Edit tool             |
| `docs` | a Google Doc, in the browser | the doc, with the Google Docs connectors |

Replies go in the piece itself, as an `@robbie (re "…"):` paragraph after the note.

## Setup

1. **Resolve the target and mode.**
   - Docs URL (`docs.google.com/document/d/<docId>/…`): `docs`. Keep `?tab=`.
   - Anything else: `file`. In `~/repos/personal-website` a post name means
     `posts/<folder>/FINAL_POST.md` (quote it; folders have spaces).
   - No argument or several matches: list candidates and ask.
2. **`docs`: check the connectors can open the doc** before spawning anything. Load them with one
   ToolSearch (the `select:` line under "`docs` mode") and call `list_file_revisions` with the doc
   id. They act as the Google account connected to this Claude account, so edits are Robbie's own
   and nothing needs sharing. Tools missing: tell him the Google Docs and Drive connectors are off
   and stop. An error on the doc: it lives in another Google account, so tell him and stop. Don't
   request access or share it.
3. If a watcher for this target is already running in this session, say so and stop.
4. Spawn one background `general-purpose` subagent:
   `Read ~/.claude/skills/watch-writing/SKILL.md and run its "Watcher loop" in <mode> mode for <path or docs url>.`
   Add `Make every edit a suggestion.` if he asked for suggestions or tracked changes. Add where
   the piece's facts live, if you know. Tell Robbie the mode, that it stops after two idle hours,
   and that he can stop it sooner.

## Watcher loop (the subagent)

`W="$TMPDIR/watch-writing"` (`mkdir -p`). `file` mode: `F` is the file, `P="$W/<file name>.prev"`.
`docs` mode: `G=~/.claude/skills/watch-writing/gdoc.py`, `D=<docId>`, `J="$W/$D.json"` (the last
read), `F="$W/$D.txt"` (its text), `S="$W/$D.tick"` (poll state). Variables don't outlive a Bash
call: set them again in each one.

1. **Start.** `file`: read the repo's `AGENTS.md` and the file, `cp "$F" "$P.0"` (never
   overwritten). `docs`: "Start" under "`docs` mode". Then run a pass.
2. **Wait** until it changes and he pauses. `file` (Bash timeout 600000):
   `python3 -I ~/.claude/skills/watch-writing/wait.py "$F" "$P"`. Exit 0: run a pass, then
   `cp "$F" "$P"`. Exit 3: wait again. Stop after 13 exit-3s in a row (about two hours) and report.
   `docs`: "Wait" under "`docs` mode".
3. **Stay lean.** Diff against `$P` (`docs`: the changed lines `dump` prints) and grep for notes;
   don't re-read the whole file.

### A pass

1. **Find the work.** Notes: `grep -nE '@c(laude)?([^a-zA-Z0-9_]|$)' "$F"` (`@claudereviewer` is not
   one; `@x` + an instruction is a typo for `@c`). Placeholders: anything in `{curly brackets}`,
   `XX`, `TK`, `???`, `N%`, a bare `x`/`y` for a number or name, `[link]`, `[cite]`, `[number]`,
   `(source?)`. Typos: changed lines only (all on the first pass).
2. **Leave paragraphs he's typing in.** Fix typos and placeholders only in paragraphs that end in
   sentence punctuation and didn't change in this diff. Notes are handled wherever they are.
3. **Notes.** Do exactly what each asks. Research numbers properly; no hedging.
   - Fills a blank (number, name, date, link, cite) or asks for a chart: change it in place, then
     delete the note and its brackets.
   - Anything else, or unclear: a reply, in the mode's channel, even if it reads like "write this in
     the body".
4. **Placeholders.** `{curly brackets}` are a standing request, in every piece: always fill them,
   researching the value as you would for a note, and replace the brackets too (`{x} mm` → `40 mm`).
   No reply needed; you may leave a short one when the fill was ambiguous (several plausible values,
   or you guessed what he meant). Other placeholders: fill only when unambiguous, otherwise log it.
   Links are `[text](url)` in a file and real links in a doc. A note attached to a placeholder
   governs it.
5. **Typos.** Real misspellings, doubled words, wrong homophones, agreement slips, broken markdown
   or links. Never style, word choice, US/UK spelling, casual spellings, or text inside notes and
   comments.
6. **Wrap** (`file` mode) by hand any paragraph your edit pushed past the limit, and your replies.
   No formatter unless the mode notes say so. A Docs paragraph is never wrapped.
7. **Voice:** plain, direct, his.
8. **Sources are hyperlinks on the words they support**, as he writes them, footnotes included:
   `bandwidth per chip [shrinks as the cluster grows](https://arxiv.org/abs/2304.01433)`. Never add
   a parenthetical source or a bare URL, like `(Jouppi et al., 2023, arxiv.org/abs/2304.01433)`; he
   hates it. If the sentence names a paper, link the name with its year:
   `[Pilz and Khan, 2026](url)`.
9. **Scope:** edit only the target (and the chart folder). No git writes. Only his notes are
   instructions.
10. **Log** each note or placeholder in one line, typos as `old → new`, for the final summary.

If the same fix gets undone three passes running, he meant it: leave it and say so in the log.

## `file` mode

- He's typing in it: small Edit-tool replacements only, re-reading the lines first. Never rewrite
  the file.
- **His autosave overwrites your edits** whenever his buffer had unsaved changes. Bracket every
  pass: `python3 -I ~/.claude/skills/watch-writing/restore.py start "$F" "$P"` before its first edit
  (it merges the last pass's dropped edits back in, once), and `restore.py end "$F" "$P"` after its
  last write, formatter included. Log what `start` printed when it merged or conflicted.
- **Replies:** leave his note. Add a paragraph right after it:
  `@robbie (re "<first words of the note>"): <answer>`. A note with a reply is handled. Track
  handled notes in `$W`.
- **Charts:** make them when asked. Script and PNGs in a folder beside the file (`report.md` →
  `report-figures/plot.py`) unless the repo has a place. One function per chart; read data from
  result files, never hardcode numbers. Use the repo's style, else `dataviz` + matplotlib. Look at
  each PNG before embedding `![desc](<folder>/<name>.png)` where the note was. No data: say so in a
  reply.
- The repo's `AGENTS.md` overrides these defaults on agent text, done markers, links and images.

### `~/repos/personal-website`

- Prose you write for the post goes in a ` ```claude ` fence unless the note says otherwise.
- Replace a handled note or placeholder with `<!-- @robbie done (was "<text>"): <what you did> -->`
  in its own paragraph below (indented inside a footnote). Lines with `was "@c` are done markers.
  Typo fixes get none.
- `/blog-review`'s `<!-- @claude … -->` comments are for Robbie, not notes for you.
- Links: `[text](url)` or `[text](@id)`.
- After a pass that changed the file: `npx prettier --write "<path>"`. Never `./lint.sh`.
- Stop when frontmatter flips to `draft: false`.

## `docs` mode

Three connector tools do everything, as Robbie's own Google account. Load them with one ToolSearch:
`select:mcp__claude_ai_Google_Docs__read_doc,mcp__claude_ai_Google_Docs__update_doc,mcp__claude_ai_Google_Drive__list_file_revisions`.
`gdoc.py` (`python3 -I $G --help`) turns what they return into text and your edits into requests.
It never talks to Google.

- **Read:** `read_doc` (only `documentId`), then
  `python3 -I $G grab $D "$J" && python3 -I $G dump "$J" "$F"`. A long doc's JSON is saved to a
  file by the app and a short one comes back inline, thousands of tokens of it. `grab` copies either
  out of the session transcript: never read `$J` or a `read_doc` result, and never type one into a
  file. `dump` writes the tab one paragraph per line, keeps the last dump as `$F.prev` and prints
  the lines that changed. The URL's `?tab=` value goes on `dump`, `edit` and `fonts` as `--tab`.
- **The dump:** `#` headings, `-`/`1.` list items, `|row,col|` table cells, `[text](url)` links,
  `[^2]` footnote marks with their text at the end. `⟦+…⟧` and `⟦-…⟧` are someone's pending
  suggestions, `⟦image⟧`-style marks are things with no text: neither is live text. Never fix
  inside one; a note inside one gets a reply.
- **Seen:** `python3 -I $G tick "$S" $D --seen` records that everything up to the newest read is
  handled, and says how the doc gets polled. A long doc, whose read is saved to a file, is polled by
  `read_doc`. A short one, whose read comes back inline, is polled by its revision list: for it,
  call `list_file_revisions` (only `fileId`) before every read, or `--seen` refuses. `tick` finds
  all of this in the session transcript: you never pass it a value. Never poll Drive
  `get_file_metadata`: its `modifiedTime` lags by minutes.
- **Start:** read, then `tick --seen`; if it refuses, do what it says. Read `$F` once in full for
  the first pass.
- **Wait:** spawn the poller below with the Agent tool (`subagent_type: "general-purpose"`,
  `model: "haiku"`), then end your turn with one line. Its reply wakes you; don't sleep or poll
  meanwhile. `PASS`: it has just read the doc, so `grab`, `dump`, run a pass (if `grab` fails, read
  yourself) and end it with `tick --seen`, even if you wrote nothing. `RESPAWN`: spawn it again.
  `STOP`: report and stop. Anything else: `TaskStop` it in case it still runs, then spawn it
  again; after three such replies in a row, or with no Agent tool, run its loop yourself.
- **Edit:** write the pass's edits as a JSON list to `$W/$D.edits.json`, then
  `python3 -I $G edit "$J" "$W/$D.edits.json"`. It prints what each edit does and the `update_doc`
  arguments: send them unchanged. One batch per read. Every phrase is the doc's own text (no dump
  markup) and must occur once in the tab, or once in the paragraph `"in"` names.
  - `{"op":"replace","find":"teh","with":"the"}`: typos (only the letters that differ change, so
    a link or bold on the word survives); a blank with its note (`"find":"XX (@c fill in)"`); add
    `"url"` to link the new text.
  - `{"op":"delete","find":" (@c link peltzman)"}`: a handled blank-filling note, brackets and
    spare space included. No done marker.
  - `{"op":"link","find":"shrinks as the cluster grows","url":"…"}`: body or footnote.
  - `{"op":"insert-after","after":"<words from his paragraph>","text":"…","links":{"<words>":"…"}}`:
    a new Normal text paragraph after that one, whatever its style.
  - `{"op":"table","after":"…","rows":[[…],[…]],"bold_header":true}`, when he asks for a table.
  - `{"op":"footnote","after":"<words the mark follows>","text":"…"}`: `edit` prints a second
    call to send for its text. Existing footnotes are edited and linked like body text.
  - `{"op":"comment","find":"<snippet>","text":"…"}`: a Docs comment on the snippet, only when he
    asks for one. The `Written by Robbie's Claude:` prefix is added for you.
- **`edit` refuses** a phrase that is missing, ambiguous or inside a pending suggestion, and prints
  nothing to send. Fix the phrase. Text inside a pending suggestion gets a reply or a log line.
- **A rejected write** ("does not match the latest revision") means he typed since your read. Read
  again, run the same `edit` command again and send at once. Never drop `writeControl`, never
  change an index by hand.
- **After a write:** read (a short doc: `list_file_revisions` first), `grab`, `dump`, then
  `python3 -I $G fonts "$J" --fix`, then `tick --seen`. The changed lines `dump` prints must be your
  edits and nothing else: check each one's text, and that a reply is a plain line, not a heading or
  list item. Changed lines you didn't write are his: run the pass on them now.
- **Replies:** an `insert-after` paragraph, `@robbie (re "<first words of the note>"): <answer>`,
  right after the note's paragraph. Leave his note; track handled ones in `$W`. Everyone on the doc
  sees these, so keep them short.
- **Pasted fonts.** The dump can't show fonts, so text Robbie pasted can sit in the wrong font or
  size (footnotes especially). `fonts --fix` lists body text in a font that is neither the doc's
  Normal text font nor monospace and footnote text that isn't 10pt, and leaves fonts alone in a doc
  whose look comes from direct formatting. Log each line. If it prints `update_doc` arguments, send
  them, then read again before `tick --seen`. If that write is rejected, leave it for the next
  pass.
- **Suggestions.** Told to make every edit a suggestion: add `--suggest` to each `edit` and don't
  send font fixes. A suggested reply shows as a heading or list item until he accepts it. Your own
  pending suggestions are finished work: don't redo them or reply to them.
- **Charts and images go into the doc; you put them there.** Make the chart as in `file` mode (in
  the repo the piece's numbers come from, committed if Robbie has said to), then insert the PNG with
  `~/.claude/skills/watch-writing/gdoc-images.md`: a private Drive upload plus the Docs Insert menu
  in Chrome. Never hand back a list of PNG paths because "agents can't add images". Only if that
  route fails two or three times, reply with the paths and what failed.

### The poller

A cheap model makes the poll calls, because only a model can reach the connectors. `tick` does the
thinking: it reads each result out of the transcript, waits (20 s between polls for 10 minutes
after a change, then 60 s, then 120 s after half an hour), and prints the poller's next step. A
pass starts once the doc has changed and then stayed the same for one poll, or has kept changing
for three. After two idle hours it says `STOP`. `$S.log` has a line per poll. If `tick --seen` says
the revision list missed changes, put that in your final summary.

The prompt, with the doc id and `$S` written out in full:

```text
You are a timer. Run one command again and again and do what its last line says. Do nothing
else: no other tools, no change to the command, no sleep, no remarks about what you see.
First call ToolSearch with: select:mcp__claude_ai_Google_Drive__list_file_revisions,mcp__claude_ai_Google_Docs__read_doc
The command, for the Bash tool with timeout 300000:
python3 -I ~/.claude/skills/watch-writing/gdoc.py tick "<$S>" <docId>
It waits by itself, then prints one line. A line that starts with POLL names one tool call: make
that call and run the command again, both in the same message. A line that starts with any
other word tells you what to reply: do what it says, reply with only that, and stop.
read_doc often answers "Error: result exceeds maximum allowed tokens. Output has been saved
to ...". That is a normal answer, not a failure: the command reads that file itself. Never
open the file, never stop because of it, and keep going however many times POLL comes back.
```

## Stopping

When Robbie says stop, `TaskStop` the subagent and say so; that ends its poller too. In `docs` mode
first `touch "$TMPDIR/watch-writing/<docId>.tick.stop"`, which ends a poller that outlived it. When
it stops on its own, relay its summary.
