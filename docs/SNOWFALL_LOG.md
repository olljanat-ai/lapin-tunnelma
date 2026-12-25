# Snowfall log

Realistic forest in `blender/snowfall`, for the `snowfall` video.

**Finished:** `review/final_02.mp4` was accepted (STOP 4) and is `snowfall.mp4` in the app since `media-v2`. Accepted before it: the tree plan (STOP 1), a combining
tool in C, the look of `review/still_15.png` (STOP 2), the movement and **more snow**, amount 1.7 (STOP 3). The user installed gcc 16.2 (WinLibs, UCRT) for it.

Since `media-v8` the app has the same frames at 7.7 Mbit/s, 28 MB, to make room for the fox and the lynx: see `docs/FOX_LOG.md`.
From `media-v5` to `media-v7` it had them at 12 Mbit/s, 42 MB, to make room for the reindeer: see `docs/REINDEER_LOG.md`, stage 3.

## Stage 3: full video (2026-12-24)

`review/final_02.mp4`: 1920x1080, 900 frames, 30 s, H.264 High 4.1, no sound, 66.6 MB. All media in the app would be 93 MB.

- Forest: `scene.py --preset tv4k`, 3840x2160, 160 samples, no tiles needed on 6 GB. Picture 344 s, depth 6 s.
  `cache/final/` is 230 MB: `picture_.exr` 78 MB, `depth_.exr` 19 MB, `scene.bin` 133 MB (made again by `prepare.py`).
- Frames: `snowfall_real.exe <scene.bin> 1920 30 1.7 blender/snowfall/out/final`, 129 s on the CPU.
- 20 flakes followed: 0.56-0.88 m/s, none jumps inside the picture, loop error 0.000 px. Seam before encoding 1.776,
  neighbours 1.76-1.78. Brightness steady within 0.06 of 255.
- Encoding: as in `tools/render/README.md`, but `-preset slow -b:v 18M -maxrate 22M -bufsize 36M -g 900 -keyint_min 900
  -sc_threshold 0`. At 10 Mbit/s the far forest turns mushy, 28 is hardly better than 18.
- `final_01.mp4` is rejected: a keyframe every 2 s made a small pulse (2.4 against 1.8). Now the only keyframe is at the
  start, so the seam still has one such step (2.3) every 30 s. The app can then only resume from the start of the video.

## Stage 2: 10 s preview (2026-12-24)

`preview_02.mp4` (amount 1), `preview_02_less.mp4` (0.55) and `preview_02_more.mp4` (1.7): 1280x720, 300 frames, H.264, CRF 14.
All use the forest of `still_15`. Drawing 300 frames takes 14-36 s on the CPU.

- 20 flakes followed: 0.64-0.91 m/s, none jumps inside the picture, loop error 0.000 px.
- Loop seam: the step from last to first frame is 1.194 of 255, its neighbours 1.17-1.19. Before the change below, the
  brightness of the whole picture stayed within 0.04 of 255.
- `preview_01*` is rejected: the smallest flakes were drawn so sharp that they twinkled as they slid from pixel to pixel.
  `edge` in `snowfall_real.c` went from .42 to .62 pixels. The change between frames in the far forest fell from about
  2.36 (encoded file) to 1.84 (frames before encoding).

## Stage 1: stills (2026-12-24)

Run `trees.py N1` and `trees.py N2` (once, about 6 s each), `scene.py --preset still` (about 1 minute),
`prepare.py --preset still` (CPU), then `snowfall_real.exe` (0.2 s a frame at 1280x720). The build command is at the top of
`tools/render/snowfall_real.c`. Amount 0 gives the picture without snowfall.

### After STOP 2: more realism

`still_08` was not accepted yet: the user asked for more realism and added 8 reference photos. Agreed: compare the ground
first (user picks), then nearest trees, bluer snow with more contrast, a less tidy clearing. Flakes in the sky are now a
little lighter than the sky (accepted idea; see `still_09_sky_flakes`).

- The photos show: snow in thick pads on top of branches, needles below nearly black, dark branch tips sticking out, wide
  calm ground with fine grain and a few dry stalks, blue shade. Our trees are covered too evenly.
- `compare_09_ground.png`, from `scene.py --compare-ground` (80 s): A bumps only, B `snow_02` as real shape (7.5 cm; old,
  crusted snow), C `snow_010a` (2.8 cm; even, like orange peel), D half of both with the material of `Snow.blend`.
- The user chose ground D, and more dark needles on near and middle trees.

`still_12.png` (compare with `compare_12.png`, `still_08` on the left) waits for the user's answer at STOP 2:

