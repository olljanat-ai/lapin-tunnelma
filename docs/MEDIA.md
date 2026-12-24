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

## Rules

- `publish` puts files on the internet. Ask the owner before running it, every time.
- Upload only finished videos. Never upload downloaded or bought 3D models, textures,
  `.blend` files or original photos.
- Never delete or change an old `media-vN` release: old versions of the app are built from them.
- Total close to 190 MB: first try a lower bit rate. If that is not enough, propose Google Play's asset
  packs. Do not add downloading from the internet to the app without asking.
