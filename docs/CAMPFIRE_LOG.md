# Campfire log

Realistic campfire in `blender/campfire`, meant to replace the `fire_far` video.

**Published:** `media-v6` replaced the preview with the 1920x1080 campfire. See [the encoded loop review](SCENE_REVIEW.md).

**Earlier preview:** `review/preview_05.mp4`, the 30 s loop at 1280x720, was in the app as `fire_far.mp4` (`media-v4`). The user: much
better, but the fire moves too fast and the light changes too fast. The next render is the final one, in 4K on a rented machine
(`CLOUD_RENDER.md`), without a new preview. Changed for it:

- `flames_slow`: the same command as `flames_30s` with `--speed 0.6` (time scale of the simulation, and slower fuel). In
  `preview_05` flames rose 2.1-2.3 m/s (`check_speed.py`).
- `calm_light` in `scene.py`: the lamps follow the average of about half a second (`CALM`). Sparks rise at 0.6 of their speed.

`review/preview_01.mp4` looked artificial and was not accepted. Accepted by the user so far: the asset plan (STOP 1) and the look of
`still_14.png`, `still_15.png` and `still_16.png` (STOP 2). The user does not need close-up pictures any more.
Snow 005 could not be downloaded; the user chose `snow_02` and `Snow010A` instead.
Previews 01-04 are one loop of the old fire: 201 frames, 6.7 s.

## Fix: snow and wood (from 2026-12-24)

Follows `CAMPFIRE_FIX_PROMPT.md` with the user's limits: **keep the camera and framing as they are**, and work only on the snow
and the wood. So there is no `place.py`, no new forest and no snowfall camera. **STOP A: the user accepted the snow and the woodpile of
`review/fix_11.png`.** There are no reference photos yet. The user asked for a video preview before the wood in the fire is
changed: `review/preview_04.mp4`. The wood in the fire and the flames are still the old ones.

After `preview_04` the user said to go on with the wood. **STOP B2: the user accepted the ten pieces of `review/wood_04.png`**
(commit a1f1b46).

The user's answer to `fix_16`: much better, but too polished; the real world is raw, unexpected and full of mistakes.
To `fix_18`: "better but go further". **STOP C: the user accepted `review/fix_27.png`** (`fix_28.png` is another moment of it).
**After `review/motion_01.mp4` the user said "do it"**, so the 30 s loop is being made:

- `flames.py --res 144 --frames 960 --loop 900 --heat 1.9 --burn 0.75 --swirl 0.55 --fuel 0.9 --name flames_30s`: the fuel
  pulses a whole number of times in 900 frames. 30 frames to settle, 900 for the loop, 30 to blend.
- `scene.py --fire flames_30s --loop 900` blends the end into the beginning in the flame data and gives the sparks the same
  cycle. It waits for frames that are not simulated yet, so both can run at once; frames 1-30 need the end, so they go last:
  `--preset mobile --samples 24 --frames 31-900 1-30 --out blender/campfire/out/preview_05`. If it stops, run it again:
  finished frames are skipped.
- **The user asked to publish this preview when it is ready** (24.12.2026), to try it on the TV before the final render:
  check it, encode with the settings in `tools/render/README.md`, copy over `fire_far.mp4`, publish the next media version
  (`media-v4`, if still free), commit and push. The rest of the media is 152 MiB, and the limit is 190.
- Result: simulation 6,932 s and 9.6 GB (keep it for the final render). Preview 11.5 s a frame, about 15 s beside the simulation.
  900 frames, none missing. Last to first 0.01256; ordinary steps average 0.01111, largest 0.01504. Brightness 0.128-0.176. The loop
  point and the blended frames look natural in a sheet of still frames. 19.2 MB at the 5 Mbit/s limit.
- Before the final render: compare softer grain and stronger compression for file size.

`motion_01.mp4` is frames 28-60 of `flames_01` at 1280x720 and 24 samples, played six
times, with a jump at each repeat. 12-18 s a frame. The grain makes it 7.7 Mbit/s at CRF 19, against 1.6 for `preview_04`.
Several sessions share the graphics card: `blender/tools/wait_gpu.py` waits until it is free.

