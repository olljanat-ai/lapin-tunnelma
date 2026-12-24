# Stars log

Realistic landscape in `blender/stars`, for the new scene `stars` (Tähtitaivas). Follows `docs/SCENE_PLAN.md`.

**Now:** `review/preview_01.mp4` waits for the user's answer at STOP 3. Accepted: the look of `review/still_06.png` (STOP 2); the tykky trees as a starting
point, arched ones among them, and fells shaped in code without the elevation model (STOP 1).

## Stage 2: 10 s preview (started 2026-12-24)

`prepare.py` saves the accepted scene in parts (`cache/still/scene.bin`), and `tools/render/stars.c` adds twinkling, crystals
and mist: 300 frames in 3 s on the CPU. `review/preview_01.mp4` (1280x720, CRF 14, one keyframe) waits at STOP 3.

- Without movement the program gives the accepted still: 52.3 dB against `still_06`; the rest is the noise against bands.
- `check_video.py`: no missing frames. Whole picture: step 0.0020 of 255 on average, 0.0035 at most, last to first 0.0007.
  Brightness steady within 0.01.
- Twinkling: light near a star changes 9 % in the loop below 8 degrees, 5 % at 8-16, 2 % above 25.
- Mist: two layers that drift 8 m/s and take turns. At 3 m/s with patches of 700 m nothing could be seen to move. In a
  30 s loop the layers change places three times more slowly than in the preview.
- Crystals: 90 places, each seen for about a second.
- Stars survive the app's encoding settings (`out/zoom/video_03_encoded.png`: original, preview, app settings). Faint
  colours fade a little.

## Stage 1: stills (2026-12-24)

Run `sky.py extract` (once), `trees.py build` (25 s), `scene.py --preset still` (1 minute, 23 s of it the picture) and
`compose.py --number NN`. Everything fits in 6 GB at 2560x1440 with 5,581 trees on the slope. 3840x2160 is not tested.

- Sky: the brightest stars are found in the map and their light turned into magnitudes with 13 known stars. 4,223 found.
  Stars to magnitude 6 are drawn, dimmed near the horizon by the air. The Milky Way is the map without its stars, blurred.
- Moonlight and sky light are saved separately, so `compose.py` sets their strength and colour without a new render.
- Moon behind the camera to the left, 24 degrees high, 2.5 degrees wide.
- The slope falls evenly from the hilltop. In `still_03` it was rounded and hid the trees behind it.
- No trees in front of Sirius (`-.46 < x / y < -.30`).
- `out/zoom/NN_bands.png` shows the finished sky with much more contrast. No bands in `still_06`.

Rejected: `still_01` (sky pale and grey, stars weak), `still_03` (arched tree in front of a straight one looked like a
cactus, flat fells, forest like cloud shadows), `still_04` (fells like even domes, flat light, blobby arched tree),
`still_05` (fells too rugged, snow in front like blurred wool because the squares of the ground were too long).

Scores of `still_06`. Common: like a photo 4, no copies noticed 4, touches the ground 4, light 4, clean dark areas 5, calm
composition 5. Scene: Orion 5, stars like points and not crowded 4, tykky trees 4, moonlight 4, distance and silence 5.
Encoding and twinkling: not tested yet. Weak: the trees in the middle are alike in shape and stand upright; faint streaks in
the forest of the valley; many faint stars look equally bright at 1280x720.

## Stage 0: assets (2026-12-24)

Pictures: `blender/stars/out/assets/`. Commands are run one at a time: joined commands are refused.

### Star map

`check_map.py` (CPU). The map is 16384 x 8192, right ascension 0 in the middle and growing to the left, north up.

- Five stars of Orion are within one map point of their J2000 coordinates. The three other ways to turn the map give nothing.
- Seen from 67.5 N, 15 January at 22.00 Finnish time, looking south: Betelgeuse 29.6 degrees high, belt 21, Rigel 14,
  Saiph 13. Orion is upright and not mirrored. Sirius is low on the left, at about 6 degrees.
- Orion's head is at about 32 degrees. The lens of snowfall (.62) ends at about 31, so the test uses .50 (90 degrees wide).
- The brightest stars are cut off at 1.0 and grow wider instead (Rigel 28 points, Saiph 7): brightness must be taken from the
  sum over the star, not from its peak. Colours survive: Betelgeuse orange, Rigel blue.
- Faint stars cover the whole sky like noise: only the brightest are to be drawn, as points. The rest is used smoothed, for
  the Milky Way.

### Tykky trees

`trees.py build` (15 s for three), `trees.py lineup NN` (20 s). Branches of `aurora_lake/trees.py`, new snow.

- `tykky_01`: rejected. Branches too short: thin pillars that look like popcorn.
- `tykky_02`: longer branches (.58-1.05), thinner snow (.21-.31), sheltered places bare, K2 arched over by 100 degrees.
  Reads as tykky. Weak: lumps a little round and even in size, most of all on K2; the surface lacks fine frost close up.
- 1.8 to 2.2 million triangles a tree.

GPU memory, estimated from the aurora scene's 0.13 GB for each million triangles, not measured: six trees 1.6 GB. Snow
textures and 4K buffers come on top, and it should fit in 6 GB.
