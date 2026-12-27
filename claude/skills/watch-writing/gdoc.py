"""Google Doc helpers for the watch-writing skill's `docs` mode.

The claude.ai Google Docs and Drive connectors are only reachable as model tool calls,
so this script never talks to Google. It works on a saved `read_doc` result: it shows
the doc as text (dump), turns edits written as anchor phrases into complete `update_doc`
arguments (edit, fonts), and keeps the state of the change poll (tick).

  grab DOC_ID OUT.json    copy this session's newest read_doc result for DOC_ID to
                          OUT.json, whether the app saved it to a file or returned it
                          inline
  dump DOC.json OUT.txt   write one tab as text, one paragraph per line, keep the
                          previous dump as OUT.txt.prev and print the lines that changed
  edit DOC.json EDITS.json [--suggest]
                          print the update_doc arguments for a list of edits (see EDITS)
  fonts DOC.json [--fix]  list text in a pasted font or size; --fix prints the
                          update_doc arguments that reset it
  tick STATE DOC_ID [--seen]
                          one step of the change poll (see TICK)

dump, edit and fonts take --tab TAB_ID; without it they use the first tab.
Usage: python3 -I gdoc.py COMMAND ...

DUMP. `# ` to `###### ` headings, `% ` title, `%% ` subtitle, `- ` and `1. ` list items
(two spaces per nesting level), `|row,col| ` table cells, `[text](url)` links, `[^3]`
footnote marks with the footnotes' text at the end as `[^3]: text`. Not live text:
`⟦+text⟧` is a pending suggested insertion, `⟦-text⟧` a pending suggested deletion,
`⟦image⟧`, `⟦@name⟧`, `⟦chip …⟧` and the like are elements with no text. `␤` is a line
break inside a paragraph. Bold and italic are not shown.

EDITS is a JSON list. Every phrase is the doc's own text (no dump markup), must lie
inside one paragraph and must occur exactly once in the tab, or once in the paragraph
that "in" names:
  {"op": "replace", "find": "teh", "with": "the", "in": "words unique to the paragraph"}
  {"op": "replace", "find": "[cite]", "with": "Pilz and Khan, 2026", "url": "https://…"}
  {"op": "delete", "find": " (@c fill in)"}
        a phrase that is a whole paragraph takes the paragraph with it
  {"op": "link", "find": "shrinks as the cluster grows", "url": "https://…"}
  {"op": "insert-after", "after": "words in the paragraph", "text": "@robbie (re …): …",
   "links": {"words in text": "https://…"}}
        a new Normal text paragraph after that paragraph, whatever its style
  {"op": "table", "after": "words in the paragraph", "rows": [["a", "b"], [1, 2]],
   "bold_header": true}
  {"op": "footnote", "after": "the words the mark follows", "text": "The footnote."}
  {"op": "comment", "find": "exact snippet", "text": "…"}
`replace` also takes "links". It changes only the characters that differ, and new text
takes the style and link of the last character it replaces. A phrase in a footnote is
found like any other. A phrase that is missing,
ambiguous or inside a pending suggestion fails the whole command: nothing is printed to
send.

TICK finds the doc's samples itself, in the session's transcripts: the revision id in
each read_doc result and the last revision's time in each list_file_revisions result.
`tick --seen` records that everything up to the newest read has been handled, and
picks the signal: a doc whose read is saved to a file is polled by read_doc, which
costs its caller one short note; a doc whose read comes back inline is polled by the
revision list, with a read every CHECK_S seconds in case the list is slow (less often
when the doc is quiet, or once the list has caught TRUST_HITS changes). If the list
misses MAX_MISSED changes that a read saw, read_doc polls from then on. Plain
`tick` is one poll: it judges the samples that arrived since the last one, waits, and
prints one line for the poller to follow:
  POLL     make the call it names and run tick again, both in one message
  PASS     the doc changed and has been still for one poll, or has kept changing for
           MAX_CHANGING polls
  STOP     no change for STOP_AFTER seconds, or the file STATE.stop exists
  RESPAWN  this poller has taken in RESPAWN_CHARS of results: start a fresh one
  FAIL     MAX_STALE polls brought no sample
Every call is logged to STATE.log.
"""

import argparse
import difflib
import glob
import json
import os
import re
import shutil
import sys
import time
from datetime import UTC, datetime

OBJ = "\ufffc"  # stands in a paragraph's text for an element with no text
SOFT_BREAK = "\v"

# Poll timing, in seconds. A poll is a model turn, so these trade reaction time for tokens.
ACTIVE_S = 20  # between polls for the first ACTIVE_FOR after a change
IDLE_S = 60  # then, until IDLE_FOR
DEEP_IDLE_S = 120  # after that. Claude Code backgrounds a command at 180 s
ACTIVE_FOR = 600
IDLE_FOR = 1800
STOP_AFTER = 7200
MAX_CHANGING = 3  # polls in a row that saw a new revision before a pass runs anyway
CHECK_S = 120  # a doc polled by its revision list is also read this often, to be sure
SLOW_CHECK_S = 900  # and this often once the list has caught TRUST_HITS changes itself
TRUST_HITS = 2
MAX_MISSED = 2  # changes the revision list may miss before read_doc polls instead
SAMPLE_WAIT_S = 6  # how long a poll waits for the sample taken in the same message
STALE_S = 5
MAX_STALE = 6  # polls in a row with no new sample before the poller gives up
LATE_S = 45
SAVED_NOTE_CHARS = 2500  # what a result saved to a file costs the caller's context
TURN_CHARS = 3700  # what else one poll adds to the poller's context (measured)
RESPAWN_CHARS = 320_000  # a poller that has taken in this much is replaced

# Code fonts are set on purpose, so the fonts check never calls them foreign.
MONOSPACE = {
    "courier new",
    "roboto mono",
    "consolas",
    "source code pro",
    "inconsolata",
    "jetbrains mono",
    "ibm plex mono",
    "fira code",
    "space mono",
    "ubuntu mono",
}
FOOTNOTE_PT = 10  # what Docs' own UI gives footnote text, whatever Normal text is
SAMPLE_CHARS = 40
# With more than this share of the body in foreign fonts, the doc's look comes from
# direct formatting (select all, pick a font) and a reset would restyle all of it.
DIRECTLY_STYLED_SHARE = 0.5

