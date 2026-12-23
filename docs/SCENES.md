# Scenes

Every scene: 1920x1080, 30 fps, exactly 30 seconds, a seamless loop, H.264, no audio track, at most
20 MB. Sound is a separate 30-second WAV (48 kHz, stereo, 16-bit, plain 44-byte header).

| # | Finnish name | id | Status |
|---|---|---|---|
| 1 | Revontulet | `aurora` | Ready |
| 2 | Takkatuli | `fire` | Ready: Perinteinen, Ajopuu, Revontulten värit, Sateenkaari |
| 3 | Lumisade | `snowfall` | To do |
| 4 | Kynttilät | `candles` | To do |
| 5 | Sade mökin ikkunassa | `rain` | To do |
| 6 | Kesäyön järvi | `summer_lake` | To do |
| 7 | Saunan kiuas | `sauna` | To do, hardest |

## 3. Lumisade
Blue dusk in a snowy spruce forest. Slow, large flakes in at least four depth layers, the near ones
soft and out of focus. Trees can reuse `spruce()` from `aurora.c`. Each flake must fall a whole number
of screen heights and sway a whole number of times per loop. Sound: almost silent, very soft wind.

## 4. Kynttilät
Three to five candles on a dark windowsill, snow falling outside, warm light flickering on the sill
and glass. The solver in `fire_classic.c` gives a flame, but a candle needs a calm teardrop shape.
Sound: near silence with a rare soft crackle.

## 5. Sade mökin ikkunassa
Drops and trails on glass, a blurred dark forest behind, a warm lamp reflected from inside. Drops
should refract the background. Sound: rain on a roof, broadband, no hum.

## 6. Kesäyön järvi
Midnight sun low over a still lake, drifting mist, small ripples, birch or spruce shore. Slow and
bright pink-gold, not dark. Sound: light water and a distant bird now and then.

## 7. Saunan kiuas
Close-up of dark rounded stones on a wood-burning stove, glow from below, slow steam. Every half
minute or so a splash of water would be ideal, but steam must still loop. Test stills early: if the
stones or steam look artificial, ask the user before spending more time.

## Ideas for later
Nuotio (campfire by a lake), Tykkylumi (snow-laden trees in blue light), Ruska (autumn fell),
Tähtitaivas (starry sky). An English version. 4K. Drawing scenes live in OpenGL instead of video,
which would remove the size limit and make 30-second loops unnecessary.
