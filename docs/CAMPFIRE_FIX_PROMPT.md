# Make the campfire look real

The aurora and the snowfall look good, but `fire_far` still looks artificial. **The firewood and the snow are the
biggest problems, not the fire, so fix them first.** First make one still picture that looks like a photo. No video, no loop and no long
simulation before I have accepted that picture.

**Stop and wait for my answer at every STOP.** Read `docs/CAMPFIRE_LOG.md`, `docs/SNOWFALL_LOG.md`, `docs/ASSETS.md`,
`blender/campfire/scene.py`, `blender/snowfall/scene.py` and `blender/fire/sim.py` first. Follow the common rules of the
project: check `nvidia-smi` before rendering, no downloads, no add-ons, no Modal, no commit or publishing before I ask.
`blender/campfire/reference/` must be in `.gitignore`.

## What is wrong now

**Firewood and snow (most important)**

0. **Firewood.** All loose wood is one scanned log with 10,000 faces, stretched and repeated four times. The two large
   ones look like sawn beams, lean against each other like a tent, and are smooth and brown even next to the flames.

**The place**

1. **Old trees.** Enlarged fir saplings without snow: thin black lace with bare stems, far away in a row. The aurora and
   the snowfall have much better spruces.
2. **Snow like a sand dune.** Small bumps everywhere, all of the same size, brown, with dark holes. Two photo reliefs of
   36 and 22 mm repeat every 2 m. Real snow in a sheltered forest is calm, with wide soft shapes.
3. **It is not a place.** A fire in the middle of an empty field, nothing near the camera, forest far behind. Nobody
   would make a fire there.
4. **No light from the fire on the trees.** That is what makes a real campfire picture cosy and believable.
5. **A tidy crater.** The snow ends in a smooth bowl edge around an even ring of stones. Real melted snow has an
   uneven, wet, sooty edge.
6. **Snow on stones right beside the fire.** It would have melted.
7. **Spare logs float** above the snow with a dark gap under them, and their snow looks like icing with loose dots.
8. **Stars are pale blobs,** not points.

**The fire**

9. Flames are pure yellow and pinkish orange, soft and blobby, and hang in front of logs that look freshly cut. Coals
   are evenly red. There is no glow. The light on the snow is too strong and hardly moves.
10. The published file is only the preview: 1280x720 and 6.7 s, repeating after 3.3 s.

## The target

`docs/campfire_idea_sketch.jpg` is a quick collage of the accepted snowfall forest, darkened to night, with our old fire.
Use it for **mood, forest, calm snow and light**. I like the **large fire** in it. Do not copy its faults:
the firewood is the old one, the edges of the fireplace are blurred, and the light is painted. `fire_colour_test.mp4` shows better flame colours.

# Part 1: one still picture

**One frame, one camera, 1920x1080.**

How to work fast:

- Render only the area around the fire while working on flames, wood and coals (render border, about 700x600
  pixels). Render the whole picture only when a step is ready.
- Save the render as linear EXR, and try colours, exposure and glow on that file without rendering again.
- After every render, look at the whole picture and at the fire at 200 %. Compare with the real photos in
  `blender/campfire/reference/`. If there are none, ask me for 3-5 photos of real campfires at night. They matter.
- Change one thing at a time. Name pictures `review/fix_NN.png`, never overwrite, and log what each one changed.
- Score every line of the checklist from 1 to 5, and always work on the weakest line.

## New assets

All are free and royalty free (render only; the files never go to Git). I allow you to download these four, and only
these, with `tools/win/get-blendkit.ps1`. Skip files that are already there. If a download fails, do not look for
another way: tell me, and I download it by hand. Ask before downloading anything else.

```
./tools/win/get-blendkit.ps1 70107363-38cd-445d-a501-246d71337f2d campfire birch_1
./tools/win/get-blendkit.ps1 c0729913-73d7-4243-a642-1140a8d82a79 campfire birch_2
./tools/win/get-blendkit.ps1 99e8d98a-31ed-4e4f-9656-9ef45ac5cc23 campfire wood_pile
./tools/win/get-blendkit.ps1 e05ec65d-0f83-4ee8-b7ba-95604d749528 campfire burn_wood
```

Add them to `docs/ASSETS.md` and `docs/CREDITS.md`.

| Use | Asset | File in `blender/campfire/assets/` |
|---|---|---|
| Firewood 1 | "Firewood scan" (birch, forked) by Matvey Sheyanov: https://www.blendkit.com/asset-gallery-detail/70107363-38cd-445d-a501-246d71337f2d/ | `birch_1.blend` |
| Firewood 2 | "Firewood scan" (birch, knotty) by Matvey Sheyanov: https://www.blendkit.com/asset-gallery-detail/c0729913-73d7-4243-a642-1140a8d82a79/ | `birch_2.blend` |
| Pile beside the fire | "Pile of chopped wood" by Jordi Se-Cam: https://www.blendkit.com/asset-gallery-detail/99e8d98a-31ed-4e4f-9656-9ef45ac5cc23/ | `wood_pile.blend` |
| Charred wood | Material "Burn wood" by BumpkinCZ: https://www.blendkit.com/asset-gallery-detail/e05ec65d-0f83-4ee8-b7ba-95604d749528/ | `burn_wood.blend` |

