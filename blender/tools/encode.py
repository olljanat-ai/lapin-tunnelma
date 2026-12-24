"""Encode numbered frames (0001.png and so on) as H.264 at 30 fps with Blender's own encoder, and check the result.

./tools/win/blender.ps1 blender/tools/encode.py blender/campfire/out/preview_01 201 blender/campfire/review/preview_01.mp4
An existing video is never overwritten.
"""
import os
import sys

import bpy
import numpy as np

folder, count, target = sys.argv[sys.argv.index("--") + 1:][:3]
folder, count, target = os.path.abspath(folder), int(count), os.path.abspath(target)
if os.path.exists(target):
    sys.exit(f"Already exists: {target}")
names = [f"{i:04d}.png" for i in range(1, count + 1)]
missing = [x for x in names if not os.path.exists(os.path.join(folder, x))]
if missing:
    sys.exit(f"Missing frames: {missing}")


def pixels(image):
    data = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(data)
    return data.reshape(image.size[1], image.size[0], -1)[:, :, :3]


first = bpy.data.images.load(os.path.join(folder, names[0]))
width, height = first.size
scene = bpy.context.scene
editor = scene.sequence_editor_create()
strip = editor.strips.new_image("frames", os.path.join(folder, names[0]), 1, 1)
for name in names[1:]:
    strip.elements.append(name)
strip.frame_final_duration = count
scene.frame_start, scene.frame_end = 1, count
render = scene.render
render.resolution_x, render.resolution_y, render.resolution_percentage = width, height, 100
render.fps, render.fps_base = 30, 1.0
render.use_sequencer = True
scene.view_settings.view_transform = "Standard"  # keeps the colours of the frames
if hasattr(render.image_settings, "media_type"):
    render.image_settings.media_type = "VIDEO"
render.image_settings.file_format = "FFMPEG"
f = render.ffmpeg
f.format, f.codec, f.audio_codec = "MPEG4", "H264", "NONE"
f.constant_rate_factor, f.ffmpeg_preset, f.gopsize = "HIGH", "GOOD", 60
render.filepath = target
render.use_file_extension = False
bpy.ops.render.render(animation=True)

clip = bpy.data.movieclips.load(target)
print(f"video {tuple(clip.size)}, {clip.frame_duration} frames, {clip.fps:.2f} fps, {os.path.getsize(target) / 1e6:.1f} MB")
if clip.frame_duration != count or tuple(clip.size) != (width, height):
    sys.exit("The video does not match the frames")

# Read some video frames back and compare them with the pictures.
strip.mute = True
movie = editor.strips.new_movie("video", target, 2, 1)
render.image_settings.media_type = "IMAGE"
render.image_settings.file_format = "PNG"
for i in (1, count // 2, count):
    scene.frame_set(i)
    render.filepath = os.path.join(os.path.dirname(folder), "encode_check.png")
    bpy.ops.render.render(write_still=True)
    got = bpy.data.images.load(render.filepath, check_existing=False)
    want = bpy.data.images.load(os.path.join(folder, names[i - 1]), check_existing=True)
    print(f"frame {i}: average difference {np.abs(pixels(got) - pixels(want)).mean() * 255:.2f} of 255, "
          f"brightness {pixels(got).mean():.4f} against {pixels(want).mean():.4f}")
    bpy.data.images.remove(got)
