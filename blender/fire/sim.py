"""Simulate the flames and save them as OpenVDB files.

./tools/win/blender.ps1 blender/fire/sim.py --res 96 --frames 60 --name test
The files go to blender/fire/cache/<name>/data/fluid_data_0001.vdb and so on.
"""
import argparse
import math
import os
import random
import sys
import time

import bpy

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import logs  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--res", type=int, default=96)
p.add_argument("--frames", type=int, default=60)
p.add_argument("--name", default="test")
p.add_argument("--fuel", type=float, default=1.0)
p.add_argument("--vorticity", type=float, default=0.25)
p.add_argument("--burn", type=float, default=0.55)
p.add_argument("--buoyancy", type=float, default=2.2)
p.add_argument("--speed", type=float, default=1.0)
args = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1, args.frames

SIZE = (1.3, 1.3, 2.0)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, SIZE[2] / 2 + 0.01))
domain = bpy.context.object
domain.scale = SIZE
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
modifier = domain.modifiers.new("fluid", "FLUID")
modifier.fluid_type = "DOMAIN"
d = modifier.domain_settings
d.domain_type = "GAS"
d.resolution_max = args.res
d.time_scale = args.speed
d.use_adaptive_timesteps = True
d.cfl_condition = 3.0
d.timesteps_min, d.timesteps_max = 1, 4
d.alpha = 0.3                  # density buoyancy
d.beta = args.buoyancy         # heat buoyancy
d.vorticity = args.vorticity
d.burning_rate = args.burn
d.flame_smoke = 0.25
d.flame_vorticity = 0.5
d.flame_max_temp = 2.6
d.flame_ignition = 1.3
d.use_dissolve_smoke = True
d.dissolve_speed = 25
for side in ("back", "front", "left", "right", "top"):
    setattr(d, f"use_collision_border_{side}", False)
d.use_collision_border_bottom = True
d.cache_directory = os.path.join(here, "cache", args.name)
d.cache_type = "ALL"
d.cache_frame_start, d.cache_frame_end = 1, args.frames
d.cache_data_format = "OPENVDB"
d.openvdb_cache_compress_type = "BLOSC"

# Fuel comes from the coal bed and from burning patches on the logs, each flickering on its own.
rng = random.Random(7)


def flow(obj, fuel, period):
    m = obj.modifiers.new("fluid", "FLUID")
    m.fluid_type = "FLOW"
    f = m.flow_settings
    f.flow_type = "FIRE"
    f.flow_behavior = "INFLOW"
    f.surface_distance = 0.6
    f.use_initial_velocity = False
    curve = f.driver_add("fuel_amount")
    a, b = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    curve.driver.expression = (
        f"max(0, {fuel:.3f} * (0.72 + 0.38 * sin(frame / {period:.1f} + {a:.2f})"
        f" + 0.25 * sin(frame / {period * 0.37:.1f} + {b:.2f})))")


for i in range(16):
    angle, r = rng.uniform(0, 2 * math.pi), 0.27 * math.sqrt(rng.random())
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=2, radius=rng.uniform(0.028, 0.055),
        location=(r * math.cos(angle) * 1.15, r * math.sin(angle), rng.uniform(0.04, 0.09)))
    flow(bpy.context.object, args.fuel * rng.uniform(0.6, 1.1), rng.uniform(9, 22))
for index in range(1, len(logs.LOGS)):
    start, end, radius = logs.LOGS[index][:3]
    for t in (rng.uniform(0.35, 0.5), rng.uniform(0.55, 0.7)):
        at = [start[k] + (end[k] - start[k]) * t for k in range(3)]
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius * 1.12, location=at)
        bpy.context.object.scale = (1.0, 1.0, 1.0)
        flow(bpy.context.object, args.fuel * rng.uniform(0.35, 0.7), rng.uniform(9, 22))

for obj in logs.add_logs(rings=40, around=24):
    m = obj.modifiers.new("fluid", "FLUID")
    m.fluid_type = "EFFECTOR"
    m.effector_settings.effector_type = "COLLISION"
    m.effector_settings.surface_distance = 0.2

bpy.context.view_layer.objects.active = domain
start_time = time.time()
print("bake", bpy.ops.fluid.bake_all())
print(f"Simulated {args.frames} frames at {args.res} in {time.time() - start_time:.0f} s")
data = os.path.join(d.cache_directory, "data")
files = sorted(os.listdir(data)) if os.path.isdir(data) else []
print(len(files), "files", files[-1:] and (files[-1], os.path.getsize(os.path.join(data, files[-1]))))
