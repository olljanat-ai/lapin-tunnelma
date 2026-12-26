# Videos

The videos are **inside the app**, but **not in git**. They are stored in GitHub Releases named
`media-v1`, `media-v2` and so on. Two small text files in git say which ones belong to this version of
the app: `media.version` (the release) and `media.sha256` (a checksum of every file).

GitHub Actions runs `tools/fetch-media.sh` before the build. It downloads the files to
`app/src/main/res/raw`, checks them and stops if something is wrong or the total is over 190 MB
(Google Play's limit for the app is 200 MB).

The app has no sounds. Releases up to `media-v4` also hold old `.wav` files, which are not downloaded. If a computer
still has them in `res/raw`, delete them there.

## Move the current media out of git, once

1. `./tools/win/media.ps1 publish media-v1`
2. Add the line `app/src/main/res/raw/` to `.gitignore`.
3. `git rm -r --cached app/src/main/res/raw` (removes them from git, keeps them on the computer).
4. Commit, together with `media.version` and `media.sha256`. Push, and check that the build passes.

Old copies stay in the git history. Leave them: rewriting history is not worth the risk.

## Add or replace a video

1. Copy the accepted video over the old one in `app/src/main/res/raw`, with the same name. A new name
   also needs a line in `Scene.java`. Use small letters, digits and `_` only.
2. Test the app on the TV: `./tools/win/app.ps1 build`, then `install`.
3. `./tools/win/media.ps1 publish media-v2` (always the next number, never the same again).
4. Commit `media.version` and `media.sha256`, and push.

On a new computer: `./tools/win/media.ps1 fetch`.

## Encode the seven 30-second loops

Use the original render outputs listed in `tools/encode-loops.py` and FFmpeg with libx264.
The campfire input is the full 900-frame, 1080p cloud master. The other scenes use
numbered PPM or PNG files. The app's compressed MP4s are unsuitable as source masters.
Use a fresh destination folder. Add `--blender /path/to/blender` to read another
checkout's render folders without changing them.

    python tools/encode-loops.py snowfall build/loops
    python tools/encode-loops.py fire build/loops
    python tools/encode-loops.py aurora build/loops
    python tools/check-loops.py --measure build/loops/*.mp4

In PowerShell the last command is
`python tools/check-loops.py --measure (Get-ChildItem build/loops/*.mp4).FullName`.
Check all seven files together. Rate control can produce slightly different file sizes
and checksums across runs. Keep the exact set that passed review for publication.

## Check the encoded loops

After fetching the videos or preparing a new set, run from the project root:

    python tools/check-loops.py
    python tools/check-loops.py --measure

The first command needs Python 3.8+ and ffprobe. It checks the current 1080p H.264 format,
the first keyframe, the full 30-second presentation timeline and the absence of other tracks.
It compares the AVC configuration of each snowfall visitor with the base clip because
`VideoLoop` switches files without reconfiguring the decoder. This byte comparison is stricter
than the player's comparison of the extracted codec data.

The second command also needs NumPy installed and FFmpeg 5.1+ on PATH. It decodes every frame and prints
mean absolute luma differences in 8-bit levels. Compare the loop and visitor transitions with
ordinary steps and other keyframes. These numbers guide visual inspection. A local jump can
hide in a full-frame average, and a keyframe can change fine texture across the whole picture.
See [the scene review](SCENE_REVIEW.md) for measurements and TV checks.

Both commands accept explicit MP4 paths. Include `snowfall.mp4` when testing a visitor.
They inspect the supplied files only. Use the fetch or checksum step above to verify membership.

Both GitHub builds run `sh tools/check-playback.sh` after fetching the pinned media.
It tests recovery and rapid scene changes on the host JVM and runs `--decode` to verify
all 900 frames per file with FFmpeg. It needs no NumPy or Android SDK.

## Rules

- `publish` puts files on the internet. Ask the owner before running it, every time.
- Upload only finished videos. Never upload downloaded or bought 3D models, textures,
  `.blend` files or original photos.
- Never delete or change an old `media-vN` release: old versions of the app are built from them.
- Total close to 190 MB: first try a lower bit rate. If that is not enough, propose Google Play's asset
  packs. Do not add downloading from the internet to the app without asking.
