# The second visitor in Lumisade: a reindeer mother and her calf

A female reindeer (*Rangifer tarandus*, "vaadin") and her calf ("vasa") walk out of the forest into the clearing, stop to
eat, and walk on. The calf follows its mother. **Both move.** It is made in the same way as the hare, and is one more rare
video beside it: `snowfall_reindeer.mp4`. No menu row, text or sound.

`snowfall.mp4` and the hare's picture are not changed. **Stop and wait for my answer at every STOP. Never start the next stage
without my clear yes.** No commit, push, publishing, downloads or add-ons without asking.

Read `CLAUDE.md`, `docs/HARE_LOG.md`, `blender/forest_hare/`, `tools/render/snowfall_hare.c`, `docs/ASSETS.md`,
`docs/MEDIA.md`, `Scene.java` and `VideoLoop.java` first. **Reuse the hare's tools.** Where a script is only for the hare, move the
common part to a shared file or copy it to `blender/forest_reindeer/`. The hare video must still come out the same. Keep a log in
`docs/REINDEER_LOG.md`. Check with `nvidia-smi` before every render, and never stop a render you did not start.

## The animals are made by us

No bought or downloaded model. **Both animals already exist as code: `tools/render/reindeer.c`.** It joins cones into a body, grows
real hairs on it, lets the bones carry the hairs, and draws the picture hair by hair. `docs/reindeer_from_code.jpg` shows walking,
eating and a test in the forest. **Improve this program. Do not build the animals again from nothing.**

It needs only the processor, so work on it **while the graphics card is busy**. Use fewer threads than the processor has if a
Blender render is running. It took about 2 seconds a frame on two cores at three times the final size. Build it like
`snowfall_hare.c` (OpenMP, `-O3 -ffast-math`):

    reindeer W H x0 y0 width_m yaw hairs out.raw      each input line is one frame:  calf(0/1) time_s distance_m walk(0-1) head_down(0-1)

The output is float RGBA, linear, not multiplied by alpha. Draw at three times the final size and reduce it (multiply by alpha
first). `distance_m` is how far the animal has walked, and it drives the steps. Move the picture forward by exactly
the same distance, and the feet stay in place at any speed. `walk` changes softly from 1 to 0 when it stops. Keep `hairs` the same in all frames, about 170,000 at that size.

**The same animals in Blender.** The program also writes them as a model: skin, antlers, hooves and hairs, with a pose for each frame:

    reindeer model CALF hairs blender/forest_reindeer/cache/mother.rdr       (same input lines; CALF is 0 or 1)

`blender/forest_reindeer/reindeer_model.py` loads it (`Reindeer(path, name)`, `apply(frame, place)`), in the same way as `hare.py`. Run
alone it makes a test picture and a `.blend` file. `reindeer_data.py` does the moving without Blender. The model files were checked, but
**the Blender script has never been run in Blender**: expect small errors, and correct them. Hair thickness and colour also need tuning there.

- **While the graphics card is busy:** shape, colour, movement and timing, with the program's own fast pictures.
- **When it is free:** render the same animals in Blender in the forest's own light, with the hare's scripts. This is the way to the final
  video. It gives real light, shadows on the snow and hiding behind trees, which faults 1 and 2 need.
- If the program's own pictures win a blind comparison in the forest, use them instead. Show me both at STOP 3.
- Keep the `.rdr` files (about 65 MB each) and `.blend` files out of Git.

**Measured from the photo of a walking female**, scaled to 0.95 m at the shoulder hump: body depth 0.47 m, free height under the belly 0.46 m,
lower foreleg only about 7 cm wide with its fur.

**Measured from a video** (`Porojen_talviruokinta.mp4`, a dark female from the side at 121.9-123.9 s, 25 pictures a second):

| | Real animal | In the code |
|---|---|---|
| One full cycle of steps | 0.96 s, about 1.3 m/s | follows the distance |
| Length of a cycle | 1.31 shoulder heights, about 1.25 m | 1.18 m for a calmer walk, calf 1.22 x its size |
| Foot on the ground | front 66 %, hind 70 % of the cycle | the same |
| Order | hind foot, 0.29 cycles later the front foot of the same side, then the other side | the same |
| Hind foot | lands in or beside the print of the front foot | the same |
| Front leg | straight when it lands and when it leaves; bends sharply when it swings | the same |
| Head when walking | poll a little below the shoulder hump, face about 45 degrees down, almost still | the same |
| Eating | face almost upright, front feet apart, small steps while eating | no small steps yet |

`visit_example.py` shows the input lines for a short visit: walk in, stop, eat.

Measure these again yourself, and correct the code if you get something else. Other useful parts: a pale animal close to the camera at
53-57 s, eating at 43-48 s and 139-142 s (hooves and dewclaws are clear at 140 s), a standing female at 143-146 s.

