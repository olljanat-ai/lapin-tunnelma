"""Encode local render masters into a staging directory. Never publish or replace app resources."""

import argparse
from pathlib import Path
import subprocess


SNOW = {
    "snowfall": "snowfall/out/final",
    "snowfall_hare": "forest_hare/out/final",
    "snowfall_reindeer": "forest_reindeer/out/final",
    "snowfall_fox": "forest_fox/out/visit_02",
    "snowfall_bear": "forest_bear/out/visit_01",
}


def frames(folder, extension):
    for number in range(1, 901):
        image = folder / f"{number:04d}.{extension}"
        if not image.is_file():
            raise FileNotFoundError(image)
    return ["-framerate", "30", "-start_number", "1", "-i", str(folder / f"%04d.{extension}"),
            "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
                   "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"]


def encode(target, source, options):
    # One closed GOP. Give the boundary extra bits without inserting internal keyframes.
    subprocess.run([
        "ffmpeg", "-n", "-v", "error", "-stats", "-xerror", *source, "-frames:v", "900",
        "-an", "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
        "-g", "900", "-keyint_min", "900", "-sc_threshold", "0", "-preset", "slow",
        "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709",
        "-movflags", "+faststart", *options, str(target),
    ], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", choices=["snowfall", "fire", "aurora"])
    parser.add_argument("destination", type=Path)
    parser.add_argument("--blender", type=Path, default=Path("blender"), help="folder containing render outputs")
    args = parser.parse_args()
    out = args.destination
    out.mkdir(parents=True, exist_ok=True)
    if args.scene == "snowfall":
        # All visitors must use identical H.264 configuration. Render the whole family together.
        for name, folder in SNOW.items():
            encode(out / f"{name}.mp4", frames(args.blender / folder, "ppm"), [
                "-b:v", "8.4M", "-maxrate", "22M", "-bufsize", "32M",
                "-x264-params", "zones=0,0,q=9/1,4,q=14/5,12,b=1.6/"
                                "887,894,b=1.6/895,898,q=14/899,899,q=9",
            ])
    elif args.scene == "fire":
        # Feed the final second through the temporal filter before frame 1. Discard
        # that warmup so the first frame sees the same history on every wrap.
        master = args.blender / "campfire/out/hd/campfire_full_hd.mp4"
        encode(out / "fire_far.mp4", ["-stream_loop", "1", "-i", str(master)], [
            "-vf", "trim=start_frame=870,hqdn3d=4:3:4:3,"
                   "trim=start_frame=30:end_frame=930,setpts=PTS-STARTPTS",
            "-crf", "17", "-maxrate", "5M", "-bufsize", "10M",
            "-x264-params", "zones=0,3,q=16/895,899,q=16",
        ])
    elif args.scene == "aurora":
        encode(out / "aurora_lake.mp4", frames(args.blender / "aurora_lake/out/final_02", "png"), [
            "-crf", "17", "-maxrate", "5M", "-bufsize", "10M",
            "-x264-params", "zones=0,3,b=2/896,899,b=2",
        ])


if __name__ == "__main__":
    main()
