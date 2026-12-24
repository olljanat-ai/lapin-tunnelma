# Snowfall log

Realistic forest in `blender/snowfall`, meant to replace the `snowfall` video.

**Current stage: 1, waiting at STOP 2** with `review/still_08.png`. Accepted so far: the tree plan (STOP 1) and a combining
tool in C. The user installed gcc 16.2 (WinLibs, UCRT) for it.

## Stage 1: stills (2026-12-24)

Run `trees.py N1` and `trees.py N2` (once, about 6 s each), `scene.py --preset still` (about 1 minute),
`prepare.py --preset still` (CPU), then `snowfall_real.exe` (0.2 s a frame at 1280x720). The build command is at the top of
`tools/render/snowfall_real.c`. Amount 0 gives the picture without snowfall.

What worked:

- Near trees N1 and N2: longer droop, thicker snow (radius 66-72 mm), 74 % of the open branches covered.
- Landscape rendered at twice the size and averaged down. Straight at 1280 the needles looked like black dots.
- Haze from the distance (clear to 14 m, 37 % left after 62 m more), and the sky added in `prepare.py`, both without the GPU.
- One very wide light from the brighter side of the sky (60 degrees wide): it shapes the drifts without shadow edges.
- Flakes: radius 8.5-22 mm, 0.6 for each cubic metre near and 3.2 from 20 m on, 0.5-1 m/s. 389,000 flakes.
- Far flakes fall less than the height of the picture in one loop, so equal flakes follow each other at the distance fallen.
- 20 flakes followed through a 30 s loop (with the smaller flakes of `still_03`): none wraps inside the picture, loop
  error 0.000 px. To be repeated in stage 2.

Tried and rejected:

- `still_01`: far too light, like a pale morning, and an empty ground.
- `still_03`: flakes of 3-9 mm in the colour of the trees could not be seen. Pale outline around trees, because the haze
  counted the open sky in edge pixels as 400 m away.
- `still_05`, `still_06`: flakes at 74-80 % of the sky's light look like dust. Now 88.5 %.
- `still_07`: the sky was greyish next to the old video.

Scores of `still_08`: trees 4, one model hidden 4, soft snow 4, ground 4, haze 4, light 4, flakes look like snow 3 against the
sky and 4 elsewhere, hidden by trees 4, clean dark areas 4, mood 5.
Weak: hardly any snowfall is seen in the sky, because flakes must be darker than it; the snow of the nearest left tree is a
little smooth and lumpy; the snow is greyer than the sky; the drifts in the middle are a little alike.

Not tested: GPU memory and time at 3840x2160.

## Stage 0: assets (2026-12-24)

- Shared copies made by the user in `blender/shared/assets/`: `spruce_tall`, `Snow`, `snow_02`, `snow_010a`, `spruces`.
- No reference photos.
- The textures are packed in the tree files. Blender's "Unable to pack file" messages are harmless.
- T3 and T6 have the thin bought snow and much visible green, so they are not used here.
- In "don't ask" mode only the commands listed in the settings work, one at a time and with plain `nvidia-smi`.
