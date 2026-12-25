# Handover: videos in an asset pack, and the bear's 30 minutes

For the session that takes this over. **Nothing below is applied, compiled or tested yet.** Read `CLAUDE.md`, `docs/MEDIA.md` and
`docs/BEAR_LOG.md` first. Delete this file when the work is done, and move what is still useful to `docs/MEDIA.md`.

## Why

The videos are 154 MB. With `snowfall_bear.mp4` (12 Mbit/s, about 43 MB) they are about 197 MB. Our limit is 190 MB, and Google Play's limit for
the base module is 200 MB. Google Play's help page gives 1.5 GB for one asset pack and 4 GB in total; an older guide says 1 GB for all install-time
packs. Either is enough, also for Aurora Lake in 4K and a better campfire. An install-time pack is installed with the app, so the app stays offline and
needs no new library or permission. The user has agreed: "switch to asset packs if needed".

## Needed from the user

1. **Permission.** The Gradle files, `tools/win/` and `.github/` are under `ask` in `.claude/settings.local.json`, and `media/` and
   `tools/fetch-media.sh` are not listed at all, so "don't ask" mode refuses them. Either use manual approval (safer), or the user adds these to
   `allow` and removes the same lines from `ask`. Claude may not edit that file. The last two also cover the release scripts and workflows.

   ```
   "Edit(/**/*.gradle)",
   "Edit(/media/**)",
   "Edit(/tools/**)",
   "Edit(/.github/**)"
   ```

2. **The bear model**, for the bear only, not for the asset pack: see `docs/BEAR_LOG.md`. Sketchfab needs a login.

## The change

All videos move to one pack, so that they stay in one folder: `media/src/main/assets/` instead of `app/src/main/res/raw/`.
`media-v5`, `media.version` and `media.sha256` stay as they are: the files are the same.

### Gradle

`media/build.gradle`, new:

```groovy
// The videos, as an asset pack that Google Play installs together with the app. See docs/MEDIA.md.
plugins { id 'com.android.asset-pack' }

assetPack {
    packName = 'media'
    dynamicDelivery { deliveryType = 'install-time' }
}
```

`build.gradle`:

```groovy
plugins {
    id 'com.android.application' version '8.13.0' apply false
    id 'com.android.asset-pack' version '8.13.0' apply false
}
```

`settings.gradle`: `include ':app', ':media'`

`app/build.gradle`, inside `android { }`. An APK has no asset packs, so the debug build takes the same folder as its own assets:

```groovy
    assetPacks = [':media']
    sourceSets { debug { assets.srcDirs += rootProject.file('media/src/main/assets') } }
```

`.gitignore`: add `media/src/main/assets/`. Keep the old line, so that old copies are never committed.

### App

`Scene.java`: `videos` and `rare` become `String[]` (`String...` in the constructor) with file names:

```java
new Scene("aurora", R.string.scene_aurora, new String[]{"aurora_lake.mp4"}, null),
new Scene("fire", R.string.scene_fire, new String[]{"fire_far.mp4"}, null),
new Scene("snowfall", R.string.scene_snowfall, new String[]{"snowfall.mp4"}, null,
        "snowfall_hare.mp4", "snowfall_reindeer.mp4"),
```

`VideoLoop.java`: a video is a `String` instead of an `int` everywhere (`resource`, `rareVideos`, `rareResources`, `rare`, `rareUsed`, `lastRare`),
with `null` instead of 0 for none, `.equals` instead of `==`, and `remove(video)` instead of `remove(Integer.valueOf(video))`. The file is opened with:

```java
try (AssetFileDescriptor source = context.getAssets().openFd(video)) {
```

`openFd` works only if the file is stored uncompressed. That is expected for `.mp4`, but check it (below). `MainActivity.java` needs no change.

### Scripts

- `tools/fetch-media.sh`: `raw=media/src/main/assets`. The size limit is no longer 190 MB: choose a new one, such as 1000 MB, and correct the text.
  The compiler no longer notices a missing video, so check it here:

  ```sh
  for f in $(grep -o '"[a-z0-9_]*\.mp4"' app/src/main/java/fi/lapintunnelma/Scene.java | tr -d '"'); do
      [ -f "$raw/$f" ] || { echo "Named in Scene.java but missing: $f" >&2; exit 1; }
  done
  ```

- `tools/win/media.ps1`: the same folder, limit and texts. `publish` still needs the user's yes every time.
- The user's computer has the videos in the old folder. After the change, `media.ps1 fetch` downloads them to the new one. Ask before deleting the old one.
- `tools/play/upload.sh` sends the bundle in one request of at most 15 minutes. The size limit of that request was not found: check it before relying on it.

### Documents

`CLAUDE.md` (media rule and `Scene.java` line), `docs/MEDIA.md`, `docs/BLENDER.md` and `docs/SCENE_PLAN.md` name the old folder and the 190 MB limit.

## Tests

1. The normal build passes (`assembleDebug`), and the debug APK has all videos in `assets/`.
2. `bundleRelease`: the videos are in the module `media` and not in `base`.
3. Install the release bundle with `bundletool` on an emulator in GitHub Actions, on Android 6 (`minSdk` 23) and a new version. The videos must be `Stored` in the
   APK of the pack (`unzip -v`), a picture of the screen must show the scene, and the log must not have `Cannot play video`.
4. On the TV: the debug build as before, then Google Play's internal test (`tv:qa`), which is the only complete test of the asset pack.

## The bear's 30 minutes

Add when `snowfall_bear.mp4` exists. The user's decision: **at most one visit in 30 minutes**. No timer of its own: the bear is one of the visitors, and
`chooseRare()` leaves it out for 30 minutes after a visit. That gives about one visit an hour.

- Remember the time of its last visit in a `static` field, like `lastRare`, so that changing the scene does not reset it.
- Leave out the bear first, and then the one that has come twice in a row, only if something else is left.
- If only the bear works and it may not come yet, nobody comes: `startNext()` must then play the normal video.
- Use a short time in a debug build, about 2 minutes, so that it can be tested.
- Closing the app completely forgets the time. Save it in the settings if the 30 minutes must hold there too.

## Waiting for the user, not part of this

The Aurora Lake 4K clip (`docs/AURORA_LOG.md`): the user compares it on the TV. Do not start the full video before the answer.
