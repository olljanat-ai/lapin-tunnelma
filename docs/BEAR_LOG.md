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
WildMesh 3D, 13,600 triangles, CC BY-NC: credit, **no commercial use**, like the hare. This is from a web search: check the licence on the page
when downloading. Do not take "Realistic Bear 3D Model 2.0 (Demo)": its text says personal use only.

It goes in `blender/forest_bear/assets/bear/`, which Git ignores. Then:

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

## Asset pack

Not started: the Gradle files, `tools/fetch-media.sh`, `tools/win/media.ps1` and the workflows need the user's approval to change. The plan:

- A module `media` with all videos, delivered at install time, so the app stays offline. The app opens them by name with `getAssets()`.
- An APK has no asset packs, so the debug build takes the same folder as its own assets.
- Test the release bundle on an emulator in GitHub Actions, then in Google Play's internal test before any release.
