#!/usr/bin/env python3
"""
Surgical fix: rewrite lines 111-115 of ryu/app/wsgi.py with correct indentation.
Target structure:

class _AlreadyHandledResponse(Response):
    # XXX: Eventlet API should not be used directly.
    try:
        from eventlet.wsgi import ALREADY_HANDLED
    except ImportError:
        ALREADY_HANDLED = b''
    _ALREADY_HANDLED = ALREADY_HANDLED
"""
import site
import os

for p in site.getsitepackages():
    f = os.path.join(p, "ryu/app/wsgi.py")
    if not os.path.exists(f):
        continue

    lines = open(f).readlines()

    # Find line index of 'class _AlreadyHandledResponse'
    class_line = None
    for i, l in enumerate(lines):
        if "class _AlreadyHandledResponse" in l:
            class_line = i
            break

    if class_line is None:
        print("class _AlreadyHandledResponse not found")
        break

    # Lines 111-115 are indices 110-114 (0-based)
    # We know from the output exactly what they are; replace indices 110-114
    # with the correct indented block.
    # class_line == 108 (0-based), so the body starts at 109+
    # comment is at 109, then 110-114 is the broken try block

    comment_line = class_line + 1   # '    # XXX: ...'
    block_start  = class_line + 2   # first line of broken try (index 110)
    block_end    = class_line + 6   # exclusive — covers indices 110..114

    print(f"Replacing lines {block_start+1}–{block_end} (0-based {block_start}–{block_end-1})")
    print("Before:")
    for i in range(block_start, min(block_end+1, len(lines))):
        print(f"  {i+1:4d}: {repr(lines[i])}")

    replacement = [
        "    try:\n",
        "        from eventlet.wsgi import ALREADY_HANDLED\n",
        "    except ImportError:\n",
        "        ALREADY_HANDLED = b''\n",
        "    _ALREADY_HANDLED = ALREADY_HANDLED\n",
    ]

    new_lines = lines[:block_start] + replacement + lines[block_end:]
    open(f, "w").writelines(new_lines)

    print("\nAfter:")
    result = open(f).readlines()
    for i in range(class_line, class_line + 10):
        print(f"  {i+1:4d}: {repr(result[i])}")
    break

print("\n=== Import test ===")
try:
    import sys
    for mod in list(sys.modules.keys()):
        if "ryu" in mod or "eventlet" in mod:
            del sys.modules[mod]
    from ryu.base import app_manager
    from ryu.app.wsgi import WSGIApplication
    print("OK — Ryu imports successfully")
except Exception as e:
    print(f"STILL FAILING: {e}")
