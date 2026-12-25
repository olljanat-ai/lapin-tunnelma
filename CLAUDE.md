# Lapin Tunnelma

Free, offline Google TV / Android TV app with Lapland mood scenes. The UI is in English (default) and Finnish, chosen by the device language.
No ads, no tracking, no permissions, no network. MIT license.

## Current state

- Written without the Android SDK: the code was type-checked against hand-written stubs only.
  **It has never been compiled with Gradle or run on a device.** Your first job is to make it build.
- Scenes ready: Revontulet (`aurora_lake`), Tuli (`fire_far` campfire) and Lumisade (`snowfall`).
- Scenes still to make are specified in `docs/SCENES.md`.

## First session

1. Run `sh ./gradlew assembleDebug` (JDK 17+, Android SDK platform 36). Fix what fails.
   The Android Gradle Plugin (8.13.0) and Gradle (8.13) must be a compatible pair.
2. Install on a TV or a Google TV emulator: `adb install -r app/build/outputs/apk/debug/app-debug.apk`.
3. Check by hand: every scene and variant plays; the video loop has no black frame or long hitch;
   music started in another app keeps playing and obeys play/pause; each menu row works; Back closes the menu,
   then exits; Home and return resumes; the sleep timer fades out, stops the music and exits; the clock changes corner.
4. Report what you tested and what you could not.

## Code

- `Scene.java`: the list of scenes. Adding one is one or more videos in `res/raw`, a string and one line.
- `MainActivity.java`: screen, remote keys, settings menu.
- `VideoLoop.java`: gapless video loop on MediaCodec. MediaPlayer's own looping showed a clear jump.
- No sound: the user plays music in another app. Do not take audio focus, except when the sleep timer ends to stop it.

Remote: left/right scene, up/down variant, OK menu, media keys go to the music app, Back close or exit.

## Rules

- Framework classes only. Do not add AndroidX, Compose, ExoPlayer or analytics without asking.
  If `VideoLoop` visibly hitches on a real TV, propose Media3 ExoPlayer and ask first.
- Never add ads, tracking or the INTERNET permission.
- All user-visible text goes in both `res/values/strings.xml` (English, the default) and
  `res/values-fi/strings.xml` (Finnish). Add no hard-coded text.
- Keep text at least 48 dp from the sides and 27 dp from the top and bottom (TV overscan).
- `applicationId` is `fi.lapintunnelma.tv`. Do not change it, and never change a published scene id.
- Media: only what this repo generates, or material whose license allows it. Record every outside
  source and its license in `docs/CREDITS.md`. No copyrighted music or film material.
- Never commit signing keys or passwords.
- The Play bundle's simple upload limit is 200 MB. Media is about 168 MB now, and the lynx takes the rest (196 MB), so nothing more fits:
  a new video needs the asset pack in `docs/ASSET_PACK.md` first. Videos are kept in GitHub Releases, not in git: follow `docs/MEDIA.md`.

## Next big step: Blender

The user finds the generated scenes a little artificial and has chosen Blender with Cycles for new and
replacement scenes. Read `docs/BLENDER.md` first. Real footage filmed by the user is also welcome, above
all for fire and sauna. Replace one scene at a time, and only after the user has compared it on the TV.

## Making a scene

Videos: `docs/BLENDER.md`. Encoding settings: `tools/render/README.md`. Putting a finished video in the
app: `docs/MEDIA.md`. Work on one scene at a time: draw 2 or 3 stills, look at
them, improve, and only then render the full loop. Show the stills to the user before moving on.
