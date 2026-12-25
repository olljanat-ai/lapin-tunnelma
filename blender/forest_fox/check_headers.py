"""Checks that videos have the same decoder header, frame count and size as the first one. The app plays a rare video only if they do.

./tools/win/blender.ps1 blender/forest_fox/check_headers.py <snowfall.mp4> <other.mp4> ...
"""
import os
import sys


def box(data, name, extra=0):
    at = data.index(name)
    return data[at + 4 + extra:at - 4 + int.from_bytes(data[at - 4:at], "big")]


first = None
for path in sys.argv[sys.argv.index("--") + 1:]:
    data = open(path, "rb").read()
    head = data[data.index(b"moov"):] if data.index(b"moov") < data.index(b"mdat") else data
    now = box(head, b"avcC"), int.from_bytes(box(head, b"stsz")[8:12], "big")
    first = first or now
    print(os.path.basename(path), f"{len(data) / 1e6:.2f} MB, {now[1]} frames, header", "SAME" if now == first else "DIFFERENT", now[0].hex())