- `flames.py`: new simulation around the real logs, fuel only from charred places and the coal bed. `flames_01` (`--res 144
  --frames 60 --heat 1.9 --burn 0.75 --swirl 0.55 --fuel 0.9`): 414 s on the CPU while the GPU was rendering, 328 MB.
  `flames_t1` is a test at 96. Render with `scene.py --fire flames_01`; frames 30-60 are settled. It does not loop yet.
- Flame colours are set by hand, almost without blue: blackbody colours turned salmon pink against the blue snow (`fix_20`-`22`).
  Light and flames far too strong in `fix_19`.
- Snowy spruces N6, T2, T4, Y1, Y2 instead of the firs. The scene now takes about 52 s to build.
- Two pieces have rolled off the woodpile (10 and 11 in `firewood.py`), and boot prints lead from the camera to the fire.

In `fix_18`: snow trodden in three places (`STOOD`), dirt and blown ash on it, kicked lumps,
litter (`make_litter`: splinters, bark, charcoal, twigs, a stick for poking the fire), and `like_a_camera`: glow, darker
corners and grain, added to every whole picture after rendering, but not with `--part`.
Rejected: `fix_17` (edges of overlapping prints added up to spikes; the stick looked like a spear).

- `pile.py` drops the pieces one at a time in a physics simulation (30 s) and writes `pile.json`, which `scene.py` reads.
  Order: `firewood.py`, `pile.py`, `scene.py`. Pieces enlarged evenly by 1.15. Each is a compound of convex parts.
- Rejected: all pieces falling at once (they overlapped and were thrown away); a fresh split piece in the middle of the flames
  (`fix_13`); strong glow on the wood (`fix_12`, like lava).
- Coals: some dark, in whole patches. Pale bark flakes are now scorched (`wood_05`). `Wood Log` and Hafemann's logs are not
  used any more, only his coals.
- `--light bare` hides the flames, for judging the wood.

- `firewood.py` makes them in 23 s, with the pictures (`--only 2 5 8` for a few). Saved to `cache/firewood.blend`, about 816,000
  faces together. Each is remeshed at 1.3 mm, and its colours are stored in the points, so there are no textures.
- "Burn wood" has no height map: its shape is worked out from the normal map, whose green channel is upside down.
- Points also store `wood_char` and `wood_crack`, for the glow in the cracks. No glow is made yet.
- Rejected: `wood_01` (far too much ash, like rock), `wood_02` (charcoal wet and lumpy, like tar), `wood_03` (too many bark
  curls, like cardboard).

- `out/preview_04`: `--preset mobile --samples 24`, 201 frames, about 8 s a frame instead of 19. Last to first 0.0013; ordinary
  steps 0.0019 on average and 0.0034 at most; noise in the corners 0.0008 at most.

- `fix_01`: new ground. Points 6 mm apart up to the camera (they were about 30 mm there), calm drifts, photo relief strong only
  in a few places, two turned copies against repetition, uneven melted edge. No snow on the stones.
- `fix_02`: thinner snow by the fire (it hid the stones), paler firelight, fewer crystals, footprints.
- `fix_03`-`fix_05`: tests. Rejected: the foreground sloped away from the fire, so grazing light made dark blotches.
- `fix_06`-`fix_08`: foreground rises towards the camera, finer grain, aperture f/8 instead of f/2.8.
- `fix_09`: flatter drift in front. The user: the two logs on the right look unrealistic.
- `fix_10`, `fix_11`: the logs replaced with the scanned `wood_pile`, sunk in, with thin snow; turned in `fix_11`.
- `--light fire side night` makes the test pictures from one scene build, `--part` renders only a part.

## Machine

Blender 5.3.1, RTX 4050 Laptop with 6 GB, OptiX works through `tools/win/blender.ps1`.
`tools/cloud/modal_render.py` does not exist yet; it is needed for the comparison in stage 3.

## Stage 2: short video (2026-12-24)

- Eevee crashes Blender 5.3.1 as soon as it starts to render this scene, so `draft` is Cycles with 12 samples:
  2 s a frame. `mobile` takes 19 s a frame, about 63 minutes for the loop.
- `out/draft_01`, checked with `check_frames.py`: nothing missing; last to first 0.0039, ordinary steps 0.0029 on
  average and 0.0070 at most; noise in the dark corners far below one brightness level.
