# Shared list of assets

Every 3D model, texture and simulation used in any scene, in one place. **Read this before looking for,
downloading or buying anything.** `docs/CREDITS.md` is the public list of credits. This file is the
working list: where the files are, what may be done with them, and what we have learned.

The files are never in git. This list is, so it must not contain receipts, licence keys, account names
or personal paths.

## Where files go

- `blender/<scene>/assets/<name>/`: used by one scene
- `blender/shared/assets/<name>/`: used by two or more scenes
- `blender/scans/<name>/`: my own scans
- `blender/assets/`: older common folder of Poly Haven files. `fire` and `campfire` read it. Add nothing new here.

## Rules

1. Add a row as soon as an asset is taken into use. Write the real folder, and check that it exists.
2. When a second scene needs an asset, **copy** it to `blender/shared/assets/`, change its place here,
   and use the shared copy in the new scene. Do not keep a third copy.
3. Never move, rename or delete a scene's own copy while that scene is being rendered. When all its
   renders are finished, propose switching it to the shared copy, and ask before deleting anything.
4. Never change original files. A changed version is made by the scene's script and stored in the
   scene's `cache/`. If other scenes can use it, list it below as its own row.
5. Write down what you learn: real size, triangles, grid names, broken materials, texture sizes that
   fit in 6 GB, Blender version. The next session should not have to find it out again.
6. Several sessions may use this file at the same time. Read it again just before you edit, change only
   the rows you are working on, and never rewrite the whole file.
7. `blender/.gitignore` keeps out `blender/shared/assets/`, `blender/scans/` and every scene's `assets/`. Keep it so.
8. Licence "render only" means: use in videos is allowed, sharing the files is not.

## Assets

Status: `planned` = chosen, not checked on this computer. `ready` = files are in place and open.
`rejected` = tried and not good enough: say why, so that nobody tries it again.

Everything marked `ready` is on this computer and read by a scene's script. The facts were measured in Blender 5.3.1.
The Poly Haven rows marked (stills) were used on a cloud machine: fetch them with `blender/tools/get_polyhaven.py`.