- New trees N3-N5: snow lifted one radius, 47.5 % cover, loose pieces under 700 points removed, less droop. Needle colours
  multiplied by (.36, .42, .46).
- Ground D as real shape up to 22 m, wide drifts instead of ten mounds, dry stalks. Coarser ground is tucked under the
  finer one, which removed the line at 12 m.
- Light on the snow multiplied by (.84, .97, 1.16). Far flakes in front of the sky up to 60 % fainter.
- Black and pale dots in the needles, in every still up to `still_11`: Blender's mist layer is random among see-through
  needles, and the haze used it. The haze now uses the depth map. More see-through layers (32 to 160) did not help.
  `parts.py` shows the layers, for finding such faults.

Scores of `still_12`: trees 5, one model hidden 4, soft snow 4, ground 4, haze 4, light 5, flakes 4, hidden by trees 4, clean dark
areas 4, mood 5. Weak: the ground has a slightly wind-blown pattern near the camera; the nearest left tree is quite dark
against the others; some small far flakes in the sky can still remind of stars in a still picture.

The user's answer to `still_12`: better, but the nearest trees still do not look realistic. Faults seen at full size: round
cushions of snow, thin crowns with a bare trunk showing, flat black needles.

`still_15.png` (compare with `compare_15.png`, `still_12` on the left) waits for the user's answer at STOP 2:

- New trees N6 and N7 (`TWIGS` in `trees.py`): finer snow that follows the twigs and grows into pads only in places, 52 %
  cover, loose pieces under 900 points removed, branches of more uneven length.
- Each N6 and N7 near the camera is planted twice, turned by 2 radians, so the crown is dense. It costs no more memory.
- Needles lighter (.55, .62, .66) with an uneven dusting of frost.
- Haze uses the middle value of 3 x 3 depth points, against pale dots between twigs.
- Rejected: `still_13_near`, 57 % cover and strong droop (a closed white column); `still_14`, 47.5 % cover (too dark, loose
  round lumps).
- The picture takes 54 s at 2560x1440, 48 samples.

Scores: near trees 4, the others as in `still_12`. Weak: a few round lumps of snow and a few holes in the pads remain when
zoomed in; the snow surface on the trees is smooth, without fine grain.

What worked:

- Near trees N1 and N2: longer droop, thicker snow (radius 66-72 mm), 74 % of the open branches covered.
- Landscape rendered at twice the size and averaged down. Straight at 1280 the needles looked like black dots.
- Haze from the distance (clear to 14 m, 37 % left after 62 m more), and the sky added in `prepare.py`, both without the GPU.
- One very wide light from the brighter side of the sky (60 degrees wide): it shapes the drifts without shadow edges.
- Flakes: radius 8.5-22 mm, 0.6 for each cubic metre near and 3.2 from 20 m on, 0.5-1 m/s. 389,000 flakes.
- Far flakes fall less than the height of the picture in one loop, so equal flakes follow each other at the distance fallen.
- 20 flakes followed through a 30 s loop (with the smaller flakes of `still_03`): none wraps inside the picture, loop
  error 0.000 px. To be repeated in stage 2.

Tried and rejected:

- `still_01`: far too light, like a pale morning, and an empty ground.
- `still_03`: flakes of 3-9 mm in the colour of the trees could not be seen. Pale outline around trees, because the haze
  counted the open sky in edge pixels as 400 m away.
- `still_05`, `still_06`: flakes at 74-80 % of the sky's light look like dust. Now 88.5 %.
- `still_07`: the sky was greyish next to the old video.

Scores of `still_08`: trees 4, one model hidden 4, soft snow 4, ground 4, haze 4, light 4, flakes look like snow 3 against the
sky and 4 elsewhere, hidden by trees 4, clean dark areas 4, mood 5.
Weak: hardly any snowfall is seen in the sky, because flakes must be darker than it; the snow of the nearest left tree is a
little smooth and lumpy; the snow is greyer than the sky; the drifts in the middle are a little alike.

Not tested: GPU memory and time at 3840x2160.

## Stage 0: assets (2026-12-24)

- Shared copies made by the user in `blender/shared/assets/`: `spruce_tall`, `Snow`, `snow_02`, `snow_010a`, `spruces`.
- No reference photos.
- The textures are packed in the tree files. Blender's "Unable to pack file" messages are harmless.
- T3 and T6 have the thin bought snow and much visible green, so they are not used here.
- In "don't ask" mode only the commands listed in the settings work, one at a time and with plain `nvidia-smi`.