- The files hold only 3.35 s of fire, so the flames look almost the same again after 100 frames, although the loop
  closes exactly only after 201. The new simulation in stage 3 must fix this.
- `out/preview_01`: the `mobile` render, complete. Last to first 0.0024; ordinary steps 0.0021 on average and
  0.0041 at most; noise in the dark corners 0.0005 at most.
- `review/preview_01.mp4` was encoded with Blender (`blender/tools/encode.py`), before ffmpeg was installed.
  `review/preview_03.mp4` has the same frames encoded with ffmpeg and the settings of the app's other videos.
  Both are 1280x720, 201 frames, 30 fps, 1.4 MB.
- This ffmpeg labels PNG input as sRGB even with `-color_trc bt709` (`preview_02.mp4`). In stage 4, add
  `,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709` to the end of `-vf`.

## Stage 1: stills (2026-12-24)

Current look: `review/still_14.png` (frame 95), `still_15.png` (20), `still_16.png` (150), `still_14_close.png`.
Render them again with `scene.py --preset still --frames 95 20 150 --review --close`.
The scene builds in about 15 s, and a `still` frame takes about 26 s. Frame lists use spaces, not commas.

What worked:

- Two copies of the fire, half a loop apart and turned differently: fuller, and hides the repetition.
- `Standard` view transform. AgX gave the flames pink edges and a white core.
- Volume space `WORLD`, so that the strength does not depend on the scale of the file.
- Hidden lamps that follow the flames of each frame, with a softened falloff, in front of and above the logs.
- Snow: height maps of both textures as real shape on an 8 mm mesh, relief 36 and 22 mm, tiles 2.3 and 2.0 m.

Tried and rejected:

- Snow from noise bumps only: the denoiser smeared it into brown sand. The mesh was also too coarse near the camera.
- Snow relief of 60 and 35 mm (`still_13`): looks like a trampled field.
- Glow in all the cracks of the charcoal (`still_03`): looks like lava.
- Burnt Log 01: it hovered behind the pile and could not be seen, so it is not used.

## Stage 0: assets (2026-12-24)

Scripts: `inspect_assets.py` (numbers) and `preview_assets.py` (pictures in `out/assets/`).

Fire, CGHEVEN Campfire 03 Loop:

- 200 files, 000-199, none missing, 294 MB in total. Voxel size 12 units, flames about 66 x 70 x 80-110 voxels.
- Grid `flames`: 0 to 1.4-2.5, median about 0.13, 99th percentile 0.77-1.06. Drive the fire from this.
- Grid `density`: a flat 0.000998 almost everywhere, so it is useless as smoke. There is no temperature grid.
- Simulated at 60 steps a second. At 30 fps, every second file gives natural speed: 100 frames, 3.33 s.
  Playing every file gives half speed.
- One step is missing at the loop point (199 to 0): the change there is 0.352, against about 0.19 for a normal
  step. It needs a small volume blend.
- Because the full loop has 201 steps, taking every second one passes through all of them in **201 frames
  (6.7 s)** at natural speed. `scene.py` does this; only the missing step is a blend.

Hafemann campfire (`campfire_hafemann.blend`, 58 MB, 14 packed 4096 px textures):

- `Logs`: 62,632 faces, 8 real pieces, 0.48 m wide, 0.31 m high. Good charred shapes. The built-in glow is
  pink, even and cut at a fixed height, so it must be replaced.
- `Stones`: 8,960 faces, 14 separate blocks of 19-23 cm. They form a tight, tidy wall.
- `Ground Pieces`: 23,604 faces, 190 coals. `Ground`: 337 faces.
- Simulation for stage 3: domain 1 x 1 x 4 m, resolution 64, noise x2, frames 1-250. The bake is not included.

Added by the user later: three Photoscanned Rocks (10,543-29,908 faces, 3072 px), Wood Log (10,000 faces,
2048 px) and Burnt Log 01 (4,274 faces, 2048 px). The rocks are open underneath, so they must be sunk in.

Already on disk from Poly Haven (CC0), in `blender/assets`: `snow_02`, `pine_bark`, `namaqualand_stones_01`
and `fir_sapling_medium`.
