"""Simulate flames that rise from the charred parts of this pile, with the real logs in their way. Run pile.py first.

./tools/win/blender.ps1 blender/campfire/flames.py --res 96 --frames 60 --name test
Files: cache/<name>/data/fluid_data_0001.vdb and so on. Runs on the CPU.
"""
import argparse
import json
import math
import os
import random
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix

here = os.path.dirname(os.path.abspath(__file__))
p = argparse.ArgumentParser()
p.add_argument("--res", type=int, default=96)
p.add_argument("--frames", type=int, default=60)
p.add_argument("--loop", type=int, default=0, help="frames in the finished loop; simulate 60 more: 30 to settle, 30 to blend")
p.add_argument("--name", default="test")
p.add_argument("--fuel", type=float, default=1.0)
p.add_argument("--burn", type=float, default=0.60)
p.add_argument("--heat", type=float, default=2.4)
p.add_argument("--swirl", type=float, default=0.45)
p.add_argument("--speed", type=float, default=1.0, help="0.6 is slow motion: the same fire at 60 %% of its speed")
args = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
folder = os.path.join(here, "cache", args.name)
if os.path.isdir(os.path.join(folder, "data")):
    raise SystemExit(f"The folder is already there, choose another name: {folder}")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1, args.frames
SIZE = (1.15, 1.0, 1.5)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, SIZE[2] / 2 - 0.02))
domain = bpy.context.object
domain.scale = SIZE
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
modifier = domain.modifiers.new("fluid", "FLUID")
modifier.fluid_type = "DOMAIN"
d = modifier.domain_settings
d.domain_type, d.resolution_max = "GAS", args.res
d.use_adaptive_timesteps, d.cfl_condition = True, 3.0
d.timesteps_min, d.timesteps_max = 1, 4
d.time_scale = args.speed
d.alpha, d.beta, d.vorticity = 0.3, args.heat, args.swirl
d.burning_rate, d.flame_smoke, d.flame_vorticity = args.burn, 0.2, 0.9
d.flame_max_temp, d.flame_ignition = 2.8, 1.3
d.use_dissolve_smoke, d.dissolve_speed = True, 20
for side in ("back", "front", "left", "right", "top"):
    setattr(d, f"use_collision_border_{side}", False)
d.use_collision_border_bottom = True
d.cache_directory, d.cache_type = folder, "ALL"
d.cache_frame_start, d.cache_frame_end = 1, args.frames
d.cache_data_format, d.openvdb_cache_compress_type = "OPENVDB", "BLOSC"

with bpy.data.libraries.load(os.path.join(here, "cache", "firewood.blend"), link=False) as (src, dst):
    dst.meshes = src.meshes
with open(os.path.join(here, "pile.json")) as f:
    places = json.load(f)
charred = []
for mesh in dst.meshes:
    if str(int(mesh.name[9:11])) not in places:
        continue
    matrix = Matrix(places[str(int(mesh.name[9:11]))])
    obj = bpy.data.objects.new("log", mesh)
    scene.collection.objects.link(obj)
    obj.matrix_world = matrix
    n = len(mesh.vertices)
    co, char = np.empty(n * 3, np.float32), np.empty(n, np.float32)
    mesh.vertices.foreach_get("co", co)
    mesh.attributes["wood_char"].data.foreach_get("value", char)
    m = np.array(matrix)
    world = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    charred.append(world[(char > 0.6) & (np.hypot(world[:, 0], world[:, 1]) < 0.33)])
    few = obj.modifiers.new("few", "DECIMATE")
    few.ratio = 0.06
    effector = obj.modifiers.new("fluid", "FLUID")
    effector.fluid_type = "EFFECTOR"
    effector.effector_settings.effector_type = "COLLISION"
    effector.effector_settings.surface_distance = 0.1
charred = np.concatenate(charred)

# Uneven patches of fuel. Some are strong and steady, others come and go.
rng = random.Random(19)
pick = np.random.default_rng(19)


def flow(place, size, fuel, period):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=size, location=place)
    obj = bpy.context.object
    obj.scale = (rng.uniform(0.7, 1.7), rng.uniform(0.7, 1.4), rng.uniform(0.5, 0.9))
    obj.rotation_euler = (0, 0, rng.uniform(0, 3.1))
    m = obj.modifiers.new("fluid", "FLUID")
    m.fluid_type = "FLOW"
    f = m.flow_settings
    f.flow_type, f.flow_behavior, f.surface_distance = "FIRE", "INFLOW", 0.5
    curve = f.driver_add("fuel_amount")
    a, b = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    slow, fast = args.speed / period, args.speed / (period * 0.37)
    if args.loop:  # whole numbers of waves, so that the fuel is the same again after the loop
        slow, fast = (max(1, round(w * args.loop / math.tau)) * math.tau / args.loop for w in (slow, fast))
    curve.driver.expression = (f"max(0, {fuel:.3f} * (0.60 + 0.55 * sin(frame * {slow:.7f} + {a:.2f})"
                               f" + 0.35 * sin(frame * {fast:.7f} + {b:.2f})))")


for place in charred[pick.choice(len(charred), 15, replace=False)]:
    flow(place.tolist(), rng.uniform(0.022, 0.045), args.fuel * rng.choice((0.5, 0.8, 1.2)), rng.uniform(5, 16))
for _ in range(9):  # the coal bed
    a, r = rng.uniform(0, 6.283), 0.31 * math.sqrt(rng.random())
    flow((r * math.cos(a), r * math.sin(a), 0.045), rng.uniform(0.025, 0.05), args.fuel * rng.uniform(0.4, 1.0), rng.uniform(7, 18))

bpy.context.view_layer.objects.active = domain
begin = time.time()
print("bake", bpy.ops.fluid.bake_all())
data = os.path.join(folder, "data")
files = sorted(os.listdir(data)) if os.path.isdir(data) else []
print(f"{args.frames} frames at {args.res}: {time.time() - begin:.0f} s, {sum(os.path.getsize(os.path.join(data, f)) for f in files) / 1e6:.0f} MB")
