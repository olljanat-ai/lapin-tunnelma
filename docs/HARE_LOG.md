# Hare log

A white mountain hare that visits the snowfall scene now and then: `snowfall_hare.mp4`, made in `blender/forest_hare`.

## Before stage 0 (2026-12-24)

Waiting for the model: `blender/forest_hare/` does not exist yet, so there are no `assets/hare/` or `reference/` files.

- In place: `blender/snowfall/cache/final/` with `picture_.exr`, `depth_.exr` and `scene.bin`. The GPU was free.
- `snowfall.mp4` is 66.6 MB and all media 93 MB.
- Not done: `snowfall_hare.c` and its test against `snowfall_real.c`. The settings do not allow running `snowfall_hare.exe`.

Worked out from the numbers in `snowfall/scene.py`, not yet checked against the depth map:

- A 55 cm hare is 87 px long at 7.5 m and 73 px at 9 m, at 1920 px. The picture is 13.3 m wide at 8.25 m.
- All trees and mounds in the scene are farther away than 9 m: the nearest is a small sapling at 9.4 m, and the drift on the right is
  at about 14 m. A hare that stays at 7.5-9 m passes in front of them all, and can only come and go at the picture's edges.
- To leave behind the drift (x 3.6, y 14.4) it must turn away to about 15.5 m, where it is about 42 px long.