`wood_log` is not used any more where it can be seen.

## Step 1: the place and the snow, without fire

Build a new scene file, `blender/campfire/place.py`, from the accepted snowfall scene. Leave `blender/snowfall/` as it is.

- Use the same trees (N5-N7, T2, T4, Y1, Y2), calm ground "D", drifts, stalks, snow material and haze from depth.
- **Snow.** Start from the accepted snow exactly as it is, and remove the old campfire ground completely. The camera is
  closer to it now, so check it at 200 % in the nearest 3 m. It needs three sizes of detail together: wide calm drifts;
  soft, irregular lumps in a few places only; and fine grain with some single glittering crystals near the camera. Most
  of the surface is calm. No even pattern of bumps, no dark holes, no visible repeat. In shade it is blue-grey, never brown.
- Test the snow alone in two lights before going on: soft blue night light, and one warm lamp from the side at the height
  of the fire. Low light from the side shows every fault, and that is how the fire will light it.
- **Camera:** eye height about 1.3 m. The fire is about 6 m away, near the middle. It is **a large fire**: the fireplace is
  2-2.4 m wide, 20-25 % of the picture width, with logs 0.5-0.9 m long.
- **A small sheltered clearing:** big spruces 7-14 m from the camera on both sides, partly outside the picture. Dense
  forest closes the view 15-25 m behind the fire. Only a small part of the sky is visible.
- **Night:** dark blue, but the shapes of the snowy trees can be seen. Weak, soft light from the sky. A few sharp stars,
  drawn like in the aurora scene, or none. No aurora.
- **Signs of people,** few and natural: trampled snow and a few footprints between the fire and a thick log used as a
  seat, beside the fire at an angle. The log is sunk into the snow, with snow only at its ends. The scanned wood pile
  stands a little further away, without its ground disc, sunk 5-10 cm, with a thin, even layer of snow on top only.
  Nothing floats, and nothing lies in a straight line.

**STOP A.** One picture of the place without fire, beside a frame of the snowfall video. It must already look good as a
night picture.

## Step 2: the fireplace and the light

Use a simple glow and the fire lights only. No flames yet.

- Melted area: uneven edge, 10-25 cm deep, wet and icy, grey from ash and soot near the fire, with some needles, bark
  chips and small sticks. Dark wet ground inside.
- 7-10 stones of clearly different size, not a closed ring. Some are half under snow on the outer side only. No snow on
  the inner sides or tops near the fire. Soot inside.
- Firelight: strongest on the snow within 1 m, quickly weaker, pale peach and not brown. **It reaches the lower branches
  of the nearest spruces,** clearly but weakly, and leaves their upper parts blue. Long soft shadows of stones and logs.
- The far forest and the corners stay night blue.

**STOP B.** One picture.

## Step 3: firewood and coals

Make the firewood ready on its own first, on a plain grey ground in soft daylight: 8-10 pieces from the two birch scans.

- Cut the scans into pieces of different length, turn and mirror them, and bend some slightly. The
  scans are small, only 35 cm long and 5-7 cm thick, so enlarge them evenly 1.5-2.5 times, never in one direction only.
  Check that the bark still looks right in size. Keep the photo textures at 4096 px for the nearest pieces. New cut ends get real growth rings or a split, rough face.
- Split 3-4 of them lengthwise: one or two flat, splintered faces of pale wood, with bark on the round side. Most
  Finnish firewood is split birch.
- Each piece has its own state: fresh with white bark at the edges of the fire; bark curling, blackened and burning; half
  charred; almost only charcoal, thin and broken in the middle.
- **Charring** with the "Burn wood" material: blocks and cracks across the grain as real shape (displacement), dull black
  with a slight sheen, light grey ash on edges and upper sides. The border between wood and char is uneven, with a brown
  scorched band of 2-6 cm. White bark turns brown, then black.
- Glow only in deep cracks and at thin edges on the side facing the fire.

**STOP B2.** Show me these pieces alone, large. Do not build the pile before I accept them.

Then stack them with a physics simulation, not by hand: a loose, partly fallen pile. 3-4 large pieces, 4-6 smaller ones,
and broken ends that have fallen to the side. No symmetrical tent. Every piece rests on something.

- Coals: brightest under the flames, dull dark red further out, many of them black or covered by grey ash. Not an
  even red carpet.

Judge this with the flames hidden, and then with them.

## Step 4: new flames, for one good moment

A short simulation is enough: 90 frames after the fire has settled. Then choose the best single frame.

- Start from `blender/fire/sim.py`, but use the **real log meshes of this scene** as obstacles.
- Fuel from irregular patches: undersides and inner ends of the logs, gaps between them, and the coal bed. No fuel
  from the outer ends.
