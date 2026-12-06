"""Put back the watcher's edits when a stale editor save overwrote them.

VS Code autosaves an unsaved buffer over whatever the watcher just wrote (with
files.saveConflictResolution=overwriteFileOnDisk it does so silently). This three-way merges the
last pass's edits back in: base = FILE before the pass, theirs = FILE after it, ours = FILE now.

  start FILE STATE  restore the last pass's edits if a save dropped them, then snapshot FILE as the
                    new pass's base. Run before a pass's first edit.
  end FILE STATE    snapshot FILE as the pass's result. Run after the pass's last write.

STATE is a path prefix for the snapshots ($P in the skill). Each pass's edits are restored at most
once: if he drops them again, that was deliberate. Where both sides changed the same words (often
text he typed mid-pass, which the "after" snapshot caught), his side wins and the rest of the pass's
edits still go back in.
Usage: python3 -I restore.py start|end FILE STATE
"""

import os
import re
import subprocess
import sys
import tempfile

cmd, path, state = sys.argv[1:4]
base, mine = state + ".base", state + ".mine"


def read(p):
    with open(p) as f:
        return f.read()


def words(text):
    """One word (with its trailing whitespace) per line, newlines escaped as \\x1f.

    git merge-file works by line, and a paragraph or a run of list items is one block of lines, so a
    line-level merge loses an agent fix whenever he edits a neighbouring line. Words make the merge
    fine-grained enough that his typing nearby doesn't conflict with it.
    """
    return "".join(
        w.replace("\n", "\x1f") + "\n" for w in re.findall(r"^\s+|\S+\s*", text)
    )


def merge_words(ours, base_text, theirs):
    tmp = tempfile.mkdtemp()
    paths = []
    for name, text in (("ours", ours), ("base", base_text), ("theirs", theirs)):
        paths.append(os.path.join(tmp, name))
        with open(paths[-1], "w") as f:
            f.write(words(text))
    merge = subprocess.run(
        ["git", "merge-file", "-p", "--quiet", "--ours", *paths],
        check=False,  # nonzero only on error: --ours resolves conflicts
        capture_output=True,
        text=True,
    )
    return merge.returncode, merge.stdout.replace("\n", "").replace("\x1f", "\n")


def restore():
    if not (os.path.exists(base) and os.path.exists(mine)):
        return "restore: nothing from the last pass"
    now = read(path)
    code, merged = merge_words(now, read(base), read(mine))
    os.remove(base)
    os.remove(mine)
    if code != 0:
        return f"restore: git merge-file failed (exit {code}), left his version"
    if merged == now:
        return "restore: nothing to put back"
    with open(path, "w") as f:
        f.write(merged)
    return "restore: a save had dropped the last pass's edits; merged them back"


if cmd == "start":
    print(restore())
    with open(base, "w") as f:
        f.write(read(path))
elif cmd == "end":
    with open(mine, "w") as f:
        f.write(read(path))
else:
    sys.exit(__doc__)