HEADING_PREFIX = {f"HEADING_{n}": "#" * n + " " for n in range(1, 7)}
HEADING_PREFIX |= {"TITLE": "% ", "SUBTITLE": "%% "}
ORDERED_GLYPHS = {
    "DECIMAL",
    "ZERO_DECIMAL",
    "UPPER_ALPHA",
    "ALPHA",
    "UPPER_ROMAN",
    "ROMAN",
}
# What a new paragraph must not inherit from the text it was split from.
RESET_TEXT_FIELDS = (
    "bold,italic,underline,strikethrough,smallCaps,baselineOffset,link,"
    "foregroundColor,backgroundColor"
)
COMMENT_PREFIX = "Written by Robbie's Claude: "
LOOKALIKES = str.maketrans(
    {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u00a0": " "}
)


def die(message):
    sys.exit(f"gdoc.py: {message}")


def u16(text):
    """Length in UTF-16 code units, the unit Docs indexes count in."""
    return len(text.encode("utf-16-le")) // 2


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


# --- reading a saved read_doc result ---------------------------------------------------


def load_doc(path):
    """The document inside a saved read_doc result, whatever wrappers it has."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError) as err:
        die(f"cannot read {path} as JSON: {err}")
    for _ in range(6):
        if isinstance(data, dict) and ("tabs" in data or "body" in data):
            return data
        if isinstance(data, dict) and "content" in data:
            data = data["content"]
        elif isinstance(data, list):
            data = "".join(b.get("text", "") for b in data if isinstance(b, dict))
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except ValueError:
                break
    die(f"{path} is not a read_doc result (no 'tabs' or 'body')")


def pick_tab(doc, tab_id):
    """(tab id, tab title, documentTab): the first tab unless tab_id names one."""
    if "tabs" not in doc:
        return None, "", doc

    def flatten(tabs):
        for tab in tabs:
            yield tab["tabProperties"], tab["documentTab"]
            yield from flatten(tab.get("childTabs", []))

    tabs = list(flatten(doc["tabs"]))
    for props, document_tab in tabs:
        if tab_id in (None, props["tabId"]):
            return props["tabId"], props.get("title", ""), document_tab
    names = ", ".join(f'{props["tabId"]} "{props.get("title")}"' for props, _ in tabs)
    die(f"no tab {tab_id}; the doc has {names}")


class Para:
    """One paragraph: its text, with OBJ for each non-text element, and where each
    character sits in the doc."""

    def __init__(self, element, seg, cell, prev_is_para, next_is_para):
        para = element["paragraph"]
        self.seg = seg  # None for the body, else the footnote's id
        self.cell = cell  # (table number, row, column) or None
        self.start = element.get("startIndex", 0)
        self.end = element["endIndex"]
        self.prev_is_para = prev_is_para
        self.next_is_para = next_is_para
        self.style = para.get("paragraphStyle", {}).get("namedStyleType", "NORMAL_TEXT")
        self.bullet = para.get("bullet")
        self.line = None  # line number in the dump
        chars, self.idx, self.flag, self.links, self.pieces = [], [], [], [], []
        for part in para.get("elements", []):
            start = part.get("startIndex", 0)
            kind = next(k for k in part if k not in ("startIndex", "endIndex"))
            inner = part[kind]
            pending = ""
            if inner.get("suggestedInsertionIds"):
                pending = "ins"
            elif inner.get("suggestedDeletionIds"):
                pending = "del"
            if kind == "textRun":
                pos = start
                link = inner.get("textStyle", {}).get("link")
                for ch in inner.get("content", ""):
                    chars.append(ch)
                    self.idx.append(pos)
                    self.flag.append(pending)
                    self.links.append(link)
                    pos += 2 if ord(ch) > 0xFFFF else 1
            else:
                chars.append(OBJ)
                self.idx.append(start)
                self.flag.append("obj")
                self.links.append(None)
            self.pieces.append((kind, inner, pending))
        self.idx.append(self.end)  # so idx[j] is the end index of chars [i, j)
        self.text = "".join(chars).removesuffix("\n")  # without the closing newline


def walk(content, seg, tables, cell=None):
    """Yield ("para", Para) and ("mark", text) for a segment, table cells included."""
    for i, element in enumerate(content):
        if "paragraph" in element:
            prev_is_para = i > 0 and "paragraph" in content[i - 1]
            next_is_para = i + 1 < len(content) and "paragraph" in content[i + 1]
            yield "para", Para(element, seg, cell, prev_is_para, next_is_para)
        elif "table" in element:
            table = element["table"]
            tables.append(element)
            number = len(tables)
            yield "mark", f"⟦table {number}: {table['rows']}x{table['columns']}⟧"
            for r, row in enumerate(table["tableRows"]):
                for c, table_cell in enumerate(row["tableCells"]):
                    yield from walk(table_cell["content"], seg, tables, (number, r, c))
        elif "tableOfContents" in element:
            yield "mark", "⟦table of contents⟧"


class Tab:
    """A tab's paragraphs (body, then footnotes in the order of their marks), its dump
    lines, and builders for requests that carry the tab and segment ids."""

    def __init__(self, doc, tab_id):
        self.doc_id = doc.get("documentId")
        self.revision = doc.get("revisionId")
        self.tab_id, self.title, self.dtab = pick_tab(doc, tab_id)
        body = list(walk(self.dtab["body"]["content"], None, []))
        footnotes = self.dtab.get("footnotes", {})
        self.footnote_number = {}
        for kind, para in body:
            if kind != "para":
                continue
            for piece_kind, inner, _ in para.pieces:
                if (
                    piece_kind == "footnoteReference"
                    and inner.get("footnoteId") in footnotes
                ):
                    number = len(self.footnote_number) + 1
                    self.footnote_number.setdefault(inner["footnoteId"], number)
        for footnote_id in footnotes:  # a footnote whose mark is in a header, say
            self.footnote_number.setdefault(footnote_id, len(self.footnote_number) + 1)
        self.lines, self.paras = [], []
        self._add_lines(body, "")
        for footnote_id, number in self.footnote_number.items():
            content = footnotes[footnote_id]["content"]
            self._add_lines(walk(content, footnote_id, []), f"[^{number}]: ")

    def _add_lines(self, items, lead):
        for kind, item in items:
            if kind == "para":
                item.line = len(self.lines) + 1
                self.paras.append(item)
                item = self._prefix(item) + self.render(item)
            self.lines.append(lead + item)

    def _prefix(self, para):
        prefix = f"|{para.cell[1] + 1},{para.cell[2] + 1}| " if para.cell else ""
        if not para.bullet:
            return prefix + HEADING_PREFIX.get(para.style, "")
        level = para.bullet.get("nestingLevel", 0)
        doc_list = self.dtab.get("lists", {}).get(para.bullet.get("listId"), {})
        levels = doc_list.get("listProperties", {}).get("nestingLevels", [])
        glyph = levels[level].get("glyphType") if level < len(levels) else None
        return prefix + "  " * level + ("1. " if glyph in ORDERED_GLYPHS else "- ")

    def render(self, para):
        out, run = [], None  # run: [text, pending, url], merged across style changes

        def pend(text, pending):
            return f"⟦{'+' if pending == 'ins' else '-'}{text}⟧" if pending else text

        def flush():
            nonlocal run
            if run and run[0]:
                text, pending, url = run
                out.append(pend(f"[{text}]({url})" if url else text, pending))
            run = None

        for kind, inner, pending in para.pieces:
            if kind == "textRun":
                text = (
                    inner.get("content", "").replace("\n", "").replace(SOFT_BREAK, "␤")
                )
                link = inner.get("textStyle", {}).get("link", {})
                url = link.get("url") or ("#" if link else "")
                if run and run[1:] == [pending, url]:
                    run[0] += text
                else:
                    flush()
                    run = [text, pending, url]
                continue
            flush()
            if kind == "footnoteReference":
                mark = f"[^{self.footnote_number.get(inner.get('footnoteId'), '?')}]"
            elif kind == "inlineObjectElement":
                mark = "⟦image⟧"
            elif kind == "person":
                mark = f"⟦@{inner.get('personProperties', {}).get('name', 'person')}⟧"
            elif kind == "richLink":
                mark = f"⟦chip {inner.get('richLinkProperties', {}).get('title', '')}⟧"
            else:
                mark = f"⟦{kind}⟧"
            out.append(pend(mark, pending))
        flush()
        return "".join(out)

    def where(self, para):
        if para.seg:
            return f"footnote {self.footnote_number[para.seg]} (line {para.line})"
        return f"line {para.line}"

    def _ids(self, place, seg):
        if seg:
            place["segmentId"] = seg
        if self.tab_id:
            place["tabId"] = self.tab_id
        return place

    def rng(self, start, end, seg=None):
        return self._ids({"startIndex": start, "endIndex": end}, seg)

    def insert(self, index, text, seg=None):
        return {
            "insertText": {"location": self._ids({"index": index}, seg), "text": text}
        }

    def delete(self, start, end, seg=None):
        return {"deleteContentRange": {"range": self.rng(start, end, seg)}}

    def text_style(self, start, end, style, fields, seg=None):
        return {
            "updateTextStyle": {
                "range": self.rng(start, end, seg),
                "textStyle": style,
                "fields": fields,
            }
        }

    def para_style(self, start, end, fields, seg=None):
        return {
            "updateParagraphStyle": {
                "range": self.rng(start, end, seg),
                "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
                "fields": fields,
            }
        }

    def link(self, start, end, url, seg=None):
        return self.text_style(start, end, {"link": {"url": url}}, "link", seg)


# --- grab ------------------------------------------------------------------------------


def session_transcripts(newer_than=None):
    """This session's Claude Code transcripts, its subagents' included."""
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session:
        die("no CLAUDE_CODE_SESSION_ID: this only runs inside a Claude Code session")
    paths = glob.glob(f"{config}/projects/*/{session}.jsonl")
    paths += glob.glob(f"{config}/projects/*/{session}/subagents/*.jsonl")
    if newer_than:
        paths = [path for path in paths if os.path.getmtime(path) >= newer_than]
    return paths


def tool_results(path, doc_id, tool):
    """Yield (timestamp, text, is_error) for each finished call of a connector tool on
    doc_id in one transcript. Claude Code keeps every tool result there: a small one
    inline, a large one as a note naming the file it was saved to."""
    calls = set()  # ids of calls whose result is still to come
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if doc_id not in line and not any(call in line for call in calls):
                continue
            try:
                entry = json.loads(line)
                content = entry["message"]["content"]
            except (ValueError, KeyError, TypeError):
                continue
            for block in content if isinstance(content, list) else []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    wanted = block.get("input", {})
                    if block.get("name", "").endswith("__" + tool) and doc_id in (
                        wanted.get("documentId"),
                        wanted.get("fileId"),
                    ):
                        calls.add(block["id"])
                elif (
                    block.get("type") == "tool_result"
                    and block.get("tool_use_id") in calls
                ):
                    calls.discard(block["tool_use_id"])
                    text = block.get("content") or ""
                    if isinstance(text, list):
                        text = "".join(
                            b.get("text", "") for b in text if isinstance(b, dict)
                        )
                    yield entry.get("timestamp", ""), text, bool(block.get("is_error"))


def saved_path(text):
    """The file Claude Code saved a too-large tool result to, if this is that note."""
    saved = re.search(r"saved to (/\S+?\.(?:txt|json))(?:[.\s]|$)", text)
    return saved.group(1) if saved and os.path.exists(saved.group(1)) else None


def cmd_grab(args):
    """Take the newest read_doc result for the doc, from this agent or any other in the
    session, so nobody has to re-type a result into a file."""
    results = [
        result
        for path in session_transcripts()
        for result in tool_results(path, args.doc_id, "read_doc")
    ]
    if not results:
        die(f"grab: no read_doc result for {args.doc_id} in this session; read first")
    stamp, text, is_error = max(results)
    try:
        age = time.time() - datetime.fromisoformat(stamp).timestamp()
    except ValueError:
        age = 0
    if age > args.max_age:
        die(f"grab: the newest read_doc result is {age:.0f} s old; read again first")
    saved = saved_path(text)
    if text.lstrip().startswith("{"):
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        source = "returned inline"
    elif saved:
        shutil.copyfile(saved, args.out)
        source = f"saved by the app to {saved}"
    else:
        outcome = "failed" if is_error else "gave no document"
        die(f"grab: the newest read_doc call {outcome}: {text[:300]}")
    doc = load_doc(args.out)
    if doc.get("documentId") != args.doc_id:
        die(f"grab: that result is for document {doc.get('documentId')}")
    size = os.path.getsize(args.out)
    print(f"grabbed revision {doc.get('revisionId')}")
    print(f"  {source}, {size} bytes, read {age:.0f} s ago")


# --- dump ------------------------------------------------------------------------------


def cmd_dump(args):
    tab = Tab(load_doc(args.doc), args.tab)
    old = None
    if os.path.exists(args.out):
        with open(args.out, encoding="utf-8") as f:
            old = f.read().split("\n")[:-1]
        shutil.copyfile(args.out, args.out + ".prev")
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("".join(line + "\n" for line in tab.lines))
    with open(args.out + ".rev", "w", encoding="utf-8") as f:
        f.write(f"{tab.revision}\n")
    pending = sum(line.count("⟦+") + line.count("⟦-") for line in tab.lines)
    print(f'dump: tab {tab.tab_id} "{tab.title}", {len(tab.lines)} lines')
    print(f"  {pending} pending suggestion run(s), revision {tab.revision}")
    if old is None:
        print("first dump: nothing to compare with")
        return
    changed = []
    matcher = difflib.SequenceMatcher(None, old, tab.lines, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            changed += [f"-{i + 1}: {old[i]}" for i in range(i1, i2)]
            changed += [f"+{j + 1}: {tab.lines[j]}" for j in range(j1, j2)]
    if not changed:
        print("no text changed since the previous dump")
        return
    print("changed since the previous dump (-old line, +new line):")
    print("\n".join(changed[: args.max_lines]))
    if len(changed) > args.max_lines:
        more = len(changed) - args.max_lines
        print(f"… {more} more changed lines: diff {args.out}.prev {args.out}")


# --- edit ------------------------------------------------------------------------------


def find_hits(paras, phrase):
    """Every (para, i, j) where phrase occurs. Exact first; else with curly quotes and
    non-breaking spaces folded, which keeps every character's position."""
    for fold in (False, True):
        needle = phrase.translate(LOOKALIKES) if fold else phrase
        hits = []
        for para in paras:
            hay = para.text.translate(LOOKALIKES) if fold else para.text
            pos = hay.find(needle)
            while pos != -1:
                hits.append((para, pos, pos + len(needle)))
                pos = hay.find(needle, pos + 1)
        if hits:
            return hits
    return []


def snippet(para, i, j, pad=30):
    text = para.text.replace(OBJ, "⟦·⟧").replace(SOFT_BREAK, "␤")
    before, after = text[max(0, i - pad) : i], text[j : j + pad]
    head, tail = "…" if i > pad else "", "…" if j + pad < len(text) else ""
    return f"{head}{before}[{text[i:j]}]{after}{tail}"


def why_missing(paras, phrase):
    if any(mark in phrase for mark in ("](", "[^", "⟦", "⟧")):
        return "it has dump markup: give the doc's own text, no [..](..), [^n] or ⟦..⟧"
    for drop in (("ins",), ("del",), ("obj",), ("ins", "obj"), ("del", "obj")):
        for para in paras:
            kept = "".join(
                c for c, flag in zip(para.text, para.flag) if flag not in drop
            )
            if phrase in kept:
                across = (
                    "a footnote mark, image or chip"
                    if drop == ("obj",)
                    else "a pending suggestion"
                )
                return (
                    f"it only matches across {across}: anchor on the text to one side"
                )
    return "check it against the dump; a phrase cannot cross a paragraph break"


def places(tab, hits):
    return "; ".join(f"{tab.where(p)}: {snippet(p, i, j)}" for p, i, j in hits[:4])


def locate_para(tab, phrase, role):
    hits = find_hits(tab.paras, phrase.replace("␤", SOFT_BREAK))
    paras = {id(para) for para, _, _ in hits}
    if not paras:
        die(f'{role} "{phrase}" not found: {why_missing(tab.paras, phrase)}')
    if len(paras) > 1:
        die(
            f'{role} "{phrase}" is in {len(paras)} paragraphs, lengthen it: {places(tab, hits)}'
        )
    return hits[0][0]


def locate(tab, op, key="find"):
    """(para, i, j) for the op's phrase: one match, in live text only."""
    phrase = op.get(key)
    if not isinstance(phrase, str) or not phrase:
        die(f'{compact(op)[:80]} needs a non-empty "{key}"')
    phrase = phrase.replace("␤", SOFT_BREAK)
    if "\n" in phrase:
        die(f'"{phrase[:40]}…" has a newline: a phrase must lie inside one paragraph')
    pool = [locate_para(tab, op["in"], '"in" phrase')] if op.get("in") else tab.paras
    hits = find_hits(pool, phrase)
    if not hits:
        die(f'"{phrase}" not found: {why_missing(pool, phrase)}')
    if len(hits) > 1:
        die(
            f'"{phrase}" occurs {len(hits)} times, lengthen it or add "in": {places(tab, hits)}'
        )
    para, i, j = hits[0]
    if any(para.flag[i:j]):
        die(
            f'"{phrase}" is in a pending suggestion ({tab.where(para)}): reply, don\'t edit'
        )
    return para, i, j


def link_requests(tab, links, text, start, seg):
    """Link requests for phrases inside text that starts at index start."""
    requests = []
    for words, url in (links or {}).items():
        if text.count(words) != 1:
            die(f'link words "{words}" must occur exactly once in "{text[:60]}"')
        at = start + u16(text[: text.index(words)])
        requests.append(tab.link(at, at + u16(words), url, seg))
    return requests


def new_text(op, key):
    text = op.get(key)
    if not isinstance(text, str) or not text.strip():
        die(f'{op["op"]} needs non-empty "{key}"')
    if OBJ in text or "⟦" in text:
        die(f'"{text[:40]}" has dump markup in it')
    return text


def shared_ends(old, new):
    """How many leading and trailing characters old and new share, a curly quote equal
    to a straight one so the doc keeps its own. Nothing is shared when old is just the
    end of new: text added in front of it would take the style of the text before."""
    old, new = old.translate(LOOKALIKES), new.translate(LOOKALIKES)
    room = min(len(old), len(new))
    lead = 0
    while lead < room and old[lead] == new[lead]:
        lead += 1
    tail = 0
    while tail < room - lead and old[-1 - tail] == new[-1 - tail]:
        tail += 1
    if lead == 0 and tail == len(old):
        tail = 0  # old is the end of new: replace it whole
    return lead, tail


class Edit:
    """One planned edit: the range it owns (start == end is a point), its requests in
    the order they must run, whether they move text, and a preview line."""

    def __init__(self, seg, start, end, requests, show, moves=True, **extra):
        self.seg, self.start, self.end = seg, start, end
        self.requests, self.show, self.moves = requests, show, moves
        self.para = extra.get("para")  # with span and new, for the spacing check
        self.span = extra.get("span")
        self.new = extra.get("new", "")
        self.footnote = extra.get("footnote")  # the text a new footnote still needs

    def clashes(self, other):
        if self.seg != other.seg:
            return False
        if self.start == self.end or other.start == other.end:
            point, held = (self, other) if self.start == self.end else (other, self)
            inside = held.start < point.start < held.end
            return inside or held.start == held.end == point.start
        return self.start < other.end and other.start < self.end


def plan_phrase_edit(tab, op):
    kind = op["op"]
    para, i, j = locate(tab, op)
    start, end, seg = para.idx[i], para.idx[j], para.seg
    shown = f"{tab.where(para)}: {snippet(para, i, j)}"
    if kind == "replace":
        text = new_text(op, "with")
        if "\n" in text:
            die('"with" cannot hold a newline: use insert-after for a new paragraph')
        links = dict(op.get("links") or {})
        if op.get("url"):
            links[text] = op["url"]
        # Change only the characters that differ, so the rest keeps its formatting and a
        # suggestion shows the fix, not the phrase. Linked new text goes in whole.
        lead, tail = (0, 0) if links else shared_ends(para.text[i:j], text)
        cut_from, cut_to = i + lead, j - tail
        added = text[lead : len(text) - tail]
        if cut_from == cut_to and not added:
            die(f'replace "{op["find"]}" changes nothing (quote styles count as equal)')
        at = para.idx[cut_to]
        requests = []
        if added:
            # Inserted after the old characters it takes their style, except a link,
            # which Docs never stretches over text added at its end.
            requests.append(tab.insert(at, added, seg))
            requests += link_requests(tab, links, text, at, seg)
            old_link = para.links[cut_to - 1]
            if old_link and not links and para.links[cut_to] != old_link:
                style = {"link": old_link}
                requests.append(tab.text_style(at, at + u16(added), style, "link", seg))
        if cut_from < cut_to:
            requests.append(tab.delete(para.idx[cut_from], at, seg))
        show = f"replace  {shown} -> [{text}]"
        return Edit(seg, start, end, requests, show, para=para, span=(i, j), new=text)
    if kind == "delete":
        note = ""
        if i == 0 and j == len(para.text):
            # The phrase is the whole paragraph: take the paragraph too, where Docs allows.
            if para.next_is_para:
                end, note = para.end, " (and the emptied paragraph)"
            elif para.prev_is_para:
                start, end = para.start - 1, para.end - 1
                note = " (and the emptied paragraph)"
        requests = [tab.delete(start, end, seg)]
        show = f"delete   {shown}{note}"
        return Edit(seg, start, end, requests, show, para=para, span=(i, j))
    if kind == "link":
        if not op.get("url"):
            die('link needs a "url"')
        show = f"link     {shown} -> {op['url']}"
        return Edit(
            seg, start, end, [tab.link(start, end, op["url"], seg)], show, moves=False
        )
    text = new_text(op, "text")
    if not text.startswith(COMMENT_PREFIX):
        text = COMMENT_PREFIX + text
    requests = [{"insertComment": {"range": tab.rng(start, end, seg), "content": text}}]
    return Edit(seg, start, end, requests, f"comment  {shown}: {text}", moves=False)


def plan_edit(tab, op):
    kind = op.get("op")
    if kind in ("replace", "delete", "link", "comment"):
        return plan_phrase_edit(tab, op)
    if kind == "footnote":
        para, i, j = locate(tab, op, "after")
        if para.seg:
            die("a footnote cannot hold a footnote")
        text = new_text(op, "text")
        at = para.idx[j]
        requests = [{"createFootnote": {"location": tab._ids({"index": at}, None)}}]
        show = f"footnote {tab.where(para)}: after [{para.text[i:j]}]: {text}"
        return Edit(None, at, at, requests, show, footnote=text)
    if kind not in ("insert-after", "table"):
        die(
            f"unknown op {kind!r}: use replace, delete, link, insert-after, table, footnote or comment"
        )
    if not op.get("after"):
        die(f'{kind} needs "after": words from the paragraph it goes after')
    para = locate_para(tab, op["after"], '"after" phrase')
    at, seg = para.end - 1, para.seg  # just before the paragraph's own newline
    if kind == "table":
        if seg or para.cell:
            die("a table goes after a body paragraph, not into a footnote or a table")
        show = f"table    after {tab.where(para)}: {len(op.get('rows') or [])} rows"
        return Edit(None, at, at, table_requests(tab, op, at), show)
    text = new_text(op, "text").strip("\n")
    first, last = at + 1, at + 1 + u16(text)
    requests = [tab.insert(at, "\n" + text, seg)]
    # The new paragraph is split off the old one and starts as its copy: same heading or
    # list level, same character style as the text before it. Make it plain Normal text.
    fields, text_fields = "namedStyleType", RESET_TEXT_FIELDS
    if para.bullet:
        requests.append(
            {"deleteParagraphBullets": {"range": tab.rng(first, last, seg)}}
        )
        fields += ",indentStart,indentFirstLine"
    if para.style != "NORMAL_TEXT":
        text_fields += ",fontSize,weightedFontFamily"
    requests.append(tab.para_style(first, last, fields, seg))
    requests.append(tab.text_style(first, last, {}, text_fields, seg))
    requests += link_requests(tab, op.get("links"), text, first, seg)
    return Edit(seg, at, at, requests, f"insert   after {tab.where(para)}: {text}")


def table_requests(tab, op, at):
    """Insert a table at `at` and fill it in the same batch. Google lays a new table out
    predictably (the google-workspace skill's docs_index.py new-table, measured on live
    Docs): inserted at i it starts at S = i + 1, cell (r, c)'s paragraph starts at
    S + 3 + r * (2C + 1) + 2c, and the empty paragraph Google adds after it is at
    S + 2 + R * (2C + 1)."""
    rows = op.get("rows")
    if not isinstance(rows, list) or not all(
        isinstance(r, list) and r for r in rows or [[]]
    ):
        die('table needs "rows": a non-empty list of non-empty rows')
    cells = [["" if v is None else str(v) for v in row] for row in rows]
    n_rows, n_cols = len(cells), max(len(row) for row in cells)
    start, stride = at + 1, 2 * n_cols + 1
    after = start + 2 + n_rows * stride
    location = tab._ids({"index": at}, None)
    requests = [
        {"insertTable": {"rows": n_rows, "columns": n_cols, "location": location}},
        # That empty paragraph copies the style of the paragraph the table went into.
        tab.para_style(after, after + 1, "namedStyleType"),
    ]
    for r in range(
        n_rows - 1, -1, -1
    ):  # last cell first: no insert moves an empty cell
        for c in range(len(cells[r]) - 1, -1, -1):
            if cells[r][c]:
                requests.append(tab.insert(start + 3 + r * stride + 2 * c, cells[r][c]))
    if op.get("bold_header"):
        shift = 0
        for c, text in enumerate(cells[0]):
            cell_start = start + 3 + 2 * c + shift
            if text:
                end = cell_start + u16(text)
                requests.append(tab.text_style(cell_start, end, {"bold": True}, "bold"))
            shift += u16(text)
    return requests


def spacing_warning(tab, edit):
    """A fill that leaves "is  40" or "40 ." behind."""
    i, j = edit.span
    old = edit.para.text
    new = old[:i] + edit.new + old[j:]
    seam = new[max(0, i - 2) : i + len(edit.new) + 2]
    odd = r"  | [,.;:!?)]"
    if re.search(odd, seam) and not re.search(odd, old[max(0, i - 2) : j + 2]):
        near = new[max(0, i - 15) : i + len(edit.new) + 15]
        return f"  WARNING {tab.where(edit.para)}: check the spacing here: …{near}…"
    return None


def cmd_edit(args):
    tab = Tab(load_doc(args.doc), args.tab)
    try:
        with open(args.edits, encoding="utf-8") as f:
            ops = json.load(f)
    except (OSError, ValueError) as err:
        die(f"cannot read {args.edits} as JSON: {err}")
    if (
        not isinstance(ops, list)
        or not ops
        or not all(isinstance(op, dict) for op in ops)
    ):
        die(f"{args.edits} must be a non-empty JSON list of edits")
    edits = [plan_edit(tab, op) for op in ops]
    for n, edit in enumerate(edits):
        for other in edits[n + 1 :]:
            if edit.clashes(other):
                die(
                    f"two edits touch the same text; merge them:\n  {edit.show}\n  {other.show}"
                )

    # Style and comment requests move nothing, so they run first, on the indexes as read.
    # Then the text edits from the highest index down, so none moves text a later one
    # still has to find. At one index a range goes before a point: what it changes stays
    # at or after that index. Segments have separate indexes, so their order is free.
    still = [e for e in edits if not e.moves]
    moving = sorted(
        (e for e in edits if e.moves),
        key=lambda e: (e.seg or "", -e.start, e.start == e.end),
    )
    requests = [request for e in still + moving for request in e.requests]
    control = {"requiredRevisionId": tab.revision}
    if args.suggest:
        control["writeMode"] = "SUGGEST"

    mode = ", as suggestions" if args.suggest else ""
    print(f"edit: {len(edits)} edit(s), {len(requests)} request(s){mode}")
    for edit in edits:
        print("  " + edit.show)
    for edit in edits:
        warning = spacing_warning(tab, edit) if edit.para else None
        if warning:
            print(warning)
    print("update_doc arguments:")
    print(
        compact(
            {"documentId": tab.doc_id, "requests": requests, "writeControl": control}
        )
    )
    for edit in edits:
        if not edit.footnote:
            continue
        # A new footnote holds one space: add the text after it, then delete the space.
        end_of_footnote = tab._ids({}, "FOOTNOTE_ID")
        fill = [
            {
                "insertText": {
                    "endOfSegmentLocation": end_of_footnote,
                    "text": edit.footnote,
                }
            },
            tab.delete(0, 1, "FOOTNOTE_ID"),
        ]
        print(
            "then a second update_doc for the new footnote's text: FOOTNOTE_ID is the "
            "footnoteId in the first call's reply, and the guard is that reply's "
            "writeControl.requiredRevisionId. Its requests:"
        )
        print(compact(fill))


# --- fonts -----------------------------------------------------------------------------


def text_runs(content):
    """A segment's (start, end, text, style) runs in index order, table cells included,
    pending suggestions left out."""
    runs = []
    for element in content or []:
        for part in element.get("paragraph", {}).get("elements", []):
            run = part.get("textRun")
            if (
                not run
                or run.get("suggestedInsertionIds")
                or run.get("suggestedDeletionIds")
            ):
                continue
            style = run.get("textStyle", {})
            runs.append(
                (part.get("startIndex", 0), part["endIndex"], run["content"], style)
            )
        for row in element.get("table", {}).get("tableRows", []):
            for cell in row.get("tableCells", []):
                runs += text_runs(cell.get("content"))
    return runs


def find_stray_fonts(dtab):
    """Text that kept a pasted font or size. Body: a run in a font that is neither
    Normal text's nor monospace. Footnotes: that, or any size but an explicit 10pt. In
    a doc styled by direct formatting the body is left alone, and a footnote belongs in
    the font most of the body is in.
    Returns (strays, directly_styled, normal_font, dominant_font)."""
    styles = dtab.get("namedStyles", {}).get("styles", [])
    normal = next((s for s in styles if s.get("namedStyleType") == "NORMAL_TEXT"), {})
    normal_family = normal.get("textStyle", {}).get("weightedFontFamily", {})
    normal_font = normal_family.get("fontFamily") or "Arial"

    def foreign(font):
        return font.lower() != normal_font.lower() and font.lower() not in MONOSPACE

    body_runs = text_runs(dtab["body"]["content"])
    body_chars = foreign_chars = 0
    chars_by_font = {}
    for _, _, text, style in body_runs:
        chars = len(re.sub(r"\s", "", text))
        font = style.get("weightedFontFamily", {}).get("fontFamily")
        body_chars += chars
        if font and foreign(font):
            foreign_chars += chars
            chars_by_font[font] = chars_by_font.get(font, 0) + chars
    directly_styled = foreign_chars > body_chars * DIRECTLY_STYLED_SHARE
    dominant = max(chars_by_font, key=chars_by_font.get) if chars_by_font else None

    strays = []

    def scan(where, seg, runs):
        for start, end, text, style in runs:
            family = style.get("weightedFontFamily", {})
            font = family.get("fontFamily")
            size = style.get("fontSize") or {}
            font_reset = bool(not directly_styled and font and foreign(font))
            shown = (font or normal_font).lower()
            in_body_font = dominant and shown in (dominant.lower(), *MONOSPACE)
            if (
                directly_styled
                and dominant
                and where == "footnote"
                and not in_body_font
            ):
                # A footnote made through the API has no font and shows in Normal
                # text's. The run keeps its weight; bold is a separate field.
                font_reset = {
                    "fontFamily": dominant,
                    "weight": family.get("weight", 400),
                }
            size_reset = None
            if where == "footnote":
                if (size.get("magnitude"), size.get("unit")) != (FOOTNOTE_PT, "PT"):
                    size_reset = "10pt"
            elif font_reset and size:
                size_reset = (
                    "clear"  # beside a foreign font the size came with the paste
                )
            if not font_reset and size_reset is None:
                continue
            sample = re.sub(r"[\n\v]", "", text)
            reset = (font_reset, size_reset)
            last = strays[-1] if strays else None
            if last and (last["seg"], last["end"], last["reset"]) == (
                seg,
                start,
                reset,
            ):
                last["end"] = end
                last["sample"] = (last["sample"] + sample)[:SAMPLE_CHARS]
                continue
            stray = {
                "where": where,
                "seg": seg,
                "start": start,
                "end": end,
                "reset": reset,
            }
            stray |= {"sample": sample[:SAMPLE_CHARS], "font": font}
            stray["size"] = size.get("magnitude")
            strays.append(stray)

    scan("body", None, body_runs)
    for footnote_id, footnote in dtab.get("footnotes", {}).items():
        scan("footnote", footnote_id, text_runs(footnote.get("content")))
    return strays, directly_styled, normal_font, dominant


def cmd_fonts(args):
    tab = Tab(load_doc(args.doc), args.tab)
    strays, directly_styled, normal_font, dominant = find_stray_fonts(tab.dtab)
    requests = []
    for stray in strays:
        font_reset, size_reset = stray["reset"]
        # A field named in `fields` but absent from `textStyle` is cleared, so the run
        # inherits it from its paragraph's style.
        style, fields, resets = {}, [], []
        if font_reset:
            fields.append("weightedFontFamily")
            resets.append("clear font")
            if isinstance(font_reset, dict):
                style["weightedFontFamily"] = font_reset
                resets[-1] = f"set {font_reset['fontFamily']}"
        if size_reset:
            fields.append("fontSize")
            resets.append("clear size")
            if size_reset == "10pt":
                style["fontSize"] = {"magnitude": FOOTNOTE_PT, "unit": "PT"}
                resets[-1] = "set 10pt"
        requests.append(
            tab.text_style(
                stray["start"], stray["end"], style, ",".join(fields), stray["seg"]
            )
        )
        found = f"{stray['font'] or '-'} {stray['size'] or '-'}"
        sample = json.dumps(stray["sample"], ensure_ascii=False)
        print(f"{stray['where']}  {sample}  {found}  ->  {', '.join(resets)}")
    if directly_styled:
        print(
            f"body fonts left alone: most of this doc's text is in a font other than its "
            f"Normal text style ({normal_font}), mostly {dominant}, so its look comes from "
            f"direct formatting"
        )
    if not strays:
        print("no stray fonts")
        return
    count = f"{len(strays)} stray run{'' if len(strays) == 1 else 's'}"
    if not args.fix:
        print(f"{count} (run with --fix for the requests that reset them)")
        return
    control = {"requiredRevisionId": tab.revision}
    print(f"{count}; update_doc arguments that reset them:")
    print(
        compact(
            {"documentId": tab.doc_id, "requests": requests, "writeControl": control}
        )
    )


# --- tick ------------------------------------------------------------------------------


def samples(doc_id, tool, after="", before="~"):
    """The doc's samples that `tool` took in this session between two timestamps,
    newest first, as (timestamp, value, size in the caller's context, saved file or
    None, transcript). A read_doc result gives the doc's revision id,
    list_file_revisions the time of its last revision. Only the newest sample's value
    is worked out; failed calls are left out."""
    found = []
    for path in session_transcripts(newer_than=time.time() - 3600 if after else None):
        for stamp, text, is_error in tool_results(path, doc_id, tool):
            if after < stamp < before and not is_error:
                found.append((stamp, text, path))
    pattern = r'"revisionId"\s*:\s*"([^"]+)"'
    if tool == "list_file_revisions":
        pattern = r'"modifiedTime"\s*:\s*"([^"]+)"'
    out = []
    for stamp, text, path in sorted(found, reverse=True):
        saved = saved_path(text)
        size = SAVED_NOTE_CHARS if saved else len(text)
        value = None
        if not out:
            if saved:
                with open(saved, encoding="utf-8", errors="replace") as f:
                    text = f.read()
            # The revision id opens a read_doc result; the newest revision ends a list.
            values = re.findall(pattern, text[:4096] if tool == "read_doc" else text)
            if not text.lstrip().startswith("{") or not values:
                continue
            value = max(values)
        out.append((stamp, value, size, saved, path))
    return out


def own_transcript(state_path):
    """The transcript of the agent running this poll: the one with the newest Bash call
    of a plain `tick` on this state file, which is the call running now."""
    name, newest = os.path.basename(state_path), ("", None)
    for path in session_transcripts(newer_than=time.time() - 3600):
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if name not in line or "gdoc.py tick" not in line:
                    continue
                try:
                    entry = json.loads(line)
                    content = entry["message"]["content"]
                except (ValueError, KeyError, TypeError):
                    continue
                for block in content if isinstance(content, list) else []:
                    if not isinstance(block, dict) or block.get("name") != "Bash":
                        continue
                    command = str(block.get("input", {}).get("command", ""))
                    if name in command and "--seen" not in command:
                        newest = max(newest, (entry.get("timestamp", ""), path))
    return newest[1]


def judge(signal, value):
    """What a fresh sample says: the doc is "changing", it changed and has now been
    still for one poll ("pass"), or it is the "same" as when it was last read."""
    if value != signal["last"]:
        signal["last"] = value
        signal["changing"] += 1
        return "pass" if signal["changing"] >= MAX_CHANGING else "changing"
    return "same" if value == signal["seen"] else "pass"


def tick_seen(args, state, now):
    reads = samples(args.doc_id, "read_doc")
    if not reads:
        die("tick --seen: no read_doc result for this doc in the session; read first")
    read_at, rev, _, saved, _ = reads[0]
    missed, hits = (state or {}).get("missed", 0), (state or {}).get("hits", 0)
    # A read that comes back inline costs its caller thousands of tokens, so such a doc
    # is polled by its revision list, unless that list has shown it misses changes.
    by = "read" if saved or missed >= MAX_MISSED else "list"
    listed = samples(args.doc_id, "list_file_revisions", before=read_at)
    if by == "list" and not listed:
        die(
            "tick --seen: this doc is polled by its revision list, and no sample of it "
            "precedes the newest read. Call list_file_revisions, then read_doc again, "
            "then this."
        )
    list_at, listed = listed[0][:2] if listed else ("", None)
    state = {
        "by": by,
        "rev": {"seen": rev, "last": rev, "changing": 0},
        "list": {"seen": listed, "last": listed, "changing": 0},
        "read_at": read_at,
        "list_at": list_at,
        "active_at": now,
        "checked_at": now,
        "suspect": False,
        "missed": missed,
        "hits": hits,
        "grown": 0,
        "stale": 0,
    }
    detail = "polled by read_doc: no need to sample it"
    if by == "list":
        detail = "polled by revision list: sample before every read"
    if missed:
        detail += (
            f". The revision list has missed {missed} change(s): say so in the log"
        )
    return state, "SEEN", detail, 0, None


def tick_poll(args, state, now):
    """One poll: judge the samples that arrived since the last one, pick the next call."""
    signals = [("rev", "read_doc", "read_at")]
    if state["by"] == "list":
        signals.append(("list", "list_file_revisions", "list_at"))
    # The call made in the same message as this one lands a moment later: wait for it,
    # so a change is judged in the poll that sampled it and not one interval on.
    recent = datetime.fromtimestamp(now - 3, UTC).strftime("%Y-%m-%dT%H:%M:%S")
    arrived = {}
    for _ in range(SAMPLE_WAIT_S):
        for name, tool, at in signals:
            arrived[name] = samples(args.doc_id, tool, after=state[at])
        if any(new and new[0][0] > recent for new in arrived.values()):
            break
        time.sleep(1)
    said = {}
    for name, _, at in signals:
        new = arrived[name]
        if not new:
            continue
        state[at] = new[0][0]
        state["grown"] += sum(sample[2] for sample in new)
        said[name] = judge(state[name], new[0][1])
        if name == "rev":
            state["checked_at"] = now
        if name == "rev" and said[name] == "same":
            # The watcher holds this revision already, so drop the app's copies of the
            # reads this poller made. Another agent's read is that agent's to keep.
            own = own_transcript(args.state)
            for _, _, _, saved, path in new:
                if saved and path == own and "/tool-results/" in saved:
                    os.remove(saved)
    state["grown"] += TURN_CHARS
    state["stale"] = 0 if said else state["stale"] + 1
    detail = " ".join(f"{name}={verdict}" for name, verdict in said.items()) or "none"

    if state["by"] == "list":
        list_still = state["list"]["last"] == state["list"]["seen"]
        if state["suspect"] and "list" in said:
            state["suspect"] = False
            if list_still:
                # A list sample taken after the read still shows nothing.
                state["missed"] += 1
                said["list"] = "pass"
                detail += (
                    ", MISSED: the revision list does not show a change read_doc saw"
                )
        elif said.get("rev", "same") != "same" and list_still:
            # The read saw a change before the list did: give the list one more poll.
            state["suspect"], state["active_at"] = True, now
            return state, "POLL", detail + ", list not moved yet", ACTIVE_S, "list"

    if "pass" in said.values():
        if said.get("list") == "pass" and "MISSED" not in detail:
            state["hits"] += 1  # the list showed this change before a read did
        for signal in (state["rev"], state["list"]):
            signal["seen"], signal["changing"] = signal["last"], 0
        # A read that saw the change is on hand unless only the list has spoken.
        fresh_read = "rev" in said or "MISSED" in detail
        return state, "PASS", detail, 0, None if fresh_read else "read"
    if "changing" in said.values():
        state["active_at"] = now
        return state, "POLL", detail, ACTIVE_S, state["by"]
    if state["stale"] >= MAX_STALE:
        return state, "FAIL", "no sample reached tick", 0, None
    idle = now - state["active_at"]
    if idle >= STOP_AFTER:
        return state, "STOP", f"no change for {idle / 60:.0f} min", 0, None
    if state["grown"] >= RESPAWN_CHARS:
        return state, "RESPAWN", f"about {state['grown']} characters in", 0, None
    pause = (
        ACTIVE_S if idle < ACTIVE_FOR else IDLE_S if idle < IDLE_FOR else DEEP_IDLE_S
    )
    if state["stale"]:
        pause = STALE_S  # the call made beside this one has not come back yet
    # An inline read is thousands of tokens, so the checks thin out as the doc goes
    # quiet, and once the list has shown that it catches changes.
    gap = CHECK_S if state["hits"] < TRUST_HITS else SLOW_CHECK_S
    check = state["by"] == "read" or now - state["checked_at"] >= max(gap, 5 * pause)
    detail += f", idle {idle / 60:.0f} min"
    return state, "POLL", detail, pause, "read" if check else "list"


def cmd_tick(args):
    now = time.time()
    try:
        with open(args.state, encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError):
        state = None
    stop_file = args.state + ".stop"  # touched by whoever stops the watcher
    if args.seen:
        if os.path.exists(stop_file):
            os.remove(stop_file)
        state, verdict, detail, pause, call = tick_seen(args, state, now)
    elif state is None:
        die("tick: no state yet; the watcher runs tick --seen first")
    elif os.path.exists(stop_file):
        verdict, detail, pause, call = "STOP", "the watcher was stopped", 0, None
    else:
        late = now - state.get("due_at", now)
        state, verdict, detail, pause, call = tick_poll(args, state, now)
        if late > LATE_S:
            detail += f", {late:.0f} s late"
    state["due_at"] = now + pause
    with open(args.state, "w", encoding="utf-8") as f:
        json.dump(state, f)
    with open(args.state + ".log", "a", encoding="utf-8") as f:
        stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        f.write(f"{stamp} {verdict} {detail}; next={call} sleep={pause}\n")
    time.sleep(pause)
    calls = {
        "read": f'read_doc with documentId "{args.doc_id}"',
        "list": f'list_file_revisions with fileId "{args.doc_id}"',
    }
    if verdict == "SEEN":
        print(f"SEEN: {detail}")
    elif verdict == "POLL":
        exact = " Run it exactly as given, with no sleep." if "late" in detail else ""
        print(
            f"POLL: in one message, call {calls[call]} and run this same command "
            f"again.{exact}"
        )
    elif call:
        print(f"{verdict}: call {calls[call]}, then reply with the one word {verdict}.")
    elif verdict == "FAIL":
        print(f"FAIL: reply with these words: FAIL {detail}")
    else:
        print(f"{verdict}: reply with the one word {verdict}.")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("grab")
    p.add_argument("doc_id")
    p.add_argument("out")
    p.add_argument("--max-age", type=float, default=300, help="seconds; older fails")
    p = sub.add_parser("dump")
    p.add_argument("doc")
    p.add_argument("out")
    p.add_argument("--tab")
    p.add_argument("--max-lines", type=int, default=120)
    p = sub.add_parser("edit")
    p.add_argument("doc")
    p.add_argument("edits")
    p.add_argument("--tab")
    p.add_argument("--suggest", action="store_true")
    p = sub.add_parser("fonts")
    p.add_argument("doc")
    p.add_argument("--tab")
    p.add_argument("--fix", action="store_true")
    p = sub.add_parser("tick")
    p.add_argument("state")
    p.add_argument("doc_id")
    p.add_argument("--seen", action="store_true")
    args = parser.parse_args()
    commands = {"grab": cmd_grab, "dump": cmd_dump, "edit": cmd_edit}
    commands |= {"fonts": cmd_fonts, "tick": cmd_tick}
    commands[args.cmd](args)


if __name__ == "__main__":
    main()