- Several separate tongues that join and split, 0.6-1.4 m high for this large fire, not one cone. Thin sheets with torn tips and holes.
- Domain only as large as the flames need. Try resolutions 128, 192, 256 and 320. Write down time, file size, memory
  and how each looks at 200 %. Choose the lowest one where the edges are sharp.
- If the edges stay soft: narrow the range of `flames` that glows, and disturb the sampling position with fine noise.
- Average two or three neighbouring simulation steps, as a camera does with a moving flame. Real photos of fire are a
  little blurred along the movement, not soft everywhere.
- Before choosing, make a sheet of 12 frames, and pick the 3 best.

Colour and light, on the linear picture:

- Flame colour from brightness, from thin to thick: almost black red, deep orange, warm yellow-orange, pale cream.
  The brightest part is pale, but keeps some structure. No pure yellow and no pink.
- The flames are far brighter than anything else. Snow within 1 m is warm and lit, at 3 m it is dim, and the edges of
  the picture are almost night blue. Snow lit by fire is pale peach, not brown.
- Glow in three sizes: tight around the flames, medium, and a very wide faint one, as in the test script.
- Several fire lights at different places in the flames instead of one strong one, so that shadows are soft and
  overlap. Their strength follows how much flame there is near each of them.

**STOP C.** Show me the 3 best frames as full pictures, each with a 200 % crop of the fire, beside a real photo from
`reference/` and the old version. Give your scores, and answer one question honestly: **would somebody who sees this
picture for two seconds think it is a photo?** If not, say what gives it away: the place, the light or the fire.

Repeat until I accept a picture. If two serious attempts at the flames have not worked, stop and compare the options in
"If this is not enough". Do not try to hide a weak picture with movement.

## Checklist for every still

- [ ] The place looks like the same Lapland as the snowfall video, at night
- [ ] Trees, snow and fire have the right size compared with each other
- [ ] Snow is calm and soft with fine grain near the camera, and is not brown, sandy or evenly bumpy
- [ ] Firewood looks like real birch: bark, split faces, ends and charring, also at 200 %
- [ ] No two pieces of wood look like copies, and the pile looks fallen, not arranged
- [ ] The fireplace looks used, not arranged
- [ ] Nothing floats, and there is no snow where it would have melted
- [ ] Firelight reaches the nearest trees, and the far forest stays blue
- [ ] The flames are clearly the brightest thing, pale inside and orange at thin, torn edges
- [ ] Every flame starts from burning wood or coals, and the wood is burnt there
- [ ] Seen for two seconds, it could be a photo
- [ ] Later, in the video: snow, trees and shadows follow the flames, and I cannot find a repeated moment

# Part 2: video, only after I have accepted a still

## Step 5: short test of movement

Render 3 seconds of the same simulation at 1280x720. It does not need to loop.

- Simulate at 60 steps a second, and render each frame as the average of neighbouring steps, about half of the frame
  time, for natural motion blur. Tongues rise about 1-2.5 m/s.
- Total firelight varies about +-15-25 %, irregularly, mostly slowly with small fast changes on top. Snow and shadows
  follow the flames. Coals pulse very slowly.

**STOP D.** I judge only the movement.

## Step 6: layers, so that the full video is quick

- **Landscape, rendered once**, 32-bit EXR, 3840x2160, without flames (the trees and
  the ground never move), with Cycles light groups: moon and sky; coals;
  and 6-8 fire lights in different places, each with the same power and neutral colour.
- **Flames, every frame**, only the area around the fire, as linear EXR with alpha. Logs, stones and coals are
  holdouts, so that they hide the flames correctly.
- **`tools/render/campfire.c`** combines them, with OpenMP: lights, flame colours, glow, sparks and fine noise against
  banding.

Check that the layers together give the same picture as the accepted still.

## Step 7: 30-second loop

- Bake 960 frames after the fire has settled, and blend the last 60 into the first 60. Blend the volumes or the linear
  flame layers, never the finished pictures. The brightness must not dip during the blend.
- The last to first step is like any other, and no moment repeats within the 30 seconds.

**STOP E.** The whole loop at 1280x720. I watch it on the TV.

## Step 8: final video

1920x1080, 900 frames, 30 fps. Keep the landscape EXR files, and remind me to back them up. Dark gradients and fire need
more bits than the preview had: start at about 8 Mbit/s and compare with the original frames.

**STOP F.** After I accept it, replace `fire_far.mp4`, and follow `docs/MEDIA.md`.

## If this is not enough

Real fire is one of the hardest things to simulate. If STOP C does not convince me, compare these and recommend one:

1. **My own video of a real campfire**, filmed at night from a tripod, used as the flame layer or as the whole scene.
2. A simulation made in EmberGen, exported as VDB and rendered in this same scene.

Update `docs/CAMPFIRE_LOG.md` after every step, with what was tried and rejected.
