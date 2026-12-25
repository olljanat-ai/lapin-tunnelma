# Scenes

Every scene: 1920x1080, 30 fps, exactly 30 seconds, a seamless loop, H.264, no audio track, at most
20 MB. Scenes are silent: the user plays their own music.

| # | Finnish name | id | Status |
|---|---|---|---|
| 1 | Revontulet | `aurora` | Ready: Blender version (`blender/aurora_lake`) |
| 2 | Tuli | `fire` | Ready: Nuotio lumessa (`fire_far`) |
| 3 | Lumisade | `snowfall` | Ready: Blender version (`blender/snowfall`) |
| 4 | Sade mökin ikkunassa | `rain` | To do |
| 5 | Kesäyön järvi | `summer_lake` | To do |
| 6 | Saunan kiuas | `sauna` | To do, hardest |

## 3. Lumisade
Blue dusk in a snowy spruce forest. Slow, large flakes in at least four depth layers, the near ones
soft and out of focus. Trees can reuse the `spruces` listed in `docs/ASSETS.md`. Each flake must fall a whole number
of screen heights and sway a whole number of times per loop.

Ready: the forest is rendered once in `blender/snowfall`, and `tools/render/snowfall_real.c` adds the falling snow. A hare
or a reindeer with her calf visits now and then, and a bear at most once in 30 minutes. The four videos are 42 MB each, over the
usual 20 MB: at a lower bit rate the snow in the far forest turns mushy. It stays in Full HD: in 4K they would not fit in the app.
See `docs/SNOWFALL_LOG.md`, `docs/HARE_LOG.md`, `docs/REINDEER_LOG.md` and `docs/BEAR_LOG.md`.

## 4. Sade mökin ikkunassa
Drops and trails on glass, a blurred dark forest behind, a warm lamp reflected from inside. Drops
should refract the background.

## 5. Kesäyön järvi
Midnight sun low over a still lake, drifting mist, small ripples, birch or spruce shore. Slow and
bright pink-gold, not dark.

## 6. Saunan kiuas
Close-up of dark rounded stones on a wood-burning stove, glow from below, slow steam. Every half
minute or so a splash of water would be ideal, but steam must still loop. Test stills early: if the
stones or steam look artificial, ask the user before spending more time.

## Ideas for later
Tykkylumi (snow-laden trees in blue light), Ruska (autumn fell),
Tähtitaivas (starry sky). 4K. Drawing scenes live in OpenGL instead of video,
which would remove the size limit and make 30-second loops unnecessary.
