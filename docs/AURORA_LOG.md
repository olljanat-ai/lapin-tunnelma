# Aurora lake log

Realistic landscape in `blender/aurora_lake`, meant to replace the `aurora_lake` video.

**Finished: the user accepted `review/final_01.mp4` for the app (STOP 4, 2026-12-24).** It is in `res/raw` as
`aurora_lake.mp4`, with the old sound. Publishing it follows `docs/MEDIA.md`. Accepted by the user so far: the movement of `review/preview_02.mp4` (STOP 3),
the assets (STOP 1), snow variants M and L with the material of `Snow.blend`, two larger windows on the cabin's
doorless end, turned to the lake, and the look of `review/still_07.png` (STOP 2).

The user decided that the video is made without `gcc`: `combine.py` (Python, inside Blender) replaces the planned
`tools/render/aurora_lake.c`.

## More natural colours and sky (2026-12-26)

**In the app since `media-v10` (version 0.4), published at the user's request. Not yet watched on a TV.** Only `combine.py` changed, so the landscape in `cache/final/` was used as it is.

- `combine.py --preset tv --video final_02 --seconds 30 --workers 8`: 900 frames at 1920x1080 in 22 minutes, CPU only, 1.6 GB of memory for each copy.
- `final_02`: no missing frames. Brightness 0.201 to 0.260. Last to first 0.00076; ordinary steps 0.00080 on average, 0.00095 at most.
  The app's encoding settings: 2.2 Mbit/s, about 8 MB. Still: `review/still_10.png`.

- Snow: a cool white with a little green (`TINT`, `NEUTRAL`). Before, snow, trees and ice were all the same green.
- Lower edge of the aurora: softer, most where a fold is weak, no pink line, and wide faint light below it, so that the dark sky looks less like a mountain.
- Stars: few bright and many faint ones, slightly different colours, fewer near the horizon. They are now as bright in 4K as in Full HD.
- Checked on a cloud machine with the real sky and a stand-in landscape made from the app's video: the loop closes (last to first 0.00016,
  ordinary steps 0.00011-0.00030, sky only). The real landscape and the reflection in the ice were checked later, in `final_02`.
- Rejected: softness that follows single rays (dark spikes like a skyline); much light below the aurora (washed-out sky).
- The 150 frames in `out/final_4k` have the old look: use a new name for the next 4K video.
- Next: watch it on the TV, above all for pulsing.

## 4K test clip (2026-12-25)

Waits for the user's comparison on the TV. `review/clip_4k_h265.mp4`, `clip_4k_h264.mp4` and `clip_fullhd.mp4` (cut from the app's video): the same first
5 seconds. `review/clip_compare.png`: Full HD enlarged on the left, 4K on the right.

- `combine.py --preset tv4k --video final_4k --seconds 30 --limit 18 --workers 8`: the first 150 frames of the real video. Without `--limit` it continues.
- One copy: 30 s a frame, 4.2 GB of memory at most. Eight copies: 63 s a frame each, 8.1 s together (144 frames in 1,162 s). All 900: 2 h 1 min, the
  750 that are missing: 1 h 41 min. CPU only.
- CRF 19: H.265 4.3 Mbit/s, about 16 MB for 30 s. H.264 8.3 Mbit/s, about 31 MB.
- The 4K landscape is sharper: twigs, logs, cracks in the ice. The stars are fainter than in Full HD, because `draw_stars` dims every star wider than
  0.75 pixels, and in 4K all are. Correct this before the full render, and draw all 900 frames again.
- Not tested: the app with a 4K video, and TVs that cannot play it.

## Stage 3: full video (2026-12-24)

- `scene.py --preset tv4k`: view A 225 s, view B 130 s, 160 samples; fits in 6 GB. `cache/final/` is 390 MB and not in
  git: back it up.
- `combine.py --preset tv --video final_01 --seconds 30 --workers 6`: 900 frames at 1920x1080 from the 4K landscape
  scaled down, 27 minutes, CPU only.
- Black triangles on the shoreline left of the cabin (`compare_fhd`, `compare_4k`): `grid()` dropped squares with one
  corner deep below the ice. Fixed; the good stills are `compare_fhd_2` and `compare_4k_2`.
- `final_01`: no missing frames. Brightness 0.180 to 0.223. Last to first 0.00074; ordinary steps 0.00078 on average,
  0.00090 at most. The app's encoding settings: 2.1 Mbit/s, about 8 MB, 49.6 dB against the original frames.
- Weak: the aurora is fainter in roughly the second half, and the ice then reflects little.

## Stage 2: short video (2026-12-24)

`combine.py --video preview_02 --seconds 10 --workers 6`, 300 frames at 1280x720 from the landscape in `cache/still/`.

- 2.1 s a frame with one copy; six copies together 0.86 s a frame, 4.3 minutes. `--workers` starts the copies itself:
  separate commands in one message ran one after another (11 minutes).