Known faults, the worst first:

1. **Light:** one fixed light from above. Match the forest's sky light and shadow side, and make shadows from the real shape, not an oval.
2. **No depth yet:** my test did not hide the animals behind stalks and trees. No tracks, and feet are cut off by a straight line.
3. **Stopping:** all legs move to the standing pose at the same time. A real animal finishes the step, and then places one foot after
   the other. Starting again, digging with a hoof, turning and looking around do not exist. Turning also needs other views.
4. **Face:** no eyelids, nostrils or mouth, and the eye is too round and clean. The side of the head ends in too straight a line.
5. **Calf:** a scaled mother with small changes. It needs its own shape: shorter face, larger eyes, longer legs, softer coat.
6. **Flank:** a pale mark appears behind the ribs when the hind leg moves forward. **Antlers** are too smooth and too equal.
7. **In the Blender model** the hairs are not moved onto the skin of each pose, as the program does in its own pictures (`onto the skin
   of this pose`). Look for thin places at the groin and neck, and do the same in `reindeer_data.py` if they show.

- **Photos** go in `blender/forest_reindeer/reference/`, for looking at and measuring only. **They are other people's photos** (one is marked
  Paliskuntain yhdistys): never commit them, use their pixels, or copy one exactly. Check that `.gitignore` covers the folder.
- What they show: a hump at the shoulders, a dip in the back, neck low and level when walking. Dark back over a pale side, a dark line
  along the belly, white rump, long pale hair under the neck, dark face, brown legs. Snow stays on the back. Animals differ a lot.
- None of them clearly shows a calf beside its mother. Ask me for one if it is missing.
- **Videos**, if there are any in the folder: take frames with ffmpeg. For a walk seen from the side, write down when each hoof lands and
  lifts for at least three full steps, the length of a step in shoulder heights, how the hoof folds, and how the head, back and hips move.
  Change the timing in `gait()` and `pose()` to match, and show both beside each other, step by step. If the camera turns with the
  animal, measure against marks in the snow. Never copy frames or pixels into the app.
- Compare the outline with the photos at the same size and angle, and correct it by measuring, not only by eye.

## How to work: what makes it look real

- **Time is not limited.** Get a rough version working from end to end first. Then use most of the time for looking at it, zooming
  in, and correcting what looks worst. Do not stop because it is good enough to show. Work overnight if I say so.
- **A picky review by fresh eyes.** Before every STOP, a new agent that has not seen the work gets only the pictures and the
  references, and lists everything that looks computer-made. If agents are not allowed in the settings, write the pictures and the
  questions to `review/for_review.md`, and ask me to run the review in a new session.
- **Old against new, blind.** Keep a change only if the reviewer prefers it without knowing which is new.
- **Mistakes are what makes it real:** nothing straight, equal, clean or symmetrical. Snow on the back, wet and clumped hair, one
  shorter antler, a slightly uneven step, legs that sink to different depths.

## The picture

- Camera, forest, light and snowfall exactly as in `snowfall.mp4`.
- The path is **11-15 m** from the camera. At 13 m an adult is about 170 pixels long at 1920 px, and the calf about 115-120. They are larger
  than the hare, so faults show more.
- They come from behind the trees on the left and leave behind the trees or the drift on the right. Never just at the edge of the
  picture if a tree can hide them. Choose the path with the depth map, and show it to me as a drawing from above.
- The calf walks 1-2 body lengths behind or beside its mother, at the same distance from the camera or a little farther away. Never
  nearer than her: that makes it look larger. Leave a gap, so that both can be seen clearly. They must not melt into one shape.

**The visit, 30 seconds.** Change the times if the path needs it:

| Seconds | Mother | Calf |
|---|---|---|
| 0-1 | Not in the picture | Not in the picture |
| 1-7 | Walks in, calm | Follows, with shorter and quicker steps, and falls a little behind |
| 7-13 | Stops, lowers her head, digs in the snow with a front hoof and eats | Catches up, stops beside her, looks around with moving ears, then smells the same place |
| 13-18 | Lifts her head, listens, and walks on behind the trees | Starts a second later, takes a few quick steps to catch up |
| 18-30 | Only snowfall. Tracks fill slowly, and are gone by second 28 | |

## Stage 0: skeleton, sizes and path

1. A table of sizes from photos and measured sources, with the sources. Female about 0.9-1.0 m at the shoulder. **The calf is clearly
   smaller: 0.65-0.70 m at the shoulder, about 70 % of its mother in height and length.** Its back is at the level of her belly line
   or a little above it. Shorter face, thinner neck, slimmer body, longer legs in relation to the body.
