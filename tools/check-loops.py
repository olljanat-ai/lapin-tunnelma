"""Check encoded loops before publishing. See docs/MEDIA.md."""

import argparse
import json
import statistics
import subprocess
from fractions import Fraction
from pathlib import Path


def probe(path):
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_data_hash", "sha256", "-show_entries",
        "stream=codec_name,profile,level,width,height,pix_fmt,time_base,duration_ts,"
        "color_range,color_space,color_transfer,color_primaries,extradata_hash:packet=pts,flags",
        "-of", "json", str(path),
    ]))
    if len(data["streams"]) != 1:
        raise ValueError("expected a single video track and no audio")
    stream = data["streams"][0]
    expected = dict(codec_name="h264", profile="High", level=41, width=1920, height=1080,
                    pix_fmt="yuv420p", color_range="tv", color_space="bt709",
                    color_transfer="bt709", color_primaries="bt709")
    for key, value in expected.items():
        if stream.get(key) != value:
            raise ValueError(f"{key}: expected {value}, got {stream.get(key)}")

    packets = data["packets"]
    if len(packets) != 900 or "K" not in packets[0]["flags"] or packets[0]["pts"] != 0:
        raise ValueError("expected 900 packets starting with a keyframe at zero")
    tick = Fraction(stream["time_base"])
    # B frames can arrive out of presentation order.
    packets.sort(key=lambda packet: packet["pts"])
    if tick * stream["duration_ts"] != 30 or any(
            tick * packet["pts"] * 30 != i for i, packet in enumerate(packets)):
        raise ValueError("expected a continuous 30 fps timeline lasting 30 seconds")
    keys = [i for i, packet in enumerate(packets) if "K" in packet["flags"]]
    return stream["extradata_hash"], keys


def decode(path):
    # CI runs without NumPy. Check actual decoder output as well as the packet table.
    progress = subprocess.check_output([
        "ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-fps_mode", "passthrough",
        "-progress", "pipe:1", "-nostats", "-f", "null", "-",
    ], text=True)
    counts = [int(line[6:]) for line in progress.splitlines() if line.startswith("frame=")]
    if not counts or counts[-1] != 900:
        raise ValueError("could not decode all 900 frames")


def measure(path, keys):
    import numpy as np

    # Decode luma in display order. Keep only the endpoints and one previous frame.
    command = ["ffmpeg", "-v", "error", "-xerror", "-i", str(path),
               "-vf", "extractplanes=y", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    changes = []
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        first = previous = None
        while raw := process.stdout.read(1920 * 1080):
            if len(raw) != 1920 * 1080:
                raise ValueError("partial decoded frame")
            frame = np.frombuffer(raw, dtype=np.uint8).astype(np.int16)
            if previous is None:
                first = frame
            else:
                changes.append(np.abs(frame - previous).mean())
            previous = frame
    if process.returncode or len(changes) != 899:
        raise ValueError("could not decode all 900 frames")
    print(f"  adjacent median {statistics.median(changes):.4f}, max {max(changes):.4f}, "
          f"loop {np.abs(previous - first).mean():.4f}")
    if len(keys) > 1:
        steps = [changes[i - 1] for i in keys[1:]]
        print(f"  other keyframe transitions {min(steps):.4f} to {max(steps):.4f}")
    return first, previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, help="default: all MP4s in res/raw")
    parser.add_argument("--decode", action="store_true", help="verify decoded frame count with FFmpeg")
    parser.add_argument("--measure", action="store_true", help="decode and compare luma (FFmpeg and NumPy)")
    args = parser.parse_args()
    files = args.files or sorted((Path(__file__).resolve().parents[1] / "app/src/main/res/raw").glob("*.mp4"))
    if not files:
        parser.error("no MP4s found")
    snow = {}
    edges = {}
    for path in files:
        try:
            config, keys = probe(path)
            print(f"{path.name}: {len(keys)} keyframe(s)", flush=True)
            if path.stem.startswith("snowfall"):
                snow[path.stem] = config
            if args.measure:
                edges[path.stem] = measure(path, keys)
            elif args.decode:
                decode(path)
        except (ImportError, KeyError, ValueError, OSError, subprocess.CalledProcessError) as error:
            parser.error(f"{path}: {error}")
    if snow and "snowfall" not in snow:
        parser.error("include snowfall.mp4 when checking animal clips")
    for name in snow:
        if name == "snowfall":
            continue
        if snow[name] != snow["snowfall"]:
            parser.error(f"{name}: H.264 configuration differs from snowfall.mp4")
        if args.measure:
            start, end = edges["snowfall"]
            first, last = edges[name]
            print(f"{name}: into visit {abs(end - first).mean():.4f}, "
                  f"back to snowfall {abs(last - start).mean():.4f}")


if __name__ == "__main__":
    main()