- The rewritten `combine.py` gives the accepted still again: 49.8 dB between `still_07` and `still_08`.
- In a video shorter than 30 s the waves sway instead of travelling, so the highest speed stays natural.
- `preview_01`: rejected before showing. Brightness went from 0.186 to 0.294 in 10 s, and the landscape seemed to pulse.
- `preview_02`: folds fade at half the speed and the snow follows with the square root of the change. Brightness 0.202
  to 0.248. Last to first 0.00121; ordinary steps 0.00114 on average, 0.00125 at most. No missing frames. Encoded with
  the app's settings: 1.16 Mbit/s, 48.7 dB against the original frames.

## Stage 1: stills (2026-12-24)

Run `trees.py build` (once, about 5 s a tree), `scene.py --preset still` (about 40 s) and
`combine.py --number NN` (about 20 s, CPU). Aurora frame 300. In "don't ask" mode, run commands one at a time: joined
commands are refused.

What worked:

- `trees.py`: whole branches lowered 10-42 degrees, shortened, turned, copied low or removed. Eight trees, 21 million
  triangles together. The scene with about 1,950 far trees fits in the 6 GB card at 1280x720. Not tested at 4K.
- Camera 4.2 m above the ice, level, with a shifted picture. View B is then an exact mirror image.
- Each light group is cleaned of noise separately in the compositor, with one EXR for each view.
- Cabin on a point about 91 m away, 10 m behind the shoreline, sunk 0.4 m, with hidden lamps outside the windows.
- Aurora as a narrow ribbon (short rays) that comes closer to the right.

Tried and rejected:

- Aurora with long rays that fill the sky (`still_01`-`04`): the dark area below looks like hills. Raising the lower
  edge where a fold fades made it worse.
- Snow patches stretched across the view: the ice looks like open water (`still_01`).
- Shoreline close to the cabin: it hung over the ice on a dark slab (`still_03`).

Scores of `still_07`: trees 4, one model hidden 4, spacing and forest edge 4, depth 4, snow 4, aurora 4, light 4, ice 4,
cabin 4, reflections 4, dark areas 4, mood 5. Weak: the lower edge of the aurora can still remind of a hill on the
left; the snow is very green; the fell is plain; needles are speckled at 1280x720.

## Stage 0: assets (2026-12-24)

Pictures: `blender/aurora_lake/out/assets/`, made by `preview_assets.py` (parts `info`, `tree`, `tree_close`,
`cabin`, `ice`; each takes under a minute). Facts about the files are in `docs/ASSETS.md`.
Frames of the old video, for the layout: `blender/aurora_lake/out/old/`.

- Tree: good enough for the foreground after changes. Too wide for Lapland (width 36 % of the height), about 3 m of
  bare trunk, very even layers of branches, and snow that is thin and stringy when seen close.
- Cabin: good at a distance. The windows are too few and too small, and the snow edges too straight.
- Ice: the plates repeat clearly from a low angle, as expected.
- `docs/CAMPFIRE_PROMPT.md` and `docs/ASSETS.md` did not exist. ASSETS.md was created now.
- `blender/.gitignore` already covered the four folders, so no ignore rule was added.

Memory, as reported by Cycles: snowy tree 1.29 GB, snowy and bare tree together 1.53 GB, cabin 0.57 GB, ice 0.56 GB
(each with its own render buffers). About 0.13 GB for each million triangles, so a full snowy tree is about 0.5 GB,
and copies cost almost nothing.

Estimate for the whole scene (not measured):

- Eight different trees at full detail: about 4 GB before added snow. Too much with 4K buffers and light groups.
- Plan: 3-4 full trees near, the others with reduced snow and branches: about 3.5-4.5 GB in all. Use tiles at 4K.

### Snow on the tree

The user found the tree more realistic without its bought snow, and asked for variants with `snow_02` and
`snow_010a`, then with `Snow.blend`. Pictures `tree_close_snow_A` to `_N`, made by the `snow_...` parts of
`preview_assets.py`; comparison in `tree_close_snow_sheet.png` (A-I) and `tree_close_snow_sheet_2.png` (I-N). The user has not chosen yet.

- A, B: bought snow with snow_02 or 010a colour. Still thin ropes. 010a looks fresh but blue, snow_02 dirty.
- C, D, E, F: new snow grown with Geometry Nodes where branches have open air above. Round blobs, loose balls and a
  covered trunk. The marks in the snow_02 colour look like birch bark on thick snow, and mixing both colours in
  patches looks dirty. Use the textures for shape only, with a plain white colour.
- G (radius 24 mm, cover 0.4) and I (36 mm, 0.65): finer points, trunk kept clear, small loose pieces removed. Best.
  Still too smooth: the edges look like wax and the fine grain hardly shows.
- H: bought and new snow together. The two kinds do not match.
- J, K, N: the generator from `Snow.blend`, which the user added later (light, heavy, and with G's layer). Round
  balls, some seeming to float, and pillows that hide the branch shape. Rejected for trees.
- L: bought snow with the material of `Snow.blend`. Much better than the original: clean light snow, needles visible.
- M: the shape of I with the same material. Best heavy snow. Edges are still a little too round.
- New snow for only the part of the tree in view is 3.1-3.2 million faces, so a whole tree needs coarser snow.

Render times: 1600 x 960 with four trees, 48 samples, 11 s.
