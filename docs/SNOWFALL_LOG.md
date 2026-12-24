# Snowfall log

Realistic forest in `blender/snowfall`, meant to replace the `snowfall` video.

**Current stage: 0, waiting at STOP 1.** Nothing is accepted and nothing has been rendered.

## Stage 0: assets (2026-12-24)

Checked by reading files only; nothing was opened in Blender.

- In place: `spruce_tall`, `snow_02` (4K), `snow_010a`, `snow_nodes`, all under `blender/aurora_lake/assets/`, and the
  eight trees T1-T6, Y1, Y2 in `blender/aurora_lake/cache/trees/`.
- Missing: `blender/shared/`, `blender/snowfall/` and so any reference photos, `docs/AURORA_PROMPT.md`, `docs/MEDIA.md`.
- The tree files point to the textures in `aurora_lake/assets/spruce_tall/` with absolute paths, because `trees.py` saves
  them so. Shared copies must be pointed to the shared textures.
- T3 and T6 have the thin bought snow and much visible green: too little snow for this scene, except far away.
- The GPU was idle at 12:05 (0 of 6141 MB). `nvidia-smi` works when run alone.
- PowerShell was refused for file listings, process lists and looking for gcc and ffmpeg, so those are not checked.

Memory estimate (not measured), from 0.13 GB for each million triangles in `AURORA_LOG.md`: six reused trees about
2.1 GB, two new near trees 1.3 GB, ground 0.3 GB, textures and 4K buffers 1-1.5 GB. Together about 4.7-5.2 GB of 6 GB.
Known for comparison: the aurora scene, with eight trees and about 1,950 copies, fits at 3840x2160.

## Plan proposed at STOP 1

- Reuse T1, T2, T4, T5, Y1, Y2. Make two new near trees with heavier, finer snow, about 5 million triangles each.
- Haze from the distance map, not a volume: no noise and no extra GPU memory.
- Open question: combining tool in C, as asked, or in Python like the aurora scene.
