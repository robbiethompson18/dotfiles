---
name: watch-gdoc
description:
  Watch one Google Doc tab while Robbie writes it (usually in gvim), addressing every `@c` note,
  filling in placeholders and fixing typos as they appear. Use when Robbie runs
  `/watch-gdoc <docs or gvim link>` or asks you to watch a Google Doc for `@c` notes.
---

# Watch Google Doc

The Google Doc version of `/watch-writing`. Robbie writes in a Google Doc (usually through gvim,
his vim-mode markdown editor for Docs at `http://docvim.localhost`) and leaves notes for you
inline, marked `@c` (e.g. `(@c fill in)`, `@c link peltzman`). A background subagent watches the
doc and handles each note as it appears, so he never has to ask. It also fills in placeholders and
fixes typos: running this skill is his explicit permission for those two.

**The doc body is Robbie's writing, not yours.** The only things you write into it are a value
that fills a blank in his own sentence (`an H100 costs $x`) and typo fixes. Everything else you
produce goes in `// claude:` lines, which only he sees (see "Local notes" below). He moves what he
wants into the doc himself.

You read and write the doc through `~/repos/gvim/scripts/gdoc.ts`, which goes through the local
gvim server. You edit a local markdown copy with your normal file tools, then push. Robbie's open
gvim tab checks the doc every 5s and three-way merges your push into his buffer, so you never
clobber what he's typing (a same-paragraph clash becomes a merge conflict, not a lost edit).

## Setup (`/watch-gdoc <link>`)

1. **Resolve the link** to a Docs URL. A gvim link
   (`http://docvim.localhost/open?url=<encoded docs url>`) carries it URL-encoded in `url`. Keep
   the `?tab=` param: it picks the tab. No link: ask.
2. **Check the server:** `curl -sf http://127.0.0.1:7108/api/auth` must say `"authed":true`. Not
   running or not signed in: tell Robbie (`launchctl kickstart -k gui/$(id -u)/com.robbie.gvim`,
   then sign in at `http://docvim.localhost`) and stop.
3. **No duplicate watchers.** If a watcher subagent for this doc is already running in this
   session, say so and stop.
4. **Spawn one background `general-purpose` subagent** with this prompt, filled in:
   `Read ~/.claude/skills/watch-gdoc/SKILL.md and run its "Watcher loop" for <docs url>.`
   Tell Robbie it is running, that it stops on its own after two hours without a change to the
   doc, and that he can stop it sooner by saying so.

## Watcher loop (the subagent)

Work file: `F="$TMPDIR/watch-gdoc/<docId>.<tabId>.md"` (`mkdir -p` the folder). `G="node
$HOME/repos/gvim/scripts/gdoc.ts"`.

1. **First pull:** `$G pull "$F" "<docs url>"`. Then run one pass (below) straight away.
2. **Loop:** `$G wait "$F"` (Bash timeout 600000). It blocks until the doc changes and Robbie
   pauses (10s quiet, or 60s of continuous edits). Exit 0: `$G pull "$F"`, run a pass. Exit 3 (9
   minutes, no change): loop again. Stop after 13 timeouts in a row (about two hours idle) and
   report that you stopped.
3. **Keep your context lean.** Most passes have nothing to do. Don't re-read the whole file each
   pass if a `grep` and a diff against the previous pull (`cp "$F" "$F.prev"` before pulling) tell
   you what changed.

### A pass

1. **Find the work.** `@c` notes: `grep -nE '@c([^a-zA-Z0-9_]|$)' "$F"`. `@claude` and
   `@claudereviewer` are not `@c` notes. Placeholders: `XX`, `TK`, `???`, `N%`, `x months`-style
   blanks, `[link]`, `[cite]`, `[number]`, `(source?)` and similar. Typos: in the lines that changed
   since the last pass (the whole doc on the first pass).
