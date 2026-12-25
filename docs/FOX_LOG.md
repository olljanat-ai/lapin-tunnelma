# Fox log

A red fox that visits the snowfall scene: `snowfall_fox.mp4`, made in `blender/forest_fox`. The user asked for a fox and a lynx on
2026-12-25. **The fox was accepted ("looks good") and goes in the next app release.** The lynx did not look realistic enough and is **on hold**: it is
only in the branch `lynx-visit` (PR #18) and in `media-v9`, and is not in the app. Do not merge or continue it before the user asks.

## Choices

- **No downloaded model.** No free fox with a suitable licence was found. The fox is built in code: cones melted together into a skin, real hairs, and footfalls
  planned one by one. The video has no non-commercial limit from the fox.
- `critter.py` is the shared part (body, fur, walk), also used by the lynx. `fox.py` has the shape, colours and choreography.
- Always the same draw as the hare and the reindeer. The bear keeps its 30 minutes.

## The visit

Comes from the left at a trot, stops at 4.8 s, tilts its head and listens, leaps at 8.9 s and dives into the snow with its front paws, digs, lifts its
head at 11.5 s, leaves at 14.5 s and looks back once. Seen in frames 36-663. 7.4-8.4 m away.

## How to make it again

1. `./tools/win/blender.ps1 blender/forest_fox/move.py --animal fox`: movement and measurements, a minute.
2. `look.py --animal fox --number NN`: the animal alone. `--sheet a b every`: many moments in one picture.
3. `visit.py --animal fox --folder visit_02 --ground`: the tracks.
4. `visit.py --animal fox --folder visit_02 --part N --frames a b`: the layers. Two or three parts at the same time.
5. `snowfall_hare.exe <scene.bin> 1920 30 1.7 blender/forest_fox/out/visit_02 layers=blender/forest_fox/cache/visit_02`. The output folder must exist.
6. `forest_hare/check_visit.py`, then encoding as below.

| Check | Result |
|---|---|
| Frames 1-30 and 871-900 against the snowfall, before encoding | all 60 identical |
| Missing frames, gaps in the layers | none (629 layers, 36-664) |
| Jumps in size and light | only at the edges of the picture and in the leap |
| Decoder header (`check_headers.py`), all snowfall videos | the same |
| Feet | slide 0 mm (middle value), 75 mm at most, in the landing |

Weak: tracks and the snow thrown up at the landing are faint, and a leg is up to 11 cm too short for its place in the landing frame.

## Encoding, all snowfall videos (`media-v8`)

At 12 Mbit/s a fifth snowfall video did not fit in the app. All snowfall videos were made again from the original frames at a lower rate, so that the
picture does not change when an animal comes:

`-preset veryslow -b:v 7.7M -maxrate 10M -bufsize 16.4M -g 900 -keyint_min 900 -sc_threshold 0`, otherwise as in `tools/render/README.md`.

- 28.2 MB each instead of 42.1 MB. Room for six.
- At 7.4 Mbit/s the SSIM of the brightness was 0.951, against 0.966 at 12 Mbit/s: flakes in front of the far forest are a little softer. `-tune ssim` gives a
  better number (0.957) but looks mushy, so it is not used.
- With the fox but not the lynx there is room for about 9 Mbit/s. That needs a new encoding of all five and a new media release.
- The user has not said whether the lower rate was compared on the TV. The larger videos stay in `media-v7`. The real cure is the asset pack, `docs/ASSET_PACK.md`: then all
  can go back to 12 Mbit/s.
