# Notes on realistic nature scenes

What nine Blender tutorials teach about realistic outdoor pictures, for this project and others.
Studied 2026-12-26 from their descriptions, transcripts and sampled still frames, not by watching them play.

Marks such as [1, 9:26] give the source and the time in the video. **Our view** marks our own conclusions, which the videos do
not say. Nothing here has been tested in our scenes yet.

## Sources

| # | Video | Author | Published | About |
|---|---|---|---|---|
| 1 | [Hyper-Realistic Forest, Part 1: Ground & Tree Scattering](https://youtu.be/N2OuCUmEcwU) | roe.num77 | 2025-09-28 | Ground, texture, trees |
| 2 | [Hyper-Realistic Forest, Part 2: Lighting, HDRI & Full Scene Scattering](https://youtu.be/kl--2rLn6SM) | roe.num77 | 2025-10-05 | Light, undergrowth, litter |
| 3 | [Hyper-Realistic Forest, Part 4: Car Rigging & Animation](https://youtu.be/jxsylg_Ehf4) | roe.num77 | 2025-10-16 | Car on a forest road |
| 4 | [MAKE THIS: Realistic Dense Forest Scene in Blender](https://youtu.be/7QgcHbAgM-4) | Meshful Works | 2024-02-19 | Dense forest, camera, rendering |
| 5 | [How to Create Steam w/ Mantaflow](https://youtu.be/_K0XsHht6pg) | Blender Made Easy | 2021-02-06 | Steam from a cup, simulated |
| 6 | [Make it rain in TWO minutes](https://youtu.be/x0If5d2tq2s) | Lane Wallace | 2021-08-15 | Falling rain with particles |
| 7 | [Hyper Realistic Water is this EASY in 3D Graphics](https://youtu.be/sxWJqMJdL04) | CG Geek | 2024-08-30 | Clear water, waves, light on the bottom |
| 8 | [Quick Easy Fog Effect in Blender](https://youtu.be/GjvlxbRtZwE) | Ryan King Art | 2026-06-03 | Fog that varies and drifts |
| 9 | [How to Fake Wind Animation on Trees](https://youtu.be/MHJK_JXlapk) | Architecture Topics | 2024-12-14 | Leaves and branches in wind |

[Part 3](https://youtu.be/5NPDvg9AOWQ) of the first series (gravel road and cabin) was not studied.

**Use the ideas, not the files.** Videos 1-3 share models, textures and a sky through Telegram links. The descriptions name no
licence for them, so they do not meet the rules in `ASSETS.md`. Use Poly Haven or our own models instead. The sky of video 4 is
[sunflowers_puresky](https://polyhaven.com/a/sunflowers_puresky) from Poly Haven (CC0).

## The main lessons

1. **Realism comes from many layers.** The forest of videos 1-2 has nine: tall trees, young trees, large shrubs, small shrubs,
   ferns, branches, debris, dead leaves and ground plants. Each has its own density, size and mask.
2. **The ground needs litter.** Branches, debris and leaves are three separate layers [2, 21:08-28:52]. A good ground texture
   alone still looks like a floor.
3. **Nothing is spread evenly.** Noise makes clumps and gaps, and painted masks fade out softly at the edges.
4. **Sizes vary a lot** within a layer: a random scale of 0.66 for ferns, branches and debris [2, 18:09-24:02].
5. **Good models matter most.** Video 4 says openly that it relies on its plant models [4, 0:37].
6. **Shade makes light believable.** Seen in the pictures of video 4: evenly bright plants looked artificial. With trees all
   round, most of the picture is dark and the sun hits only some leaves and steps, and it looks like a photo.
7. **Start from photos.** Video 4 collects a few real photos first and names one as the main model [4, 0:59].

## Layers and numbers

From videos 1 and 2, for a round ground scaled by 90. Densities are the add-on's "instances per m²", before masks and noise
remove some. They are starting points, not rules.

| Layer | Density | Size | Direction | Where |
|---|---:|---|---|---|
| Tall birches | 0.06 | x 1.6 | 85% upright, tilt 5 | Everywhere but the clearing |
| Young trees | 0.05 | random 0.7 | 85% upright | Fills gaps between the tall ones |
| Large shrubs | 0.5 | x 1.6, random 0.33 | 40% upright | Everywhere but the clearing |
| Small shrubs | by hand | x 0.7, random | no tilt | Around the clearing |
| Ferns | 5 | x 1.3, random 0.66 | 50% upright, any turn | Painted mask and noise |
| Branches | 1.85 | x 1.5, random 0.66 | lying, any turn | Painted mask |
| Debris | 3 | random 0.66 | lying, any turn | Along the clearing and path |
| Dead leaves | 200 | x 1.1 | lying, any turn | Painted mask and noise |
| Ground plants | add-on's default | x 1.15, random 0.66 | 50% upright, any turn | Painted mask |

- **Upright or lying:** trees mostly ignore the slope of the ground, low plants follow it partly, litter lies along it.
- **Soft edges:** paint the mask, then blur it, so plants thin out gradually [2, 13:06-15:05]. Only a path or a building gets a
  fairly sharp edge.
- **One mask for several layers**, so that all of them avoid the same path. A second mask changes one layer alone [2, 26:49].
- **Raise litter a little** if it sinks into the ground [2, 23:39].
- **Finish by hand:** look through the camera and add single trees where it is empty [2, 32:10]. Video 4 scatters the general
  area and places plants by hand near the camera [4, 9:00].

## Ground

- Use real displacement as well as bump, but only a little: 0.2 here [1, 7:19].
- Match wetness to the weather. The leaf texture looked wet, so roughness was set to 1 for a sunny day [1, 8:01]. For rain, do
  the opposite.
- Correct the texture's colour to suit the light. Later the whole ground looked too bright and was replaced [2, 30:20].
- Give the ground gentle, uneven height. A flat plane shows.

## Light and colour

- **Split sky and light.** A Light Path node ("Is Camera Ray") mixes two copies of the sky: one lights the scene, the other is
  what the camera sees. Each can then be changed alone [2, 4:26].
  **Our view:** it is a trick, not physics. Water and wet stones would mirror the *lighting* copy, so the sky and its reflection
  would not match. In a lake scene, let glossy rays see the camera's copy too.
- **Match the sun lamp to the sun in the sky picture**, in direction and in a slightly warm colour (`#FFEED5`) [2, 20:04].
- **Hide the horizon of the sky picture** by lowering it, or use a "puresky" without ground [2, 1:53].
- **View transform:** video 2 prefers Filmic with High Contrast to AgX outdoors [2, 3:13], and calls it a matter of taste.
  **Our view:** test it on each scene. For fire we already found that `Standard` works best (`CAMPFIRE_LOG.md`).
- **Set exposure in the render settings**, not afterwards, to save time on every frame [4, 34:52].

## Distance and background

- Flat cut-out pictures of trees fill the far background cheaply [4, 16:55]. Let light through them, add a normal map and set
  roughness to maximum, so that they do not shine like cards.
- With light coming through, that backdrop turned an even light green and looked flat. A few real trees **behind** it cast shadows
  on it and fixed that [4, 26:24].
- Forest around the area in view, even outside the picture, gives shade and density [4, 19:20].

## Movement and camera

- Change of focus gives a film look [4, 35:41]. **Our view:** not for a picture that is looked at for hours.
- Keep plants out of the path of a moving camera, or they cut through it [4, 29:07].
- Things that move on the ground must touch it. The car's wheels floated or sank until each was adjusted, and its path was
  snapped to the road surface [3, 20:34 and 27:21].
- An object that follows a path must also turn with it, or it seems to slide [3, 15:51].
- Even speed looks mechanical or natural depending on the subject: choose between slow start and stop, and constant speed
  [3, 17:36].
- Motion blur hides wheels that seem to turn backwards [3, 23:08].
- Baked movement: clear it, make the change, then bake again [3, 23:47].

## Steam, rain, water, fog and wind

**None of these videos makes a seamless loop.** Their movement ends in a different place than it began, so it would jump every
30 seconds. How each could loop is **our view**, not tested.

### Steam [5]

- Simulated smoke from a thin, hidden disc. The source is uneven: a high-contrast cloud texture whose offset moves [5, 2:26].
- Few emissions, a slightly slow time scale (0.8), and smoke that dissolves after about 30 frames [5, 4:12]. A very weak wind
  (0.05) bends it [5, 4:40]. Resolution 160.
- The material makes it look like steam: a colour ramp cuts away the thinnest smoke and leaves clear wisps [5, 8:20].
- It uses an Emission shader seen only by the camera, because it has less noise than Principled Volume [5, 9:49].
  **Our view:** such steam is not lit by anything. In a sauna, the glow from the stove and the shadows on the steam matter, so
  keep the lit volume there and use Emission only if noise becomes a problem.
- **Loop:** as in the campfire: let it settle, simulate 900 frames and some extra, and blend the end into the beginning. The
  source must also repeat within 900 frames.

### Rain [6]

- Falling drops only: particles with a small glass ball as the drop, sizes as random as possible, wind with noise so that it
  does not fall straight down, and motion blur, which turns drops into streaks [6, 0:08-2:10].
- **It does not cover drops on glass**, which is what our window needs. It suits only faint rain outside, behind the glass.
- **Loop:** as in the snowfall: every drop falls a whole number of picture heights in 900 frames. Drawing the streaks in C, like
  the snow, is simpler than particles.

### Water [7]

- Roughness near 0, IOR 1.333, waves of two sizes: real waves for the large ones and a weak bump for the small ones
  [7, 1:16-5:50].
- Time is tied to the frame number: `frame / 24` for a natural speed at 24 fps [7, 3:00]. At our 30 fps it is `frame / 30`.
- Shallow, clear water also needs depth: a thin volume, absorption that colours it, and moving bands of light on the bottom from
  a lamp with two wave textures [7, 5:54-9:30].
- **Our view:** our lakes are dark and seen from a low angle, so the reflection matters and the light on the bottom does not.
- **Loop:** the Ocean modifier does not repeat by itself. Add up many sine waves instead, each with a whole number of cycles in 30
  seconds. Long waves must move faster than short ones, or it looks like a sliding texture: cycles per second is about
  1.25 / √(wavelength in metres), rounded to the nearest whole number of cycles per loop.

### Fog [8]

- A large box with Principled Volume and very low density, 0.02 there [8, 0:22]. The right value depends on the size of the scene.
- Noise through a colour ramp makes it denser in places. Large scale, much detail and roughness 0.8 [8, 2:00-3:30].
- **Two movements at once:** the noise drifts sideways, and its fourth dimension (W) changes, so the fog also changes shape
  [8, 3:34-4:20]. Drift alone looks like a sliding picture.
- Keyframes must be linear, or the fog speeds up and slows down [8, 4:32].
- **Loop:** use two copies of the fog, half a loop apart. Each fades to nothing at the moment it jumps back to its start, while the
  other is at full strength.

### Wind [9]

- **Two layers:** leaves tremble (Displace with a cloud texture, only on the leaves, strength 0.1 or less) and the whole plant
  sways (Simple Deform, Bend) [9, 0:35-2:46].
- Sway comes from slow, weak noise, mostly in one direction, because wind has a direction [9, 2:56].
- **Our view:** if a model has the movement in it, all its copies move in step. In `scatter()` give each copy its own phase, and
  let gusts travel across the scene. Reflections in water must move too.
- **Loop:** replace the noise with a few sine waves of whole cycles in 900 frames. The empty that turns the leaf texture must make
  whole turns.

For fire, snow and loops in general, our own logs are the better source.

## Rendering

- Copies must share their data (instances, Alt+D), and heavy layers can be shown as simple shapes while working [1, 13:23].
- Render one frame first and work out the total time [4, 37:32].
- Render to numbered pictures, so that a stopped render can continue [4, 38:03].
- A little glow (Glare, Fog Glow) is set on one test frame and then used for all of them [4, 38:35].
- Persistent data speeds up an animation but uses more memory: off for tests, on for the final [4, 37:39].

## In this project

Already done: shared copies, clumps made with noise, several plant layers and light through leaves (`blender/shared/nature.py`),
numbered frames, and persistent data in the video renders. The add-ons in the videos (Geo-Scatter, Biome Reader) are not needed:
`scatter()` in `nature.py` does the same job, and `SCENE_PLAN.md` does not allow add-ons.

What could be tried, most useful first:

| Scene | Idea |
|---|---|
| `ruska` | **Litter on the shore.** In `docs/planning/ruska_pond.jpg` the bank between the red shrubs and the water is smooth, bare soil. Add fallen yellow leaves, twigs, small stones and a fallen trunk, each as its own layer |
| `ruska` | **Mixed ages.** Add very small and a few dead or leaning spruces among the tall ones, which now look alike |
| `ruska` | **Soft edges.** `place()` and `wedge()` keep or drop a plant at a fixed limit. Keep it with a probability instead, so that patches thin out |
| `ruska` | **Patchy sun.** Trees outside the picture could shade parts of the shore, so that not every birch is equally bright |
| `summer_lake` | **Shore litter:** driftwood, small stones and old sedge between the large stones |
| `ruska`, `summer_lake` | Check that the sun lamp matches the sky picture. Split sky and light only with the change for reflections above |
| `summer_lake` | **First movement: mist.** `mist()` already has the noise. Add drift, slow change of shape and the two-copy loop |
| `summer_lake`, `ruska` | **Ripples** from sine waves that repeat, in place of the still noise in the water material |
| `sauna` | **Steam:** `steam()` is still noise. First try moving it like the fog, upwards. Simulate only if that looks artificial |
| `rain` | Faint falling rain behind the glass. Drops that run down the glass still need another source |
| `ruska` | **Light wind** last: moving trees must be rendered in every frame, which costs far more than moving water or mist |
| `snowfall`, `aurora_lake` | Little to gain: snow covers the ground. At most a few twigs, cones and needles on the snow near the trees |
| `fire` (campfire) | Little to gain. It already has litter, uneven snow and matched light, and the videos do not deal with fire |

Try one change at a time on a still, as `SCENE_PLAN.md` says.

## In other projects

- **Forests, gardens, parks, buildings in a landscape:** nearly everything above, above all the layers, masks and the split sky.
- **Vehicles:** video 3, with its [free Rig-A-Car add-on](https://t.me/roe_num77/177) (check its licence and origin first). The car
  must face -Y, its wheels must be separate and round, and the parts need exact names, listed in the video's description.
- **Pools, clear shallow water:** the depth and light on the bottom from video 7.
- **Ordinary videos that do not loop:** the methods of videos 5-9 work as they are.
- **Moving camera shots:** changing focus, two cameras with a cut, and motion blur.
