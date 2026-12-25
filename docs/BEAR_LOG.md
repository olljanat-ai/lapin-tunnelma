# Bear log

A brown bear that seldom visits the snowfall scene: `snowfall_bear.mp4`, made in `blender/forest_bear`. Made like the hare
(`docs/HARE_LOG.md`) and the reindeer (`docs/REINDEER_LOG.md`), with the same stops: the user accepts each stage before the next one.

## Decided by the user (2026-12-25)

- The bear is added, although bears sleep in the middle of the winter.
- **At most one visit in 30 minutes.** It has no timer of its own: it is one of the visitors, and is left out of the draw for 30 minutes after a visit.
- The model is WildMesh 3D's bear, not one of our own and not a bought one.
- Google Play's asset packs, if the videos do not fit otherwise. They do not: 154 MB now, about 197 MB with the bear at 12 Mbit/s, limit 190.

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

## Credits

`docs/CREDITS.md` and the store texts list only what is in the current app, so these are added in stage 4, together with the video. Until then the
bear is in `docs/ASSETS.md`. The download window does not show the version of the licence: check that it is 4.0, as for the hare.

`docs/CREDITS.md`, after the hare:

```markdown
## Bear in the snowfall (`snowfall_bear`, made in `blender/forest_bear`)

Uses the snowfall assets above, and this model.

| Asset | Author | License |
|---|---|---|
| [BEAR - Realistic 3D Model (DEMO FREE)](https://sketchfab.com/3d-models/bear-realistic-3d-model-demo-free-8ba2b39b31474ddd96d95d47119250b1) (bear). Changed: fur, colour, shape, movement | WildMesh 3D | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) |

**The bear video is not covered by this project's MIT license, and may not be used commercially, because of the bear.** The app
works without it.
```

`docs/STORE.md`, after the line about the hare, and the bear also under "Before release", where the hare is:

- Finnish: `Karhun 3D-malli: ”BEAR - Realistic 3D Model (DEMO FREE)”, WildMesh 3D, CC BY-NC 4.0, muokattu.`
- English: `Bear 3D model: "BEAR - Realistic 3D Model (DEMO FREE)" by WildMesh 3D, CC BY-NC 4.0, changed.`

Correct "Changed" if something else was changed in the end.

## Asset pack

Prepared but not applied: `docs/ASSET_PACK.md` has the whole change, the tests and how the 30 minutes work.
