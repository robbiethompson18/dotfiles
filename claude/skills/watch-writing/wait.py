"""Block until FILE differs from PREV and has been quiet, or time out.

Exit 0: FILE changed and has not been modified for 10 s (or has been changing for 60 s).
Exit 3: no change within the timeout (default 540 s).
Usage: python3 -I wait.py FILE PREV [timeout_seconds]
"""
import filecmp
import os
import sys
import time

path, prev = sys.argv[1], sys.argv[2]
timeout = float(sys.argv[3]) if len(sys.argv) > 3 else 540.0
start = time.time()
first_seen_changed = None
while True:
    now = time.time()
    changed = not (os.path.exists(prev) and filecmp.cmp(path, prev, shallow=False))
    if changed:
        first_seen_changed = first_seen_changed or now
        if now - os.path.getmtime(path) >= 10 or now - first_seen_changed >= 60:
            sys.exit(0)
    if now - start >= timeout:
        sys.exit(3)
    time.sleep(1)