| Name | What | Author, source | Licence | Folder | Used in | Status | Notes |
|---|---|---|---|---|---|---|---|
| `fire_vdb` | Looping campfire fire, VDB | [CGHEVEN](https://cgheven.com/assets/campfire-03-loop-vdb) | Own licence, render only (cgheven.com/licensing) | `blender/campfire/assets/fire_vdb/` | campfire | ready | 200 files, 294 MB. Use grid `flames`; `density` is flat and useless. More in `CAMPFIRE_LOG.md` |
| `campfire_hafemann` | Campfire: logs, embers, stones, simulation | [Dennis Hafemann](https://www.blendkit.com/asset-gallery-detail/a4cd61ad-b6eb-43fe-903d-68afa8583a6c/) | Royalty free, render only | `blender/campfire/assets/campfire_hafemann.blend` | campfire | ready | 58 MB, 14 packed 4096 px textures. Simulation is not baked. More in `CAMPFIRE_LOG.md` |
| `wood_log` | Scanned log | [Nik Kottmann](https://www.blendkit.com/asset-gallery-detail/fed6fc4e-53ec-4fb2-b15b-5e37f8a2c6a8/) | CC0 | `blender/campfire/assets/Wood Log.blend` | campfire | ready | 10,000 faces, 2048 px |
| `birch_1`, `birch_2` | "Firewood scan": two scanned birch sticks | Matvey Sheyanov: [1](https://www.blendkit.com/asset-gallery-detail/70107363-38cd-445d-a501-246d71337f2d/), [2](https://www.blendkit.com/asset-gallery-detail/c0729913-73d7-4243-a642-1140a8d82a79/) | Royalty free, render only | `blender/campfire/assets/birch_1.blend`, `birch_2.blend` | campfire (`firewood.py`) | ready | 35 cm long, 13,518 and 26,960 faces, 2048 px (not 4096). A little bluish |
| `wood_pile` | "Pile of chopped wood", scanned | [Jordi Se-Cam](https://www.blendkit.com/asset-gallery-detail/99e8d98a-31ed-4e4f-9656-9ef45ac5cc23/) | Royalty free, render only | `blender/campfire/assets/wood_pile.blend` | campfire | ready | 0.90 x 0.83 x 0.33 m with its ground disc, 12,269 faces and Multires, 2048 px. Sink the disc below the snow |
| `burn_wood` | Material "Burn wood" (charred wood) | [BumpkinCZ](https://www.blendkit.com/asset-gallery-detail/e05ec65d-0f83-4ee8-b7ba-95604d749528/) | Royalty free, render only | `blender/campfire/assets/burn_wood.blend` | campfire (`firewood.py`) | ready | 78 MB. Only a material: colour, metallic, roughness and normal, 4096 px. No height map |
| `burnt_log_01` | Scanned burnt log | Not recorded | Not recorded: find out before use | `blender/campfire/assets/Burnt Log 01.blend` | | rejected | 4,274 faces, 2048 px. Hovered behind the pile and could not be seen |
| `rock_01`-`rock_03` | Scanned rocks | Joshua Whitney: [01](https://www.blendkit.com/asset-gallery-detail/5eabc804-de1f-4992-9a23-aabe70d40da8/), [02](https://www.blendkit.com/asset-gallery-detail/573c0744-1a69-47b1-887b-0c1bab07ab34/), [03](https://www.blendkit.com/asset-gallery-detail/3b50e1e8-ed1b-402d-a2e9-84008f975990/) | CC0 | `blender/campfire/assets/Photoscanned Rock 0N.blend` | campfire, aurora_lake | ready | 10,543-29,908 faces, 3072 px. Open underneath: sink them in. aurora_lake reads the campfire's files. To do: rule 2 |
| `snow_02` | Snow texture, 2 m wide | [Rob Tuytel, Poly Haven](https://polyhaven.com/a/snow_02) | CC0 | `blender/campfire/assets/snow_02/`, `blender/aurora_lake/assets/snow_02/` (4K), `blender/assets/textures/` (2K), shared copy `blender/shared/assets/snow_02/` (4K) | campfire, aurora_lake, fire, snowfall | ready | New scenes use the shared copy. To do: rule 3 for the others |
| `snow_010a` | Snow texture | [ambientCG](https://ambientcg.com/a/Snow010A) | CC0 | `blender/campfire/assets/snow_010a/`, `blender/aurora_lake/assets/snow_010a/`, shared copy `blender/shared/assets/snow_010a/` | campfire, aurora_lake, snowfall | ready | 2K. Fine grain on top of `snow_02`. New scenes use the shared copy. To do: rule 3 for the others |
| `snow_nodes` | "Snow": Geometry Nodes that put snow on objects, and a snow material | [BlendSwap 33826](https://blendswap.com/blend/33826), by wolfstudio | CC0 | `blender/shared/assets/Snow/Snow.blend`, aurora_lake's own copy in its `assets/Snow/` | aurora_lake, snowfall (material only) | ready | Needs Blender 5.0+. Append the node group. Not an add-on. See below |
| `spruce_tall` | Snowy spruce, 22.8 m | [3D Shaker](https://superhivemarket.com/products/tree---spruce-winter-tree-covered-with-snow-22) | Bought, Superhive Royalty Free, render only. **Not allowed in a logo, watermark or trademark** | `blender/shared/assets/spruce_tall/`, aurora_lake's own copy in its `assets/spruce_tall/` | aurora_lake, snowfall | ready | Also useful for the campfire background. See below |
| `cabin` | North Atlantic Winter Pack, Realistic | [Cor-sys](https://cor-sys.itch.io/north-atlantic-winter) | Own licence, render only. Commercial use allowed, credit not required | `blender/aurora_lake/assets/cabin/` | aurora_lake | ready | Game model: only for small, distant use. See below |
| `ice_003` | Lake ice texture | [ambientCG](https://ambientcg.com/view?id=Ice003) | CC0 | `blender/aurora_lake/assets/ice_003/` | aurora_lake | ready | 4096 px. Visible repeating plates: fine detail only, in two sizes and directions |
| `starmap` | "Deep Star Maps 2020", star map in celestial coordinates | [NASA/Goddard Space Flight Center Scientific Visualization Studio](https://svs.gsfc.nasa.gov/4851). Gaia DR2: ESA/Gaia/DPAC | Not checked here: confirm on the source page. Credit both | `blender/stars/assets/starmap/` | stars | ready | `starmap_2020_16k.exr`, 423 MB, 16384 x 8192. Bright stars are cut off at 1.0. More in `STARS_LOG.md` |
| `pine_bark` | Bark texture | [Poly Haven](https://polyhaven.com/a/pine_bark) | CC0 | `blender/assets/textures/` | fire | ready | 2K |
| `namaqualand_stones_01` | Stones | [Poly Haven](https://polyhaven.com/a/namaqualand_stones_01) | CC0 | `blender/assets/stones/` | fire | ready | 2K |
| `fir_sapling_medium` | Small firs | [Poly Haven](https://polyhaven.com/a/fir_sapling_medium) | CC0 | `blender/assets/fir/` | fire, campfire | ready | 1K |
| `hare` | "RABBIT - Realistic 3D Model (DEMO FREE)", to become a mountain hare | [WildMesh 3D](https://sketchfab.com/3d-models/rabbit-realistic-3d-model-demo-free-d70284ea0d7644988bdcd327c3ffb59a) | CC BY-NC 4.0: credit, **no commercial use** | `blender/forest_hare/assets/hare/` | forest_hare | ready | Changed: fur, colour, shape, movement. FBX, 9,232 triangles, one 1024 px texture, 102 bones, two movements. Never commit it. More in `HARE_LOG.md` |
| `bear` | "BEAR - Realistic 3D Model (DEMO FREE)", to become a brown bear | [WildMesh 3D](https://sketchfab.com/3d-models/bear-realistic-3d-model-demo-free-8ba2b39b31474ddd96d95d47119250b1) | CC BY-NC: credit, **no commercial use** | `blender/forest_bear/assets/bear/` | forest_bear | ready | Really an American black bear: shape and colour must be changed. FBX, 13,640 triangles, one 2048 px texture, 296 bones, two movements. Use at 0.60 of its size. Never commit it. More in `BEAR_LOG.md` |
| `niederwihl_forest` | Panorama of a spruce forest, 4K | Poly Haven: [niederwihl_forest](https://polyhaven.com/a/niederwihl_forest) | CC0 | `blender/shared/assets/<name>/` | rain (stills) | ready |  |
| `belfast_sunset_puresky`, `rosendal_park_sunset_puresky` | Evening skies, 4K | Poly Haven: [belfast_sunset_puresky](https://polyhaven.com/a/belfast_sunset_puresky), [rosendal_park_sunset_puresky](https://polyhaven.com/a/rosendal_park_sunset_puresky) | CC0 | `blender/shared/assets/<name>/` | summer_lake (stills) | ready | Sun at 0.66 and 0.60 of the width |
| `kloppenheim_06_puresky` | Sky with small clouds, 4K | Poly Haven: [kloppenheim_06_puresky](https://polyhaven.com/a/kloppenheim_06_puresky) | CC0 | `blender/shared/assets/<name>/` | ruska (stills) | ready |  |
| `Lantern_01` | Storm lantern | Poly Haven: [Lantern_01](https://polyhaven.com/a/Lantern_01) | CC0 | `blender/shared/assets/<name>/` | rain (stills) | ready | 0.29 m high. Two objects: body and glass |
| `wooden_bucket_01` | Wooden bucket | Poly Haven: [wooden_bucket_01](https://polyhaven.com/a/wooden_bucket_01) | CC0 | `blender/shared/assets/<name>/` | sauna (stills) | ready | 0.35 m wide |
| Stones for the stove | Ten scanned stones, 2K | Poly Haven: [namaqualand_boulder_03](https://polyhaven.com/a/namaqualand_boulder_03), [namaqualand_boulder_04](https://polyhaven.com/a/namaqualand_boulder_04), [namaqualand_boulder_05](https://polyhaven.com/a/namaqualand_boulder_05), [namaqualand_boulder_06](https://polyhaven.com/a/namaqualand_boulder_06), [rock_07](https://polyhaven.com/a/rock_07), [rock_09](https://polyhaven.com/a/rock_09), [moon_rock_02](https://polyhaven.com/a/moon_rock_02), [moon_rock_03](https://polyhaven.com/a/moon_rock_03), [moon_rock_04](https://polyhaven.com/a/moon_rock_04), [moon_rock_06](https://polyhaven.com/a/moon_rock_06) | CC0 | `blender/shared/assets/<name>/` | sauna (stills) | ready | Scaled to 7-14 cm and darkened. Boulders 05 and 06 also in summer_lake |
| `rock_moss_set_01`, `rock_moss_set_02` | 13 mossy rocks, 2K | Poly Haven: [rock_moss_set_01](https://polyhaven.com/a/rock_moss_set_01), [rock_moss_set_02](https://polyhaven.com/a/rock_moss_set_02) | CC0 | `blender/shared/assets/<name>/` | summer_lake, ruska (stills) | ready | 1-3 m |
| `fir_sapling_medium` (2K) | Only its twigs, for our own spruces | Poly Haven: [fir_sapling_medium](https://polyhaven.com/a/fir_sapling_medium) | CC0 | `blender/shared/assets/<name>/` | summer_lake, ruska (stills) | ready | `twigs_*_LOD1`: 13-25 faces each. `nature.py` builds narrow spruces of them |
| `real_snow` | Add-on "Real Snow" 1.3.2 | [Blender Extensions](https://extensions.blender.org/add-ons/real-snow/) | GPL | | | rejected | No longer supported by its author, does not support Blender 4.3 and newer. Use `snow_nodes` |
| `fir_tree_01` | Fir trees | [Poly Haven](https://polyhaven.com/a/fir_tree_01) | CC0 | | | rejected | Long bare trunks, no snow: wrong for Lapland |

## Shared parts made by us

Materials, tree variations, snow caps and other things that more than one scene can use.

| Name | What | File | Made from | Used in | Notes |
|---|---|---|---|---|---|
| `spruces` | Six tall (T1-T6) and two young (Y1, Y2) snowy spruces | `blender/aurora_lake/cache/trees/<name>.blend` | `spruce_tall`, material of `snow_nodes` | aurora_lake | Render only, like the bought tree. Make again with `aurora_lake/trees.py build`, about 5 s a tree. 21 million triangles together. With 1,945 far copies the scene fits in 6 GB at 3840x2160. Copies for other scenes: `blender/shared/assets/spruces/`, used by snowfall |
| `spruces` N1, N2 | Two tall spruces covered evenly in heavy snow | `blender/shared/assets/spruces/N1.blend`, `N2.blend` | `spruce_tall`, material of `snow_nodes` | none now | Render only. 4.9 and 3.8 million triangles. Look flat and grey: N3-N5 are better |
| `spruces` N3-N5 | Three tall spruces with thick pads of snow on the branches and needles showing below, good at 14 m | `blender/shared/assets/spruces/N3.blend` to `N5.blend` | `spruce_tall`, material of `snow_nodes` | snowfall | Render only. 3.0-3.8 million triangles. Make again with `snowfall/trees.py N3`, about 8 s each. Darken the needles in the scene, as `snowfall/scene.py` does. Only N5 is in the scene now |
| `spruces` N6, N7 | Two tall spruces with snow that follows the twigs, best for the nearest places | `blender/shared/assets/spruces/N6.blend`, `N7.blend` | `spruce_tall`, material of `snow_nodes` | snowfall | Render only. 6.2 and 6.6 million triangles. Make again with `snowfall/trees.py N6` (or `N7`), about 12 s each. Plant each twice, turned, for a dense crown |
| `tykky` K1-K6 | Six spruces buried in snow and frost, K2 arched over and K5 a little | `blender/stars/cache/trees/K1.blend` to `K6.blend` | `spruce_tall`, material of `snow_nodes` | stars | Render only. 2.1-2.4 million triangles at 22.5 m: scale to 1-8 m. Make again with `stars/trees.py build`, 25 s for all |

## What we have learned

### `spruce_tall`

- One file with two objects: `Spruce_winter_(22.5m)` with snow, 3,689,944 triangles, and `Spruce_(22.5m)` without
  snow, 1,828,602 triangles. Both are 22.6 m high and 8.2 x 7.9 m wide.
- The mesh is in centimetres and the object has a scale of 0.01: keep the object's scale when copying the mesh.
- Snow is real geometry with its own two materials (1.59 million faces), so it can be separated from the tree.
- All materials work. Needles are cards with 1200 x 540 textures; bark is up to 4096 px and 1500 x 6266; snow is
  1024 px.
- In the snow-free object some faces point to a material slot that does not exist. Blender uses the last slot.

### `snow_nodes`

- Geometry Nodes group `Snow` with inputs Target (a collection), Seed, Height and Coverage. No scripts, no textures.
- It drops points straight down from above and keeps the first hit, so branches under other branches stay bare.
  Voxel size follows Height: a whole spruce is 3.2-3.8 million faces and takes 2-3 s.
- On thin branches it makes round balls, so `trees.py` grows its own snow and uses only the material. The group should
  suit large surfaces better, such as stones or a roof (not tried).
- The material `Snow` is procedural, neutral white, and sized for meshes in metres.

### `cabin`

- `GLB/Mid/SM_Cabin_Assembled_Realistic_Mid.glb`: 18,684 triangles, 2048 px textures. Metres. All materials work.
- Logs, porch and door 4.9 x 7.2 m, 4.4 m high with the roof. The snowdrift reaches 7.1 x 8.4 m.
- Open inside, with real glass. Only one small window on each long side, and none on the gable ends: `scene.py` adds
  two larger ones to the end without a door.
- The roof snow is a smooth slab with straight edges, and the drift has a visible angular outline.
