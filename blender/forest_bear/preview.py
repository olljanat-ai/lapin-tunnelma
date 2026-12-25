"""Stage 2: the bear's movement without the forest. The camera follows it. Few samples, only for judging the movement.

./tools/win/blender.ps1 blender/forest_bear/preview.py --folder move_01 [--frames 25 855] [--every 1]

Reads cache/motion.npz (move.py). Writes out/<folder>/NNNN.png; frames that exist are skipped. The dark spots are the planned prints.
"""
import math
import os
import sys
import time

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
text = open(os.path.join(here, "stills.py"), encoding="utf-8").read().rstrip()
still = {"__file__": os.path.join(here, "stills.py"), "__name__": "still"}
exec(compile(text[:-len("main()")], "stills.py", "exec"), still)   # its functions, without running it
from bear import Bear  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
folder = os.path.join(here, "out", args[args.index("--folder") + 1])
os.makedirs(folder, exist_ok=True)
a, b = (int(v) for v in args[args.index("--frames") + 1:args.index("--frames") + 3]) if "--frames" in args else (25, 855)
wanted = [f for f in range(a, b + 1, int(args[args.index("--every") + 1]) if "--every" in args else 1)
          if not os.path.exists(os.path.join(folder, f"{f:04}.png"))]
if "--sheet" in args:                                            # --sheet name: the drawn frames of --frames and --every in one picture
    files = [os.path.join(folder, f"{f:04}.png") for f in range(a, b + 1, int(args[args.index("--every") + 1]))]
    tiles = []
    for name in files:
        image = bpy.data.images.load(name)
        p = np.empty(960 * 480 * 4, np.float32)
        image.pixels.foreach_get(p)
        tiles.append(p.reshape(480, 960, 4)[:, 100:860].reshape(240, 2, 380, 2, 4).mean((1, 3))[::-1])
    while len(tiles) % 5:
        tiles.append(np.ones((240, 380, 4), np.float32))
    p = np.concatenate([np.concatenate(tiles[i:i + 5], 1) for i in range(0, len(tiles), 5)])[::-1]
    out = bpy.data.images.new("sheet", p.shape[1], p.shape[0])
    out.pixels.foreach_set(np.ascontiguousarray(p, np.float32).ravel())
    out.filepath_raw, out.file_format = os.path.join(here, "out", args[args.index("--sheet") + 1] + ".png"), "PNG"
    out.save()
    raise SystemExit(0)
motion = np.load(os.path.join(here, "cache", "motion.npz"))
bones, body, prints = motion["bones"], motion["body"], motion["prints"]
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
begin, scene = time.time(), bpy.context.scene
bear = Bear(60000)
bear.hair.data.attributes["radius"].data.foreach_set("value", (bear.h_radius * 2.5).astype(np.float32).ravel())
nodes, link = bear.hair.data.materials[0].node_tree.nodes, bear.hair.data.materials[0].node_tree.links.new
nodes.clear()                                                    # a simpler material is faster
s, tint = nodes.new("ShaderNodeBsdfPrincipled"), nodes.new("ShaderNodeAttribute")
tint.attribute_name = "tint"
s.inputs["Roughness"].default_value, s.inputs["Specular IOR Level"].default_value = .9, .05
link(tint.outputs["Color"], s.inputs["Base Color"])
link(s.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])

height = still["one"]["snow_height"]()
xs, ys = np.meshgrid(np.arange(-16, 16, .03), np.arange(10.5, 21, .03))
zs, dark = still["press"](height, [(p[0], p[1], p[2], still["LONG"][int(p[3])], still["WIDE"][int(p[3])], p[4]) for p in prints])(xs, ys), height(xs, ys)
h, w = xs.shape
i = np.arange(h * w).reshape(h, w)
snow = bpy.data.meshes.new("snow")
snow.from_pydata(np.stack([xs, ys, zs], 2).reshape(-1, 3).tolist(), [],
                 np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], 2).reshape(-1, 4).tolist())
snow.shade_smooth()
shade = np.clip((dark - zs) / .06, 0, 1)[..., None]
colour = np.array([.60, .66, .74]) * (1 - .45 * shade)
c = snow.attributes.new("tint", "FLOAT_COLOR", "POINT")
c.data.foreach_set("color", np.concatenate([colour, np.ones((h, w, 1))], 2).astype(np.float32).ravel())
snow.materials.append(bear.surface("white", rough=.8, tint=True))
scene.collection.objects.link(bpy.data.objects.new("snow", snow))
world = bpy.data.worlds.new("day")
scene.world = world
back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
back.inputs[0].default_value, back.inputs[1].default_value = (.70, .80, 1, 1), .6
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle, sun.rotation_euler = 2.2, math.radians(25), (math.radians(38), math.radians(-22), 0)
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
for o in (sun, camera):
    scene.collection.objects.link(o)
scene.camera = camera
camera.data.type, camera.data.ortho_scale = "ORTHO", 3.6
camera.rotation_euler = (math.radians(77), 0, 0)                 # looks down more than in the forest, so that the feet are seen
scene.render.engine = "CYCLES"                                   # Eevee does not show this fur
scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.max_bounces = "GPU", 10, True, 4
scene.render.use_persistent_data = True
scene.view_settings.view_transform = "Standard"
scene.render.resolution_x, scene.render.resolution_y = 960, 480
scene.render.image_settings.file_format = "PNG"
k = np.ones(31) / 31                                             # the camera does not follow small movements
middle = np.stack([np.convolve(np.pad(body[:, j], 15, mode="edge"), k, "valid") for j in range(3)], 1)
print(f"built in {time.time() - begin:.0f} s, {len(wanted)} frames", flush=True)
begin = time.time()
for f in wanted:
    bear.apply(bones[f - 1].astype(float))
    x, y, z = middle[f - 1]
    camera.location = (x - .1, y - 11, z + .55 + 11 * math.tan(math.radians(13)))
    scene.render.filepath = os.path.join(folder, f"{f:04}.png")
    bpy.ops.render.render(write_still=True)
print(f"{len(wanted)} frames, {(time.time() - begin) / max(len(wanted), 1):.2f} s each")