2. **Only touch finished paragraphs.** Fix typos and fill placeholders only in a paragraph that
   ends in sentence-ending punctuation and didn't change in this pass's pull (diff against
   `$F.prev`). A paragraph he edited since the last pass is one he's actively typing in: editing
   it races his keystrokes into a merge conflict in his editor. Pick it up on a later pass once it
   has settled. `@c` notes are the exception: handle them wherever they are.
3. **`@c` notes.** Do exactly what each asks and nothing more. When he asks for a number, research
   it properly and give it without hedging. Where the answer goes depends on what the note asks
   for:
   - **A blank in his sentence** (a number, name, date, link or citation, e.g.
     `an H100 costs $(@c fill in)`, `@c link peltzman`): write the value inline, in the body.
   - **Anything else** (`@c add thoughts here`, `@c research this`, `@c is this right?`, suggested
     wording, anything longer than the blank it replaces): never in the body, however much the
     note reads like a request to write there. Put it in `// claude: …` lines directly under the
     paragraph the note is in (step 7). When unsure which case a note is, it is this one.

   Then delete the note text from the body, including the parentheses or brackets around it. No
   done markers: the doc is often shared, so your record is the report, not the doc.
4. **Placeholders.** Fill each in place. A number or fact goes inline; a link uses the dialect's
   `[text](url)`. If you can't tell what one wants, leave it and say so in the report.
5. **Typos.** Only real misspellings, doubled words, wrong homophones and clear agreement slips.
   Never change style, word choice, US/UK spelling or his deliberate casual spellings.
6. **The format.** The file is gvim's markdown dialect (`~/repos/gvim/docs/markdown-format.md`):
   one line per Docs paragraph, `\` escapes, and `⟦…⟧` / `⟪…⟫` placeholders that must stay
   byte-identical (the server rejects a push that changes them). A new footnote is `^[note text]`
   right after the word it annotates (plain text, no formatting); after the push it becomes a
   `⟦footnote N: … · fn:…⟧` placeholder. You can't create images or tables: if a note asks
   for one, leave the note in place and say in the report what you'd put there.
7. **Local notes (`// ` lines).** A buffer line starting with `// ` is a gvim-only note: the
   server keeps it out of Docs, so James never sees it. Robbie may put `@c` notes there
   (`// @c is this right?`). This is where all of your own output goes: answers, research
   findings, thoughts, caveats, "here's what I'd write". Write `// claude: …` lines (one line per
   paragraph, `[text](url)` links work) directly under the body paragraph they are about, or
   directly under his `// @c` note when replying to one. Leave a `// @c` note in place: one that
   already has a `// claude:` reply below it is handled. Never fix typos in `//` lines.
8. **Docs comments** are not the default channel for your output; `// claude:` lines are. Only
   when Robbie asks for a real Google Docs comment (visible to everyone), post one with
   `$G comment "$F" "Written by Robbie's Claude: <text>" --quote "<the passage it's about>"`, then
   delete the note. The prefix is mandatory (comments go out under Robbie's account to everyone
   on the doc). Comments are unanchored, a Drive API limit: Docs lists them in the comments panel,
   not in the margin next to the text, so the `--quote` (a short exact snippet) is how a reader
   finds the spot. Plain text only; keep it as short as the content allows.
9. **Push:** `$G push "$F"`. It merges with any edits Robbie made since your pull. Exit 2 means a
   real conflict: `$F` now has `<<<<<<<` markers. Resolve them by keeping his text and re-applying
   your edit, then push again. `server rejected the edit` means you broke the dialect or a
   placeholder: fix it and push again.
10. **Report** one line per note or placeholder and the typo fixes as `old → new`, or
   `nothing to fix`. Keep going; the report is for the final summary when you stop.

**His edits can collide with yours.** If the same fix gets undone three passes running, he meant
it: leave it alone from then on.

## Stopping

When Robbie says stop, end the subagent (`TaskStop`) and say that it stopped. When the subagent
stops on its own, relay its summary of what it did.
