# Moving to Blender

Decision (December 2026): new and replacement scenes are made in Blender with Cycles. The C renderers in
`tools/render` stay for reference until their scenes are replaced. Nothing here has been tried yet.

## Machine

- Linux, Ubuntu 24.04 LTS, with an NVIDIA RTX card (12 GB of memory or more, 24 GB is comfortable).
- 8 or more CPU cores, 32 GB of RAM, 100 GB of disk that survives stopping the machine.
- A recent NVIDIA driver (Blender 5 needs 535 or newer for OptiX), Blender LTS from blender.org,
  ffmpeg, git, GitHub CLI and Claude Code.
- No desktop is needed. Claude Code writes Python scripts and runs `blender -b --python scene.py`.
- A home PC with a suitable card works equally well. Android builds and TV installs are easier at home,
  because a cloud machine cannot reach a TV on the home network.

## First session on the machine

1. `nvidia-smi` shows the card. Render Blender's default scene in the background with Cycles and OptiX,
   and confirm in the log that the GPU is used, not the CPU.
2. Build a campfire still. Show it to the user before animating.
3. Time one final-quality frame, multiply by 900, and tell the user the hours and cost of the full loop.
4. Render a 10-second test. The user compares it on the TV with the current `fire_far.mp4`.

## Rules for scenes

- One folder per scene: `blender/<scene id>/scene.py`, and notes on assets used.
- Prefer building the scene in Python so it can be repeated. Save .blend files outside git.
- Render numbered PNG or EXR frames, never straight to video, so a stopped render can continue.
- Skip frames that already exist. Work in a disk that survives a stop.
- Loops: use motion that repeats exactly over 900 frames where possible. For simulated fire, simulate
  extra frames and cross-fade the end into the start.
- Encode with the settings in `tools/render/README.md`.
- Assets: CC0 (Poly Haven) or your own. Record each in `docs/CREDITS.md`. They keep their own license.
- **Stop the rented machine when a render finishes.** Agree a spending limit with the user first.

## Where files live

| What | Where |
|---|---|
| Code, Blender Python scripts, docs | Git |
| Finished app videos and sounds | GitHub Release `media-vN`, downloaded by a script |
| .blend files, textures, simulation caches worth keeping | Object storage, such as Cloudflare R2 |
| Rendered frames | Only on the machine; delete after the video is approved |

The app needs its media in `app/src/main/res/raw` when it is built. To move it out of git:

1. Create release `media-v1` with every file from `res/raw`, and commit a `media.sha256` list.
2. Add `tools/fetch-media.sh`, which downloads the release with `gh` and checks the list.
3. Run it before Gradle, also in `.github/workflows/build.yml` (set `GH_TOKEN`).
4. Add `app/src/main/res/raw/` to `.gitignore` and remove the files from git.

Do this before the first push if possible: files once committed stay in the history.
