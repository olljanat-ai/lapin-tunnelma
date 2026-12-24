# Assets

The common list of downloaded and bought assets, for every scene. The files are not in git: `blender/.gitignore`
keeps out every `assets/`, `cache/`, `out/` and `review/` folder and every `.blend` file.

- Look here before saying that something is missing.
- Add what you learn about an asset to its row or its notes.
- Never change the originals, and never commit paid or royalty-free files. Credits go in `docs/CREDITS.md`.

Paths are under `blender/`.

| Asset | Folder | Used by | Licence | Facts |
|---|---|---|---|---|
| Spruce winter tree covered with snow (22.8 m), 3D Shaker | `aurora_lake/assets/spruce_tall/` | aurora_lake | Paid, royalty free | See notes |
| North Atlantic Winter Pack, Realistic, Cor-sys | `aurora_lake/assets/cabin/` | aurora_lake | Own licence: renders allowed, sharing files is not | See notes |
| Ice 003, ambientCG | `aurora_lake/assets/ice_003/` | aurora_lake | CC0 | 4096 px. Plates repeat clearly: fine detail only |
| Snow 02, Poly Haven | `aurora_lake/assets/snow_02/`, `campfire/assets/snow_02/` (4K), `assets/textures/` (2K) | all | CC0 | |
| Snow010A, ambientCG | `aurora_lake/assets/snow_010a/`, `campfire/assets/snow_010a/` | campfire | CC0 | 2K |
| [Snow](https://blendswap.com/blend/33826) (generator and material), wolfstudio | `aurora_lake/assets/Snow/Snow.blend` | aurora_lake (tests) | CC0 | See notes |
| Photoscanned Rock 01-03, Joshua Whitney | `campfire/assets/` | campfire, aurora_lake | CC0 | 10,543-29,908 faces, 3072 px. Open underneath: sink them in |
| Wood Log, Nik Kottmann | `campfire/assets/` | campfire | CC0 | 10,000 faces, 2048 px |
| Burnt Log 01 | `campfire/assets/` | not used | | 4,274 faces, 2048 px |
| Campfire, Dennis Hafemann | `campfire/assets/campfire_hafemann.blend` | campfire | BlenderKit Royalty Free | See `CAMPFIRE_LOG.md` |
| Campfire 03 Loop VDB, CGHEVEN | `campfire/assets/fire_vdb/` | campfire | CC0 | 200 files. See `CAMPFIRE_LOG.md` |
| fir_sapling_medium, namaqualand_stones_01, pine_bark, Poly Haven | `assets/` | fire, campfire | CC0 | Fir textures 1K, others 2K |

## Spruce, 3D Shaker

- One file with two objects: `Spruce_winter_(22.5m)` with snow, 3,689,944 triangles, and `Spruce_(22.5m)` without
  snow, 1,828,602 triangles. Both are 22.6 m high and 8.2 x 7.9 m wide.
- The mesh is in centimetres and the object has a scale of 0.01: keep the object's scale when copying the mesh.
- Snow is real geometry with its own two materials (1.59 million faces), so it can be separated from the tree.
- All materials work in Blender 5.3.1. Needles are cards with 1200 x 540 textures; bark is up to 4096 px and
  1500 x 6266; snow is 1024 px.
- In the snow-free object some faces point to a material slot that does not exist. Blender uses the last slot.

## Snow, generator and material

- Geometry Nodes group `Snow` with inputs Target (a collection), Seed, Height and Coverage. No scripts, no textures.
  All nodes work in Blender 5.3.1.
- It drops points straight down from above and keeps the first hit, so branches under other branches stay bare.
  Voxel size follows Height: a whole spruce is 3.2-3.8 million faces and takes 2-3 s.
- On thin branches it makes round balls. Suited better to large surfaces, such as the ground, stones or a roof (not tried).
- The material `Snow` is procedural, neutral white, and sized for meshes in metres.

## Cabin, North Atlantic Winter Pack

- `GLB/Mid/SM_Cabin_Assembled_Realistic_Mid.glb`: 18,684 triangles, 2048 px textures. Metres. All materials work.
- Logs, porch and door 4.9 x 7.2 m, 4.4 m high with the roof. The snowdrift reaches 7.1 x 8.4 m.
- Open inside, with real glass. Only one small window on each long side, and none on the gable ends.
- The roof snow is a smooth slab with straight edges, and the drift has a visible angular outline.
