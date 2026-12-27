---
name: watch-writing
description:
  Watch one piece of writing while Robbie writes it (a local markdown file such as a blog post, or a
  Google Doc tab, in gvim or in Docs itself), addressing every `@c` note, filling in placeholders,
  fixing typos and making the charts he asks for, as they appear. Use when Robbie runs
  `/watch-writing <file, post, docs link or gvim link>` (or the old name `/watch-gdoc`), or asks you
  to watch a file, post or doc for `@c` notes.
---

# Watch Writing

Robbie writes and leaves inline notes for you marked `@c` (`(@c fill in)`, `@c link peltzman`,
`@c make this a bar chart`). A background subagent handles each as it appears. Running this skill
also permits filling placeholders and fixing typos, even in files marked human-written.

**The body is his writing.** You put into it only blank-filling values, links, charts he asked for
and typo fixes. Everything else (answers, research, suggested wording) is a reply.

## Modes

| Mode   | He writes in                                                         | You edit                     | Replies go in                     |
| ------ | -------------------------------------------------------------------- | ---------------------------- | --------------------------------- |
| `file` | a local markdown file                                                | the file, with the Edit tool | an `@robbie (re "…"):` paragraph  |
| `gvim` | a Google Doc via gvim (`docvim.localhost`, or his `~/gdocs/` mirror) | your own copy, via `gdoc.ts` | a `<!-- claude: … -->` local note |
| `docs` | the Google Doc in the browser                                        | your own copy, via `gdoc.ts` | an `@robbie (re "…"):` paragraph  |

## Setup

1. **Resolve the target and mode.**
   - gvim link (`http://docvim.localhost/open?url=<encoded docs url>`): `gvim`, Docs URL from `url`.
     Path under `~/gdocs/`: `gvim`, URL from its `gdoc:` front matter (never watch that file).
   - Docs URL: `gvim` if `curl -s http://127.0.0.1:7108/api/mirrors` lists the tab and its file
     changed today, else `docs`. Don't ask which. Keep `?tab=`.
   - Anything else: `file`. In `~/repos/personal-website` a post name means
     `posts/<folder>/FINAL_POST.md` (quote it; folders have spaces).
   - No argument or several matches: list candidates and ask.
2. **Doc modes:** `curl -sf http://127.0.0.1:7108/api/auth` must show `"authed":true`. Otherwise
   tell Robbie (`launchctl kickstart -k gui/$(id -u)/com.robbie.gvim`, sign in at
   `http://docvim.localhost`) and stop.
3. **Doc modes: check the bridge can open the doc** before spawning anything:
   `node ~/repos/gvim/scripts/gdoc.ts pull "$TMPDIR/watch-writing/probe.md" "<docs url>"`. The
   bridge is signed into Robbie's personal Google account (`/api/auth` shows its email) and stays
   there: gvim is an unverified OAuth app, so a Workspace account he isn't admin of (Redwood's)
   probably can't authorize it. He shares every doc he wants watched with that personal account. A
   `Google API 403` means he hasn't shared this one yet: ask him to share it, as Editor, with the
   email `/api/auth` reports, and stop until he has. Don't share it yourself, don't re-auth the
   bridge, and don't fall back to the Google Docs/Drive connectors.
4. If a watcher for this target is already running in this session, say so and stop.
5. Spawn one background `general-purpose` subagent:
   `Read ~/.claude/skills/watch-writing/SKILL.md and run its "Watcher loop" in <mode> mode for <path or docs url>.`
   Add where the piece's facts live, if you know. Tell Robbie the mode, that it stops after two idle
   hours, and that he can stop it sooner.

## Watcher loop (the subagent)

`W="$TMPDIR/watch-writing"` (`mkdir -p`). Doc modes: `G="node $HOME/repos/gvim/scripts/gdoc.ts"`,
`F="$W/<docId>.<tabId>.md"`. `file` mode: `F` is the file, `P="$W/<file name>.prev"`.

1. **Start.** `file`: read the repo's `AGENTS.md` and the file, `cp "$F" "$P.0"` (never
   overwritten). Doc modes: `$G pull "$F" "<docs url>"`. Then run a pass.
