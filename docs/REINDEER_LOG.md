# Reindeer log

A reindeer mother and her calf that visit the snowfall scene: `docs/REINDEER_PROMPT.md`, made in `blender/forest_reindeer`.

## Stage 4: the app (2026-12-25)

**Finished:** accepted by the user (STOP 7). Commit `1e93287`, media `media-v5`.

The user was asked to test on the TV: two visits of each animal, both changes of file, changing the scene during a visit, music of another app,
and the softer forest. The answer was "Accepted", without details. A debug build cannot show the random choice, the limit of two in a row or the real times. A broken video file is not tested either.

The snowfall stays in Full HD (the user's decision). In 4K the three videos would not fit in the app: about 300-500 MB, an estimate.

- `Scene.rare` is a list: hare and reindeer. An empty list works as before.
- `VideoLoop` picks one at random for each visit, the same one at most twice in a row, also when the scene changes in between. Times as before.
- A file that cannot be opened, or has other settings, is left out. If one stops the player, the video starts again without that one only.
- A debug build never shows the same one twice in a row: the first visit after 15-20 s, the next 45-50 s after it, each at the next loop point.
- The log line `Rare video snowfall_reindeer` tells which one is played (`app.ps1 log`).

## Stage 3: full size, and how large the files may be (2026-12-25)

The user chose H.264 at 12 Mbit/s (STOP 6). The three `size_*_h264_12.mp4` files are the final videos: `snowfall.mp4`, `snowfall_hare.mp4` and
`snowfall_reindeer.mp4` of `media-v5`. The older, larger ones stay in `media-v4`. Frames: `snowfall_hare.exe <scene.bin> 1920 30 1.7 blender/forest_reindeer/out/final layers=blender/forest_reindeer/cache/visit_02`.
No new render: the layers are made at the scale of 3840x2160. Frames 1-30 and 871-900 are identical to those in `blender/snowfall/out/final`.

Test videos: `review/size_<snowfall|hare|reindeer>_<h264|h265>_<Mbit/s>.mp4`, all from the original frames. H.264 with the settings of the snowfall
(`-preset slow`, one keyframe), `-maxrate` and `-bufsize` in the same proportion. H.265: x265, 8 bit, Main 4.1, `-preset medium`, one keyframe, tag `hvc1`.

| Version | Three videos | All media | SSIM of the snowfall, 14-17 s | Step at the loop point, against its neighbours |
|---|---|---|---|---|
| H.264, 18 (now) | 197 MB | 224 MB | 0.982 | 1.28 |
| H.264, 14 | 148 MB | 175 MB | 0.976 | 1.33 |
| H.264, 12 | 127 MB | 154 MB | 0.973 | 1.38 |
| H.265, 9.5 | 107 MB | 134 MB | 0.966 | 1.5 |
| H.265, 8 | 90 MB | 117 MB | 0.962 | 1.6 |

- By eye, enlarged (`review/size_compare_forest.png`, `size_compare_reindeer.png`: original, 18, 14, 12, H.265 9.5, H.265 8): 14 is close to 18,
  12 a little softer, H.265 loses small flakes and twigs.
- H.265 with `-preset slow`, no SAO and weaker deblocking gained only a little (luma SSIM .957 to .960, H.264 at 12 has .965).
- H.265 on TVs: Google's format list has it from Android 5.0, on Android TV Main 4.1. The compatibility rules of Android 7.1 require only 720p of a TV and
  strongly recommend 1080p; those of Android 9 require 1080p of TVs with a hardware decoder. `minSdk` is 23. A TV without it would show the
  text `video_error` instead of the snowfall.
- Only the 135 MB aim speaks for H.265. H.264 at 12 leaves 36 MB below the limit of 190 MB, at 14 it leaves 15 MB.

## Stage 2: the visit in the forest, 1280x720 (2026-12-25)

Accepted by the user (STOP 5). Video: `review/visit_02_720.mp4`. No fresh-eyes review yet: agents are not allowed.

- `visit_01`: the mother walked through a low branch of the tree on the right at 24.4-26.4 s (x 10.9, y 15.6). `check_visit.py` does not look
  for that, so `check_middle.py --trees` measures it now. It knows only the sides of the trees that the camera sees.
- `visit_02`: `move.py` bends the path farther back from x = 6 m. Frames up to 620 are copied from `visit_01` (`--reuse`); the plan differs from
  frame 625 on. From the middle line of the body to the nearest branch: mother 0.52 m, calf 0.83 m. Mother seen 1.1-27.0 s, calf 3.0-28.5 s.

| Check of `visit_02` | Result |
|---|---|
| Frames 1-30 and 871-900 against the snowfall, before encoding | all 60 identical |
| Missing frames | none |
| Jumps in size and light, 5.5-24.3 s | mother at most 2.3 %, calf 4.3 % (a leg swings) |
| Antlers | cover changes 1.2 % from frame to frame (middle value), 12.6 % at most; steady by eye in eight frames in a row |
| Feet | slide 0.8 and 0.5 mm (middle value), 7.5 mm at most, less than half a pixel at 1280 |
| Middles of the two animals | 1.72 m apart at the least |
| Tracks | very faint from this low camera; the ground does not seem to heal itself (judged from stills) |

Weak: the coats are dark and rather grey, the shadows are soft, and the tracks can hardly be seen.

How to make it again, after `move.py`:

1. `Get-Content cache/visit_mother.txt | reindeer.exe model 0 320000 cache/visit_mother.rdr`, and the calf with `model 1 260000`.
2. `visit.py --folder visit_01 --ground`: the tracks, one minute.
3. `visit.py --folder visit_01 --frames 31 450 --part 1` and `--frames 451 870 --part 2` at the same time. 4.2 s a frame alone.
4. `snowfall_hare.exe <scene.bin> 1280 30 1.7 blender/forest_reindeer/out/visit_01 layers=blender/forest_reindeer/cache/visit_01`.
5. `forest_hare/check_visit.py` with the layers, these frames and `out/plain` (frames 1-30 and 871-900 without animals).

- Haze and hiding follow each animal's own distance, and each is blurred by its own movement.
- A print appears when its foot lands. Snow fills the tracks from 16.0 s, and they are gone at 28.9 s.
- Three small bursts of snow fly back from the hoof when the mother digs.

## Stage 2: movement without the forest (2026-12-25)

Accepted by the user (STOP 4). Preview: `review/move_01.mp4` (a camera that follows them, and the path from above).

- `move.py` plans every footfall on the ground first, and the body moves over the feet. `reindeer.c` got a longer input line with the place
  of each foot, the slope, the turn of the head, both ears and the tail. The short line gives the same poses as before (compared).
- `preview.py --check` measures the hooves of the finished models. `move_ground.py` is the snow surface for both scripts.

| Seconds | Mother | Calf |
|---|---|---|
| Seen | 1.1-27.0 | 3.0-28.7 |
| Stops | 10.6 | 10.9 |
| While standing | three strokes of a front hoof 11.5-12.9, eats from 13.3, small steps 14.0-15.1, lifts her head and listens 15.3 | raises its head, looks to both sides, smells the snow 13.8-14.8 |
| Walks on | 15.4 | 16.2, up to 1.5 m/s to catch up |

- Measured: feet slide 0.6 mm (middle value), 2.8 mm at most. Never fewer than two feet on the ground. Middles 1.68 m apart at the least;
  they would touch at about 1.35 m. Lower legs at most 1.19 times their length while seen; the accepted walk has about 1.15.
- Corrected: both stopped at the end of the path in view; two front feet in the air while digging; a front leg stretched on the steep slope
  (she now crouches there); a hind leg left behind 0.6 s after the stop; the heel dropped in one frame when a foot was lifted.
- Not made: snow flying from the hoof (comes with the forest), breathing (too small to see), breath steam, slower blinking of the eyes.
- The preview uses fast light, 40,000 thick hairs and no prints in the snow. It is only for judging the movement.

## Stage 1B: in the forest, stills (2026-12-25)

Accepted by the user (STOP 3), with Blender's pictures and not the program's own. `stills.py` makes the layers, `snowfall_hare.exe` (unchanged) draws the pictures.
Pictures in `review/`: `forest_02_in`, `forest_03_eat`, `forest_02_out`, each also as `_zoom` (4 times larger), and `forest_03_hide_zoom`.
The program's own animals in the same snow: `forest_03_own_eat`. No fresh-eyes review yet; the scores are the maker's own.

- `01`: feet hovered, because the prints were 7.5 cm deep and the animals sank 4.5 cm. Now 8.5 cm.
- `02`: when eating, the calf's head was behind its mother's rump. Moved back in `03`.
- The two animals are one layer. The layer has one distance, so `stills.py` cuts away what a tree hides, pixel by pixel.
- Hiding is tested only in `forest_03_hide_zoom` (calf behind the big tree on the left). Nothing hides them in the other three.
- Blender or own pictures: Blender's fit the blue light. The own ones are too brown and look pasted on, but show the snow on the back better.
  Compared in the eating still only, not blind, and at the same mean brightness.
- Own pictures: `Get-Content cache/eat_mother.txt | reindeer.exe 1200 900 -1.2 -0.1 2.4 0 320000 cache/own_mother.raw`, the calf the same way
  with `eat_calf.txt`, 260000 and `own_calf.raw`, then `stills.py --own`.

| Checklist | Score |
|---|---|
| Reindeer, mother and calf at once | 4 |
| Clearly a calf, about 70 % | 4 (70 % in metres; about 67 % in pixels when eating, as it stands farther away) |
| Size beside the trees | 4 |
| Light, colour, haze, sharpness | 4 (coat rather dark and grey, tail edge bright) |
| Feet in the snow, shadows, hiding | 3 (soft, weak shadows; prints hardly visible from this low) |
| Shadows on each other | not tested: they stand too far apart |
| Antlers clean | 4 (stills only; flicker can be seen first in stage 2) |

For stage 2: the slope at x -4.3 tilts the whole mother 14 degrees. The feet must follow the ground one by one instead.

## Stage 1A: both animals alone, still (2026-12-25)

Accepted by the user as good enough for now (STOP 2).

Pictures: `review/studio_06_*.png`. There was no fresh-eyes review: agents are not allowed.

### After the video (`studio_06`)

The user asked to look at `Porojen talviruokinta.mp4`. Stills from 43-49, 53-57, 122 and 139-145 s showed faults in `studio_04`:

- Coat: short, dense and smooth, not shaggy. Long hair only under the throat. Now 20-27 mm on the body, with hardly any tufts.
- Ears: small, round, woolly and pale, held out to the sides. They were large and pointed like a deer's.
- Feet: broad, with pale hair over most of the hoof. The inside of the legs is pale.
- Colour: soft changes, a dark stripe along the flank and a pale belly below it, white only round the tail, face light brown and dark
  only down the front.
- Antlers: smooth, rust-brown, not knobbly.
- Eating: front feet far apart, one in front and one behind.
- `studio_05` was a step on the way: dark throat beard (a comment had cut off its colour), nose like a black cap, smudge on the shoulder.
- Sizes: mother 1.61 m long and 0.99 m high, calf 70 % and 69 % of that. 320,000 and 260,000 hairs.
- For stage 2: when eating, the head stays at the ground and moves little, and the front feet take small steps past it.

Weak now: the eye is a flat dark disc, the muzzle has no visible nostril or mouth, one hind foot of each animal is dark and the other
three pale, and the snow on the back is thin. The list below is about `studio_04`, the version before the video.

### Before the video (`studio_04`)

How to make them: `reindeer.exe model` for each animal with the lines in `cache/look_mother.txt` and `cache/look_calf.txt` (standing,
eating, walking), then `studio.py --number NN`. 240,000 and 200,000 hairs. All seven pictures take about a minute, 48 samples.
`look.py` makes a sheet of the program's own pictures. The Blender script worked at the first try.

- Mother: shorter neck, head lower and 52 degrees down, straighter front legs when standing. Rump to nose fell from about 1.64 m.
- Measured with the hair: mother 1.61 m long and 1.01 m high at the highest hair, calf 1.13 and 0.70 m: 70 % and 69 %. She is about 6 %
  larger than the 0.95 m and 1.50 m of the photo.
- Calf: own face (shorter, larger eyes and ears), higher belly, slimmer, longer and greyer hair, single spikes. `studio_03` had a
  shorter body too, but that made it 62 % of the length, so it was taken back.
- Coat: hair hangs in tufts, more in some places. Uneven edge of the white rump, darker socks, no snow on the face. The hidden hair of the
  thigh is brown, so the pale mark on the flank is almost gone.
- Antlers: the left one is shorter and bent differently, uneven thickness, dark at the foot and pale at the points.
- Hair in Blender: colour to the power of 1.3, IOR 1.38, roughness .55. Without it the dark parts were grey.
- No thin places at the groin or neck in the three poses (fault 7).

Weak: close up, the eye is a flat dark disc and the lids hardly show; the face is too smooth and the nostril is a simple line. The snow on
the back is thin. The hooves are a little flat. A pale fold still shows in front of the thigh in `studio_04_walk.png`.
Fault 1, the light, is not judged yet: these pictures have studio light, not the light of the forest.

## Stage 0: skeleton, sizes and path (2026-12-25)

Accepted by the user (STOP 1): path A (across, left to right), and the calf stays at 70 %.

### The program

`tools/render/reindeer.c` builds and works here. `review/poses_01.png` shows the same animals as `docs/reindeer_from_code.jpg`, compared by
eye. The forest pictures of that file were not repeated: the program that put the animals in the forest is not in Git.
New: `reindeer bones out.txt` writes the parts of each pose, and `skeletons.py --number NN` draws them beside the photo.

Seen beside the photo of the walking female (`review/skeletons_mother_01.png`), to correct in stage 1A:

- The neck is too long, too thick and too level. The real one is thinner and slopes down, and the head hangs lower.
- Rump to nose is about 1.64 m in the code and 1.50 m in the photo.
- The back looked too low at the rump, but that was the sloping ground of the photo: about 0.88 m there, as in the code.
- Standing, both front knees are bent. In the photos they are straight.
- The calf has the outline of its mother, only smaller.

### Sizes

| | Mother | Calf (70 %) | Source |
|---|---|---|---|
| Shoulder hump | 0.95 m | 0.67 m | the prompt |
| Body depth | 0.47 m | 0.33 m | measured again from the photo of the walking female: 0.47 |
| Free height under the belly | 0.46 m | 0.32 m or more | the same photo: 0.46 |
| Rump to nose, walking | about 1.5 m | about 1.05 m | the same photo |
| One cycle of steps | 0.96 s | shorter | video, 121.9 s on, 12.5 pictures a second: 12 pictures, 0.96 s |

- Measured by eye, about 3 % exact. The ground slopes in the photo. The length of a step was not measured again.
- A real calf may be larger. Weights in northern Finland: 38-41 kg at 9-11 months, adult females about 64 kg (from the summary of a web
  search, the papers in Rangifer were not read). The cube root of 39/64 gives about 85 % in length.

### Path

`path.py --survey` (where trees hide the animals), `--tracks` (where the snow hides the tracks) and `--number NN` (drawings and times).
Pictures: `review/path_from_above_03.png` (red: the chosen path, square: where they eat, darker: outside the picture, blue: the rejected
plan B) and `review/sizes_in_forest_03.png` (4, 12.7 and 21.2 s). Numbers 01 and 02 show an older line for A.

- The drift on the right hides at most 35 % of the mother, so they cannot leave behind it. Only the large trees at the edges of the
  picture hide her, and the places where she is hidden are about 23 m apart.
- She walks 14.4-16 m away. When eating she is 157 px long with antlers and hind leg, and the calf 107 px.
- Rejected, B: in from the left, turn, and leave the same way.

| Seconds, at 1.3 m/s | Mother | Calf |
|---|---|---|
| First seen | 1.0 | 3.0 |
| Stops, eats | 10.2-15.2 | 10.5-15.7 |
| Last seen | 27.1 | 28.4 |

- It fits between the 30 first and 30 last frames that must equal the snowfall, with 0.6 s to spare.
- Tracks: the drift hides them from x = 1 to 5 m. On the open snow after it, x = 5.6 to 9.2 m, the calf makes the last ones at about 25 s,
  so they have 3-4 s to fill. Beside the tree on the right some are made until 27.4 s, partly behind branches: make them very faint or leave them out.
- An estimate: the speed changes at once, and the calf leaves 0.5 s after its mother.
