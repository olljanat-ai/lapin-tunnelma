# Bear log

A brown bear that seldom visits the snowfall scene: `snowfall_bear.mp4`, made in `blender/forest_bear`. Made like the hare
(`docs/HARE_LOG.md`) and the reindeer (`docs/REINDEER_LOG.md`), with the same stops: the user accepts each stage before the next one.

## Decided by the user (2026-12-25)

- The bear is added, although bears sleep in the middle of the winter.
- **At most one visit in 30 minutes.** It has no timer of its own: it is one of the visitors, and is left out of the draw for 30 minutes after a visit.
- The model is WildMesh 3D's bear, not one of our own and not a bought one.
- Google Play's asset packs, if the videos do not fit otherwise. They fit after all: 195.6 MB with the bear, and Google Play's limit is 200 MB.

## The model

[BEAR - Realistic 3D Model (DEMO FREE)](https://sketchfab.com/3d-models/bear-realistic-3d-model-demo-free-8ba2b39b31474ddd96d95d47119250b1),
WildMesh 3D, 13,600 triangles, CC Attribution-NonCommercial: credit, **no commercial use**, like the hare. The user saw the licence in the download
window (2026-12-25). Take the original format, FBX, 17 MB. Do not take "Realistic Bear 3D Model 2.0 (Demo)": its text says personal use only.

The file goes in `blender/forest_bear/assets/bear/`, which Git ignores. Then:

1. `./tools/win/blender.ps1 blender/forest_hare/unpack.py forest_bear`
2. `./tools/win/blender.ps1 blender/forest_hare/inspect_model.py <the .fbx in blender/forest_bear/cache/source>`

## Plan

| Stage | What | Stop |
|---|---|---|
| 0 | The model: bones, movements, size. Path from above, and its size in the forest | 1 |
| 1A | The bear alone, still: our own fur, eyes, snow on the back | 2 |
| 1B | Three stills in the forest: comes, sniffs the air, leaves | 3 |
| 2 | The movement alone, then the whole visit at 1280x720 with tracks | 4, 5 |
| 3 | Full size, 12 Mbit/s H.264 like the other three | 6 |
| 4 | The app: the 30 minutes, asset pack, test on the TV | 7 |

- Alone, about 1.0 m at the shoulder and 1.8 m long, 13-15 m from the camera: about 165 pixels long at 13 m.
- The visit: walks slowly out of the trees, stops, lifts its nose and sniffs, looks round, walks on. Frames 1-30 and 871-900 equal the snowfall.
- Differs from the reindeer: the whole sole of the hind foot is on the ground, broad paws with claws, low head, rolling heavy walk, loose long fur.

## Stages 2-4: the visit, full size and the app (2026-12-25)

The user accepted all remaining stages in advance, together with the release: media `media-v7`. **Not seen on a TV yet**, and the user has not watched
the finished video before the release.

How to make it again, after `move.py`:

1. `visit.py --folder visit_01 --ground`: the tracks, one minute.
2. `visit.py --folder visit_01 --frames 31 440 --part 1` and `--frames 441 870 --part 2` at the same time. 4.1 s a frame alone.
3. `snowfall_hare.exe <scene.bin> 1920 30 1.7 blender/forest_bear/out/visit_01 layers=blender/forest_bear/cache/visit_01`, 136 s.
4. Encoding: as the snowfall, but `-b:v 11.4M -maxrate 14.67M -bufsize 24M -sc_threshold 0`.

| Check | Result |
|---|---|
| Frames 1-30 and 871-900 against the snowfall, before encoding | all 60 identical |
| Missing frames | none |
| Jumps in size and light | only from frame 838 on, when almost all of the bear is behind the tree |
| Nearest branch to the middle line of the body (`check_trees.py`) | 0.53 m, half a body is about 0.36 m |
| Decoder header (`extradata`) against `snowfall.mp4` | the same, so the app accepts it as a rare video |
| Against the original frames, SSIM | 0.973, as the snowfall |
| Size | 42.1 MB; all six videos 195.6 MB, 187 in the units of our scripts |

The app: the bear is one of the visitors, and `VideoLoop.chooseRare()` leaves it out for 30 minutes after a visit (`Scene.SELDOM`), 2 minutes in a debug
build. The time is remembered when the scene changes, but not when the app is closed. The asset pack was not needed: `docs/ASSET_PACK.md`.

To test on the TV: the bear comes and goes without a jump at both changes of file, the hare and the reindeer still come, and the bear never comes twice
within 2 minutes (`app.ps1 log`: `Rare video snowfall_bear`).

Weak: the coat is dark in the middle of the opening, thin stalks in front of the bear vanish, and the tracks are faint.

## Stage 2, first half: the movement alone (2026-12-25)

Accepted by the user (STOP 4). Preview: `review/move_02.mp4`, seconds 5-25 of the visit, with a camera that follows the bear, thicker and fewer hairs, and no forest.

- `move.py` (under a minute) calculates all 900 frames and writes `cache/motion.npz`. `preview.py --folder NAME` draws them, `--sheet` puts them in one picture.
- Each footfall has a fixed place on the snow. The body does the model's own walk, and each leg is bent so that its foot stays on its place and follows
  the bumps. When it stops, one hind foot steps up to the standing pose.
- The visit: seen 1.0-28.2 s, stops at 12.9 s, lifts its nose and sniffs, turns its head towards the camera, looks ahead, and walks on at 16.8 s.
- Measured: feet slide 3 mm (middle value), 31 mm at most, less than 3 pixels at 1920. Never fewer than two feet on the ground. In 1 % of the cases a foot
  is more than 4 cm from its planned place, 7 cm at most, because the leg is too short.
- Eevee does not show the fur, although the same way worked for the reindeer. Cycles with 10 samples: 1.8 s a frame alone. Three at the same time are
  slower, 2.7 s a frame together.

## Stage 1B: three stills in the forest (2026-12-25)

Accepted by the user (STOP 3). `stills.py --folder NAME`, then `snowfall_hare.exe` (unchanged) with frames 134 424 685. Pictures: `review/forest_04_*.png`
(comes, sniffs, leaves, and all three enlarged four times). The layers take 84 s at 128 samples.

- Size at 1920: 105 x 80 pixels when it comes (15.8 m away, half turned to the camera), 144 x 91 in the middle (14.6 m), 135 x 92 when it leaves (14.8 m).
- The fur was almost black in the blue light, so its colours are now nearly twice as light, with more snow on the back. **`bear_03` in the studio is
  the older, darker fur.**
- A foot stands when it hardly moves over the ground: 15-17 of 30 frames, and it slides 2-4 cm. The height of the foot gave wrong places for the prints.
- `behind()`: thin stalks in front of the bear made white dots, because their pixels also hold bright snow. The bear is now drawn over them, a
  little darker, so a stalk in front of it can hardly be seen. The layer's distance is 2 m too near on purpose, or the drawing program cuts them out again.
- Left for stage 2: the feet do not follow the uneven snow one by one. The tracks in the middle are faint, because the snow is seen from a low angle.

## Stage 1A: the brown bear alone, stills (2026-12-25)

Accepted by the user (STOP 2). Pictures: `review/bear_03_*.png` (side, front, face, walk, and final at its real size in the video). No reference photos
were used and there was no fresh-eyes review. `studio.py --number NN` draws all five in about a minute, `--views skin` shows the shape without fur.

- `bear.py` is built on `forest_hare/hare.py`: new shape, fur, colours and eyes. Skin, bones and claws are the model's.
- Shape: hump, lower rump, thicker neck and legs, broader paws and head, small round ears. 1.75 m long, 1.10 m at the hump and 1.00 m at the
  rump, without the fur.
- 342,000 hairs, 4-10 cm on the body and 1-3 cm on the face. Built in 8 s, 8-11 s a picture.
- `bear_01`: too pale and grey, bald muzzle, round snow balls on the back. `bear_02`: looked like a cub, with a high forehead and a short muzzle.
- Weak: the eyes are half closed, the muzzle is smooth close up, and the claws are clean. Hardly visible at 140 pixels.
- The pictures have studio light. The colour must be judged again in the forest's blue light.

## Stage 0: the model and the path (2026-12-25)

Accepted by the user (STOP 1): a brown bear made of the black bear, from right to left, this size. `check_model.py` (pictures and measurements, a minute) and `path.py --number NN`. Pictures: `review/model_02_*.png`,
`path_from_above_01.png` and `sizes_in_forest_01.png` (the model's outline from its included walk, plain brown, moved to three places).

- `BEAR_DEMO.fbx`, 9.5 MB, one mesh, 13,640 triangles, 2048 px colour texture, 296 bones, most of them only end pieces. The names are as in the hare.
- **It is an American black bear**: the texture, and the movement is called `BlackBear_Idle`. For a brown bear: a hump at the shoulders (the back is now level
  there and highest at the rump), a dished and broader face, smaller and rounder ears, thicker neck and legs with long fur, brown colour.
- Two movements at 24 fps: standing (541 frames) and `WalkFast_F` (31 frames). In the walk each foot is down 37-40 % of the time by a 1.5 cm limit.
- The movements set the scale of the bones, so the size is given by a parent object. `model_01` is at full size and cut off: ignore it.
- At 0.60 of the model: 1.74 m long, 1.07 m high with the ears, back 1.02-1.06 m, 0.59 m wide. Its walk is then 1.13 m/s without sliding.
- Path: the reindeer's, with the bend from the branch. 14.6-15.2 m away, so the bear is 137-143 pixels long at 1920 (the plan said 165, at 13 m).
  The distance from the wider body to the branches is not measured yet.

| Direction | Seen | Stops | Last visible tracks |
|---|---|---|---|
| Left to right, as the hare and the reindeer | 1.4-28.6 s | 12.9-17.1 s | 27.6 s, x 12.1 |
| **Right to left** (recommended) | 1.0-28.2 s | 12.7-16.9 s | 26.7 s, x -10.2 |

Right to left is a change from the other visitors, and the last tracks get about a second more to fill, on ground that shows them less.

## Credits

In `docs/CREDITS.md` and `docs/STORE.md`. The download window did not show the version of the licence. 4.0 is written because the hare, by the same
author on the same site, has it. **To do: check it on the model's page.**
