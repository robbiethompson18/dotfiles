"""Put back the watcher's edits when a stale editor save overwrote them.

VS Code autosaves an unsaved buffer over whatever the watcher just wrote (with
files.saveConflictResolution=overwriteFileOnDisk it does so silently). This three-way merges the
last pass's edits back in: base = FILE before the pass, theirs = FILE after it, ours = FILE now.

  start FILE STATE  restore the last pass's edits if a save dropped them, then snapshot FILE as the
                    new pass's base. Run before a pass's first edit.
  end FILE STATE    snapshot FILE as the pass's result. Run after the pass's last write.

STATE is a path prefix for the snapshots ($P in the skill). Each pass's edits are restored at most
once: if he drops them again, that was deliberate. Where both sides changed the same lines (often
text he typed mid-pass, which the "after" snapshot caught), his side wins and the rest of the pass's
edits still go back in.
Usage: python3 -I restore.py start|end FILE STATE
"""

import os
import subprocess
import sys

cmd, path, state = sys.argv[1:4]
base, mine = state + ".base", state + ".mine"


def read(p):
    with open(p) as f:
        return f.read()


def restore():
    if not (os.path.exists(base) and os.path.exists(mine)):
        return "restore: nothing from the last pass"
    now = read(path)
    merge = subprocess.run(
        ["git", "merge-file", "-p", "--quiet", "--ours", path, base, mine],
        check=False,  # nonzero only on error: --ours resolves conflicts
        capture_output=True,
        text=True,
    )
    os.remove(base)
    os.remove(mine)
    if merge.returncode != 0:
        return f"restore: git merge-file failed (exit {merge.returncode}), left his version"
    if merge.stdout == now:
        return "restore: nothing to put back"
    with open(path, "w") as f:
        f.write(merge.stdout)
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
