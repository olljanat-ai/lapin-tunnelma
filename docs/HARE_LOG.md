# Hare log

A white mountain hare that visits the snowfall scene now and then: `snowfall_hare.mp4`, made in `blender/forest_hare`.

Since `media-v8` all snowfall videos are 28 MB at 7.7 Mbit/s, from the same frames: see `docs/FOX_LOG.md`.
From `media-v5` to `media-v7` the video was 42 MB at 12 Mbit/s, from the same frames, and a reindeer visits by turns with the hare: see `docs/REINDEER_LOG.md`.
To remove only the hare, delete its file and its name in the snowfall line of `Scene.java`, and publish the media again.

## Stages 2-4: movement, video, app (2026-12-24)

The user accepted STOP 3 and let the maker choose: sits at 7.5 m, leaves behind the drift on the right.

1. `move.py` calculates the whole visit (`cache/motion.npz`), and `sheet.py` draws it without the forest.
2. `visit.py --folder trial_01` renders the layers of 486 frames and the tracks. 3 s a frame alone. Two parts at a time
   (`--part 1` and `2`, with `--frames`) took 5 s a frame each, about 22 minutes together, 1.9 GB of GPU memory.
3. `snowfall_hare.exe <scene.bin> 1920 30 1.7 blender/forest_hare/out/final layers=blender/forest_hare/cache/trial_01`, 131 s.
4. The ffmpeg command of the snowfall video, unchanged: `review/final_01.mp4`, now `snowfall_hare.mp4` in the app.

Visit: comes from the left at 1.5 s, sits 8.2-14 s, hidden behind the drift by 17.7 s. The snow fills the tracks from 13 s, gone at 27.7 s.

Checked:

- Without a hare all 900 frames are still identical to the original tool's (890 at 640 px, 10 at 1920).
- `check_visit.py`: the first and last 30 frames are identical to the snowfall's before encoding. No missing frames, no jumps in
  size, light, place or shadow except where the hare is almost out of sight or its shadow is almost nothing.
- 1920x1080, 900 frames, 30 s, High 4.1. SPS and PPS identical to `snowfall.mp4`, byte for byte.
- By eye, from contact sheets and close-ups. Feet slide 10 mm in the middle case, 59 mm at worst (a front foot when sitting down).

Sizes: 66.8 MB at 18 Mbit/s, 51.9 MB at 14 (`final_01_14M.mp4`, same SPS and PPS). All media is 160 MB, 30 MB below the limit. The
14 Mbit/s version would leave 45 MB, but was not compared by eye.

App: `Scene.rare` is optional, and `VideoLoop` goes from one file to the other in the same decoder. First visit 3-5 minutes after the
scene starts, then every 8-12 minutes. In a debug build the first is at the first loop point after 15-20 s, the next after 45-50 s.
To remove the hare: delete `snowfall_hare.mp4` and the last value of the snowfall line in `Scene.java`, and publish the media again.

Not tested: a TV. Watch at least three visits, both changes of file, and changing the scene during a visit.

## Stage 1B: the hare in the forest, stills (2026-12-24)

`forest.py` renders the layers of one frame (about 30 s alone on the computer, three small renders at the scale of 3840x2160), and
`snowfall_hare.exe ... layers=blender/forest_hare/cache/<name> <frame - 1>` puts them in the forest. How it works:

- The hare is rendered with the snow as a cut-out, so its sunken feet are hidden by the real shape of the ground.
- Shadow and tracks: the same snow is rendered with and without them, and the finished picture is multiplied by the ratio.
- Flakes: all are drawn as before, and those nearer than the hare a second time, for the hare only.
- Trees, stalks and drifts hide the hare by the depth map of the finished forest.

Stills: `still_01` tracks hardly visible, ears in one line. `still_02` turned 17 degrees towards the camera. `still_03` the hop: hind
feet buried behind a small ridge, and it stands among the dry stalks at x -1.9.

Shown at STOP 3: `still_04` (sitting, 8.25 m), `still_05` (hop), both with `_zoom`, and
`compare_distance.png` with the sitting hare at 7.5 m (`still_06`), 8.25 m and 9 m (`still_07`): 82, 75 and 69 pixels long.
In the hop it is 94 pixels. Hind prints 14.5 cm long and 7 cm deep, front ones 7.5 and 5.2 cm.