2. **Wait** (Bash timeout 600000) until it changes and he pauses: `file`:
   `python3 -I ~/.claude/skills/watch-writing/wait.py "$F" "$P"`; doc modes: `$G wait "$F"`, then on
   exit 0 `cp "$F" "$F.prev" && $G pull "$F"`. Exit 0: run a pass (`file`: then `cp "$F" "$P"`).
   Exit 3: wait again. Stop after 13 exit-3s in a row (about two hours) and report.
3. **Stay lean.** Diff against `$P` / `$F.prev` and grep for notes; don't re-read the whole file.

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
   Links are `[text](url)`. A note attached to a placeholder governs it.
5. **Typos.** Real misspellings, doubled words, wrong homophones, agreement slips, broken markdown
   or links. Never style, word choice, US/UK spelling, casual spellings, or text inside notes and
   comments.
6. **Wrap** by hand any paragraph your edit pushed past the limit (100 columns in doc modes), and
   your replies. No formatter unless the mode notes say so.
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

## Doc modes (`gvim`, `docs`)

- You edit your own pulled copy; `$G push "$F"` three-way merges into Docs and his editor. Never
  touch his `~/gdocs/` mirror. Exit 2: resolve the `<<<<<<<` markers keeping his text, push again.
  `server rejected the edit`: you broke the dialect or a placeholder; fix and push.
- Format (`~/repos/gvim/docs/file-mirror.md`): blank-line paragraphs wrapped at 100, `_italic_`,
  `**bold**`. `⟦…⟧` / `⟪…⟫` placeholders and front matter stay byte-identical. Existing footnotes
  (`[^3]`) are read-only; add one as `[^name]` plus a `[^name]: text` paragraph. Pulls and pushes
  reformat the file; don't run a formatter.
- **Links in footnotes** don't survive gvim: it inserts a new footnote as plain text, and pulls don't
  show links in existing ones. Push the footnote's plain text, then link its words with the Google
  Docs connector: `read_doc` for the footnote's id and character positions, then `update_doc` with an
  `updateTextStyle` link request and that revision as `requiredRevisionId`. If the connector can't
  open the doc, put the URLs in a reply instead.
- **Charts and images go into the doc; you put them there.** Make the chart as in `file` mode (in
  the repo the piece's numbers come from, committed if Robbie has said to), then insert the PNG with
  `~/.claude/skills/watch-writing/gdoc-images.md`: a private Drive upload plus the Docs Insert menu
  in Chrome. Never hand back a list of PNG paths because "agents can't add images". Only if that
  route fails two or three times, reply with the paths and what failed.
- **Pasted fonts.** Your file can't show fonts, so text Robbie pasted can sit in the wrong font or
  size (footnotes especially) without you seeing it. End every pass, after your last push, with
  `$G fonts "$F" --fix`. It resets body text in a font that is neither the doc's Normal text font
  nor monospace, sets footnote text to 10pt, and leaves fonts alone in a doc whose look comes from
  direct formatting. Log each line it prints. If it fails because the doc changed under it, leave it
  for the next pass.
- No tables: leave the note and reply with what you'd put there.
- Delete handled blank-filling notes with no done marker.
- Docs comments only when he asks:
  `$G comment "$F" "Written by Robbie's Claude: <text>" --quote "<exact snippet>"`.

### `gvim` replies

An HTML comment in its own paragraph (or own line under a list item) stays out of Docs. Reply with
`<!-- claude: … -->` under the paragraph, or under his `<!-- @c … -->` note, which you leave in
place. Wrap it at 100 by hand; no `-->` inside. Never put a comment mid-sentence: that reaches Docs.

### `docs` replies

Same `@robbie (re "…"):` paragraph as `file` mode, right after the note's paragraph. Leave his note;
track handled ones in `$W`. Everyone on the doc sees these, so keep them short.

## Stopping

When Robbie says stop, `TaskStop` the subagent and say so. When it stops on its own, relay its
summary.
