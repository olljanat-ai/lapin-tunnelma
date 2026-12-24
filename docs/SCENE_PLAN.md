# Common plan for new scenes

Used together with one scene file: `RAIN_PROMPT.md`, `SUMMER_LAKE_PROMPT.md`, `SAUNA_PROMPT.md`,
`STARS_PROMPT.md` or `RUSKA_PROMPT.md`. The scene file says what to make. This file says how. If they
disagree, follow the scene file.

**Stop and wait for my answer at every STOP. Never start the next stage without my clear yes.** Work on
one scene at a time.

Read first: `CLAUDE.md`, `docs/ASSETS.md`, `docs/BLENDER.md`, `docs/SCENES.md`, `docs/MEDIA.md`,
`tools/win/blender.ps1`, and the logs of finished scenes (`docs/*_LOG.md`). Use what they have taught us.

In this file, `<scene>` is the id in the scene file.

## Safety and assets

- The GPU has 6 GB and may be busy. Check with `nvidia-smi` before every render. If another render is
  running, do only work that needs no GPU, or stop and tell me. Never stop a render you did not start.
- I download assets by hand. Do not download or buy anything yourself. Do not install add-ons.
- Follow the rules in `docs/ASSETS.md`. Look there first, and add a row for every new asset.
- Add `assets/`, `cache/`, `out/`, `review/` and `reference/` under `blender/<scene>/` to `.gitignore`
  before anything else. Bought and royalty-free files must never be committed.
- Append objects from downloaded `.blend` files, and never enable their Python scripts.
- Photos in `reference/` are for looking at only. Never use them in the scene.
- Do not run any `modal` command.

## How a scene is made

Most of each picture does not move, so it is **rendered only once** in Blender (Cycles), and a C program
adds everything that moves, without the GPU:

1. Blender: still pictures as 32-bit EXR, split with light groups when light changes, and helper maps
   (depth, masks, reflection) as the scene file says. Built by `blender/<scene>/scene.py`, with fixed
   random seeds. Set `scene.cycles.device = 'GPU'`. Do not call `read_factory_settings` in it.
2. C: `tools/render/<scene>.c`, with OpenMP, like the other tools. It writes the finished frames.

Presets, 30 fps: `still` 1280x720, `mobile` 1280x720, `tv` 1920x1080, `tv4k` 3840x2160. **The app uses
`tv`.** Render the final still pictures at 3840x2160 and keep them, in tiles if the GPU runs out of
memory. The C program must look the same at every size. Do not make a 4K video unless I ask.

**Loop:** every movement completes whole cycles in the length of the video, 900 frames in the final.
Nothing may appear, vanish or jump inside the picture. Nothing striking may happen, because the same 30
seconds are seen for hours: no birds flying past, no shooting stars, no sudden splash.

## Stages

**Stage 0: assets.** List what is ready and what is missing. Render each new model alone, if the GPU is
free, and say if it looks real at the size it will have in the picture. Estimate GPU memory.
**STOP 1.** Show me the list, the pictures and your plan.

**Stage 1: stills.** Build in the order given in the scene file. After every change:

1. Render to `blender/<scene>/review/still_NN.png`. Never overwrite.
2. Open the picture, look at it, and zoom in on the most important parts. Compare with `reference/`.
3. Score every line of both checklists, here and in the scene file, from 1 to 5. Write down the weakest.
4. Fix that one point, render again and compare. Undo it if it got worse.

Common checklist:

- [ ] Looks like a photo, not like a game or a painting, also when zoomed in
- [ ] No copies, rows or repeating patterns can be noticed
- [ ] Everything touches the ground, with believable shadows
- [ ] Light has one clear, natural source, and the colours are not too strong
- [ ] Dark and smooth areas are clean: no noise, blotches or bands
- [ ] Calm composition that works on a TV and can be looked at for a long time

Continue until every line is at least 4, or for at most 10 rounds. Be honest: if it does not look real,
say so, and say whether another asset or a real photo would help more than further work.
**STOP 2.** Show me the best still, a zoomed-in part, your scores and what is still weak. Repeat until I
accept it.

**Stage 2: preview.** A 10-second loop with `mobile` (300 frames), at the real speed of movement. Compare
the last frame with the first: the step must be no bigger than between other frames. Look at evenly
spaced frames, and at some frames in a row, for flicker and jumps. Encode to
`blender/<scene>/review/preview_NN.mp4`, H.264, 30 fps.
**STOP 3.** Give me the path and tell me what to look at. I watch it on repeat on a TV. Fix what I report
and stop here again. Repeat until I accept it.

**Stage 3: sound.** A separate 30-second WAV loop: 48 kHz, stereo, 16-bit, plain 44-byte header, made by a
script `tools/render/sound_<name>.py` like the existing ones. An earlier sound had an unpleasant hum:
keep the share of energy below 100 Hz very small, and use no steady tones. Make it seamless. You cannot
hear it, so measure what you can, and tell me what to listen for. If a natural sound cannot be made this
way, ask me to record it or to find a CC0 recording.

**Stage 4: full video.** Estimate the time first, and ask if it is over 3 hours. Render the final still
pictures at 3840x2160 to `cache/final/`, tell me their size and remind me to back them up. Combine 900
frames at 1920x1080. Check for missing, black or damaged frames, and check the loop point. Encode with
the settings of the existing videos, compare with the original frames, and raise the bit rate only if
needed. Tell me the file size and the total of `res/raw`: the app must stay under 190 MB.
**STOP 4.** Show me the video and let me hear the sound with it.

**Stage 5: the app, only after I accept.** Add the files to `res/raw`, one line to `Scene.java` and the
name to `strings.xml`. Build, and let me test on the TV. Update `docs/SCENES.md`, `docs/CREDITS.md` and
`docs/ASSETS.md`. Do not commit, push or publish before I ask.

Keep `docs/<SCENE>_LOG.md` up to date: stage, what I accepted, settings that worked, what was rejected,
render times. If the session ends, continue from it.