Scores: a mountain hare 5, seen from the sofa 4, light and haze 5, sits in the snow 4, clean edges 5, tracks 3 at 8.25 m
and 5 at 7.5 and 9 m. At 8.25 m the ground slopes away from the camera, and the prints are only thin dashes. At 7.5 m the hare
also passes in front of the dry stalks (y 8.3) instead of through them. Recommended: 7.5 m. Not judged on a TV.

## Stage 1A: the hare alone (2026-12-24)

Accepted by the user (STOP 2): `review/hare_03_*.png` and `compare_03.png` (original model above). No reference photos.

- `hare.py` builds it, `studio.py --number NN` renders the four pictures (about 50 s together).
- Numpy moves the skin and each hair with the same bone matrices, so hair cannot slide on the skin or change between frames.
- 257,748 hairs of 6 points, 2-44 mm; 140,656 triangles of skin, smoothed twice. About 5 s to build, 0.9 s for each new pose.
- 12-13 s for a 1200x960 picture and under 1 s at the size of the final video, 64 samples. 825 MB of GPU memory at one reading.
- Changed: thicker neck, round tail, hind feet 1.55 times wider, own eyes, no teeth or tongue, whole hare 0.95 of the model.
- `hare_01`: front legs too far forward, eye in a bald ring, flat nose, no visible whiskers. `hare_02`: eye mirrored the sky.
- Not tested yet: shimmer in movement, and the hair in other poses than sitting.

Scores: shape 4, fur 4, colour and ear tips 5, eye 4, nose and whiskers 3, feet 3, at its final size 5.
Weak: the nose is a simple soft dot, the front paws are a little like a toy's, the skin round the eye is a bare dark ring close up.

## Stage 0: the model (2026-12-24)

Accepted by the user (STOP 1). Pictures: `review/model_01_sides.png`, `_head`, `_included`, `_poses`.
Run `unpack.py` once, then `inspect_model.py` (the list) and `check_model.py` (21 pictures, about 90 s).

- `RABBIT_DEMO.fbx`, 3 MB, and `T_Rabbit.png`, 1024 px, colour only. No normal or roughness map, no hair, no whiskers.
- One mesh, 9,232 triangles, 4,673 vertices, every vertex tied to 1-4 bones. 96 open edges (not located). The outline
  shows straight edges on the back and rump.
- 102 bones, many of them only end pieces. Ears (3 each), eyes, eyelids, nose, jaw, two tail bones, collarbones.
- Two movements at 24 fps: `Rabbit_Idle` (221 frames, crouched, nearly still) and `Rabbit_WalkSlow_F` (26 frames), which is
  really a hop. Missing: sitting up, fast jumps, turning, starting and stopping.
- Size as imported: 60 cm long crouched, 32 cm high. Ear about 15 cm, head about 17 cm, skeleton foot points not on one level:
  the resting pose reaches 5 cm below zero.
- The leap in `model_01_poses.png` has a front paw through the neck. That is a wrong angle in `check_model.py`, not a model fault.

## The combining tool (2026-12-24)

`tools/render/snowfall_hare.c` includes `snowfall_real.c`. Drawing the hare inside the original's pixel loop changed 1-5 values by
1 in 291 of 900 frames without a hare, so the hare now has a function of its own, after an untouched copy of the loop. With that, and the hare in the tool, all 900 frames are identical again. Test without a hare: all 900 frames, 890 of them at
640x360 and 10 at 1920x1080, compared byte by byte with `compare_frames.py`. **Repeat it when the hare is added to the tool.**
The first build differed by 1 of 255 in about 200 values of each full-size frame: with `-ffast-math` the compiler rounded
`flake()` differently, because the original's unused `main` also called it. That `main` is now static, so it is dropped.
Adding the hare can bring this back. All frames take about 100 s for each tool at 640 px, hardly less than at 1920: the work is in the flakes, not in the size.

## Place (from the numbers in `snowfall/scene.py`, not yet checked against the depth map)

- A 55 cm hare is 87 px long at 7.5 m and 73 px at 9 m, at 1920 px. The picture is 13.3 m wide at 8.25 m.
- All trees and mounds in the scene are farther away than 9 m: the nearest is a small sapling at 9.4 m, and the drift on the right is
  at about 14 m. A hare that stays at 7.5-9 m passes in front of them all, and can only come and go at the picture's edges.
- To leave behind the drift (x 3.6, y 14.4) it must turn away to about 15.5 m, where it is about 42 px long.
