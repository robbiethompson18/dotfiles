# Putting an image into a Google Doc

The Docs API can't do it privately: `insertInlineImage` only takes a URL anyone can fetch, and a
private Drive URL fails ("should be publicly accessible"). What works is uploading the PNG to
Robbie's Drive, unshared, and inserting it through the Docs menu in Chrome. Nothing is made public.
First used 2026-12-08.

Needs the Google Drive connector and Claude in Chrome, on the Chrome profile signed into the doc's
Google account (`~/.claude/docs/chrome-profiles.md`). Load every tool in one ToolSearch:
`select:mcp__claude_ai_Google_Drive__create_file,mcp__claude_ai_Google_Drive__trash_file,mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__computer,mcp__claude-in-chrome__browser_batch,mcp__claude-in-chrome__tabs_close_mcp`

## Steps

1. **Upload.** `shasum -a 256 <abs path>`, then `create_file` with `title`,
   `contentMimeType: "image/png"`, `disableConversionToGoogleType: true` and
   `base64Content: "sha256:<64 hex>:<absolute path>"`. That last value is a file reference: the app
   fills in the bytes, so don't base64 anything. Keep the file id. Titles must differ in their first
   ~20 characters, because the picker truncates them.
2. **Mark the spot.** A new image goes where a selection is, so make one without the mouse: add a
   one-word marker paragraph (`IMGSLOT1`) where the image belongs, with an `insert-after` edit
   (`SKILL.md`, "`docs` mode"). To replace an existing image, skip the marker and select that image
   in step 5.
3. **Open the doc** in a new tab (`tabs_context_mcp`, `tabs_create_mcp`, `navigate` with the
   `?tab=`). Wait 7 s. A "You're currently signed in as" notice appears top right about 5 s after
   load; click its OK once a screenshot shows it. Batch steps with `browser_batch` and take
   screenshots at `scale: 0.6`.
4. **Scroll to the spot** (`scroll_amount: 10`, a screenshot every few). Don't use cmd+f: typing
   into the find bar fails with "Cannot access a chrome-extension:// URL of different extension".
5. **Select.** Click the old image once (blue handles, and the toolbar gains "Replace image"), or
   double-click the marker word. Screenshot to confirm.
6. **Insert → Image → Drive.** At a 1568×765 viewport those are about (168,36), (195,65) and
   (453,177); go by the screenshot if the menu isn't there. A "Google Drive" panel opens on the
   right. Wait 4 s and screenshot it before clicking in it: its controls move while it loads.
7. **Pick the file.** Click the list-view toggle (the left of the two small buttons under the
   "Recent" and "File type" chips), zoom on the panel to read the names, click your file's row
   (today's uploads are first), check the footer reads "1 selected", click the blue Insert button at
   the panel's bottom right. Wait 5 s, screenshot the doc at full scale and check the image.
8. **Clean up.** `trash_file` every upload, close the tab, then read as after any write
   (`SKILL.md`, "After a write"): the image's line in the dump holds `⟦image⟧`. If a marker is still
   there beside it, remove it with a `delete` edit.

## What to know

- The insert replaces a selected image (checked five times). Replacing selected marker text is the
  expected behaviour but was not yet checked when this was written; step 8 covers it either way.
- Replacing an image orphans any Docs comment anchored to it. Say so in the reply.
- Scroll distances aren't repeatable. Confirm the selection handles in a screenshot before opening
  the picker: with the cursor in text instead, the insert lands at the cursor. If that happened,
  close the panel with the X at its top right and start over.
- The picker's grid view shows a thumbnail and the first ~8 characters of each name, which is enough
  when titles start with a distinct prefix (`B1 …`, `B2 …`); list view is optional.
- Never share the Drive file. Never click anything that opens a browser dialog.
- Two or three failed browser calls in a row: stop, leave the note, and reply with the PNG paths and
  what failed.
- Tables need none of this: the `table` edit in `SKILL.md` makes one.
