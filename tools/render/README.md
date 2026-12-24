# Renderers

New videos are made in Blender: see `docs/BLENDER.md` and `blender/<scene>/`. What is left here makes the
sounds, and the falling snow in front of the Blender forest.

| Program | Makes |
|---|---|
| `snowfall_real.c` | the frames of `snowfall.mp4`, from the forest of `blender/snowfall`. Encoding: `docs/SNOWFALL_LOG.md` |
| `snowfall_hare.c` | the frames of `snowfall_hare.mp4`: the same, with the hare of `blender/forest_hare`. See `docs/HARE_LOG.md` |
| `snowfall.c` | the old snowfall video of `media-v1`, no longer used |
| `sound_fire.py` | `fire_crackle.wav` |
| `sound_wind.py` | `wind.wav` |
| `sound_snow.py` | `snow_hush.wav` |

The sounds need Python 3 with numpy and scipy. The C program needs gcc with OpenMP.

## Encoding settings for every video

From numbered PNG frames that start at 0001. The video has no sound track.

    ffmpeg -framerate 30 -start_number 1 -i <frames>/%04d.png \
      -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709" \
      -an -c:v libx264 -profile:v high -level 4.1 -preset fast -crf 19 -maxrate 5M -bufsize 10M -g 60 \
      -movflags +faststart <name>.mp4

## How the loops stay seamless

- Procedural motion: every moving term completes whole cycles in 900 frames.
- Simulated fire: frames from before the start are kept and blended in near the end, one layer at a time.
- Sound: filtered with a circular FFT, so the last sample joins the first.

Check the seam: the difference between the last and the first frame must be about the same as between neighbours.
`blender/campfire/check_frames.py` does this for a folder of frames.
Keep sound energy below 150 Hz very low. An early fire sound had a rumble there that was heard as a hum.