2. Skeletons of both, standing, eating and in eight moments of a step, drawn by `reindeer.c` beside the photos.
3. The path from above, and boxes of the right size in the forest picture, so that I see how large they will be.

4. Build `reindeer.c` on this computer and repeat the pictures in `docs/reindeer_from_code.jpg`, so that we know it works here.

**STOP 1.** Show these and your plan.

## Stage 1A: both animals alone, still

- Fix faults 1 and 4-7 above. Winter coat: 3-5 cm on the body, long pale hair under the neck, short on face and legs.
  Colour from photos: grey-brown back, pale neck, sides and tail, dark face. The hair must follow the bones exactly.
- Mother: small, thin, slightly uneven antlers. Females keep them over the winter. Calf: no antlers, or short single spikes.
- Antlers are dull and bony, not shiny. Dark wet eyes and nose. Some snow on the back, not on the face.
- The two must not look like a large and a small copy of the same animal. Make the calf a little darker or greyer.
- Spend time according to the final size: good at twice the size in the video is enough.

**STOP 2.** Show both together from the side and half from the front, large and at final size. Repeat until I accept it.

## Stage 1B: in the forest, stills

Three pictures at 1920x1080 in `review/`: walking in, eating with the calf beside, and leaving. After each round, score from 1 to 5
and fix the weakest point:

- [ ] A Finn sees at once that they are reindeer, a mother and her calf
- [ ] The calf is clearly a calf at first sight: about 70 % of its mother's size in the finished picture, measured in pixels
- [ ] Their sizes are right beside the trees
- [ ] Light, colour, haze and sharpness are the same as in the forest at that distance
- [ ] Feet are in the snow, with contact shadows. Trees, stalks and drifts hide them correctly
- [ ] Each animal and its shadow fall correctly on the other one
- [ ] Thin antlers are clean against the dark forest: no flicker, gaps or pale edges

**STOP 3.** Show the pictures, zoomed-in parts and scores. Repeat until I accept it.

## Stage 2: movement

First without the forest, small, on a plain background. Measure the timing from videos of real reindeer:

- **Walk:** slow and heavy, about 1-1.3 m/s, with a small nod of the head. Feet stay in place on the ground and follow its shape.
  The calf has its own rhythm: never in step with its mother.
- **Between movements:** soft changes. An animal slows down over one or two steps, moves its weight, and only then stops.
- **Digging and eating:** two or three strokes of a front hoof, then the head goes down. A little snow flies back.
- **Small life:** ears turn separately, the tail flicks once or twice, breathing. Some breath steam only if it looks good when small.
- Never play a movement as a visible loop. Vary the speed and the head a little each time.

**STOP 4.** One preview of the whole visit without the forest, and the view from above.

Then the whole visit in the forest at 1280x720. Use the hare's checks (`check_visit.py`): sliding feet, jumps in place, light and
shadow, missing frames, and the same first and last 30 frames as in the snowfall before encoding. Also check that the animals do
not go through each other, the trees or the ground, and that thin antlers do not shimmer.

**Tracks** are deeper than the hare's and harder to fill in 10 seconds. Keep them shallow, and choose a path where a low rise hides
most of them. If it still looks like the ground heals itself, tell me and propose something else.

**STOP 5.** I watch it on the phone and TV. Repeat until I accept it.

## Stage 3: full video and size

Render as for the hare: 1920x1080, 30 fps, 900 frames, the same encoder settings, and identical codec data in all three videos.

**Size must be solved first.** Media is now about 160 MB of 190 MB. A third video of 67 MB does not fit, and a better campfire video
will also need room. Test these on the same frames, for all three snowfall videos, and show me the sizes and enlarged comparisons:

1. H.264 at 14 and 12 Mbit/s
2. H.265 (HEVC, 8 bit) at 8-10 Mbit/s. Check first which Android versions and TVs of this app can play it, and what the app would do on
   a device that cannot

All three must have the same format and quality, or the change from one to the other shows. Re-encode from the original frames, never
from a finished video. If frames are gone, make them again. Aim at **135 MB or less** for all media.

**STOP 6.** I choose from what I see on the TV. Then make the final videos.

## Stage 4: the app

- `Scene.rare` becomes a list: hare and reindeer. An empty list still works.
- Each visit picks one at random, but the same animal at most twice in a row. Times stay as they are: first after 3-5 minutes, then
  every 8-12 minutes. Do not add a separate timer for the reindeer.
- If one of the files cannot be played, the other visits and the normal video go on.
- The debug build shows both quickly, one after the other, so that they can be tested.

**STOP 7.** Test on the TV: at least two visits of each, both changes of file, and changing the scene during a visit. Tell me what you
could not test. After my yes, follow `docs/MEDIA.md`. Ask before publishing.

## Later, not now

A larger male could join them, or walk with Santa in a Christmas version. Do not make it now.
