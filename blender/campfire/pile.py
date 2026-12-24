"""Let the firewood fall into a pile with a physics simulation. Run firewood.py first.

./tools/win/blender.ps1 blender/campfire/pile.py
Writes pile.json (the place of each piece, read by scene.py) and a quick picture, out/pile.png.
"""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
SIZE = 1.15  # the pieces are enlarged evenly
# piece, end that burns (-1 or 1, 0 for all of it), direction of its other end in degrees (270 is towards the camera),
# distance of its middle from the fire, tilt with the burning end up, turn around its length, height it falls from
DROPS = [(8, 0, 80, 0.02, 0, 20, 0.03), (9, 0, 350, 0.05, 3, 0, 0.09), (6, -1, 118, 0.15, 6, 0, 0.12), (7, 1, 325, 0.17, 10, 0, 0.12),
         (5, -1, 197, 0.20, 22, 0, 0.17), (4, 1, 14, 0.18, 22, 0, 0.18), (2, -1, 222, 0.20, 24, 0, 0.23), (3, 0, 150, 0.03, 4, 0, 0.27),
         (0, 1, 50, 0.20, 26, 0, 0.30), (1, -1, 338, 0.42, 16, 0, 0.16)]
STONES = (-96, -66, -37, -6, 24, 52, 86, 118, 150, 180, 211, 237)  # as in scene.py

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
with bpy.data.libraries.load(os.path.join(here, "cache", "firewood.blend"), link=False) as (src, dst):
    dst.meshes = src.meshes
meshes = {int(m.name[9:11]): m for m in dst.meshes}


def body(name, mesh, matrix, kind, shape, parent=None):
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    if parent:
        obj.parent = parent
    else:
        obj.matrix_world = matrix
    bpy.context.view_layer.objects.active = obj
    bpy.ops.rigidbody.object_add(type=kind)
    r = obj.rigid_body
    r.collision_shape, r.friction, r.restitution = shape, 0.85, 0.0
    r.use_margin, r.collision_margin = True, 0.001
    r.linear_damping, r.angular_damping = 0.15, 0.35
    return obj


def hull(points):
    mesh = bpy.data.meshes.new("part")
    mesh.from_pydata(points.tolist(), [], [])
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    result = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({v for v in result["geom_interior"] + result["geom_unused"] if isinstance(v, bmesh.types.BMVert)}),
                     context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


bpy.ops.rigidbody.world_add()
world = scene.rigidbody_world
world.substeps_per_frame, world.solver_iterations = 30, 40
world.point_cache.frame_start, world.point_cache.frame_end = 1, 260

# The coal bed: a low heap, with the ring of stones around it.
line = np.linspace(-1.4, 1.4, 71)
x, y = np.meshgrid(line, line)
r = np.hypot(x, y)
z = 0.045 * np.maximum(0, 1 - (r / 0.42) ** 2) + 0.06 * np.clip((r - 0.75) / 0.2, 0, 1)
i = np.arange(71 * 71).reshape(71, 71)
bed = bpy.data.meshes.new("bed")
bed.from_pydata(np.stack([x, y, z], -1).reshape(-1, 3).tolist(), [],
                np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4).tolist())
grounds = [body("bed", bed, Matrix(), "PASSIVE", "MESH")]
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.105)
ball = bpy.context.object.data
bpy.data.objects.remove(bpy.context.object)
for a in STONES:
    a = math.radians(a)
    grounds.append(body("stone", ball, Matrix.Translation((0.64 * math.cos(a), 0.64 * math.sin(a), 0.02)), "PASSIVE", "CONVEX_HULL"))

bodies = {}
for number, burning, heading, distance, tilt, roll, height in DROPS:
    co = np.empty(len(meshes[number].vertices) * 3, np.float32)
    meshes[number].vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)[::7] * SIZE
    middle = co.mean(0)
    co = co - middle
    out = heading if burning <= 0 else heading + 180  # the end that does not burn points outwards
    lift = tilt if burning <= 0 else -tilt
    a = math.radians(heading)
    start = (Matrix.Translation((distance * math.cos(a), distance * math.sin(a), height + 0.08)) @ Matrix.Rotation(math.radians(out), 4, "Z")
             @ Matrix.Rotation(math.radians(lift), 4, "Y") @ Matrix.Rotation(math.radians(roll), 4, "X"))
    parent = body(f"piece{number}", hull(co), start, "ACTIVE", "COMPOUND")
    parent.rigid_body.mass = 1.0
    # Bent and forked wood: several convex parts, so that no piece rests on thin air.
    edges = np.linspace(co[:, 0].min(), co[:, 0].max(), 8)
    for low, high in zip(edges[:-1], edges[1:]):
        part = co[(co[:, 0] >= low - 0.002) & (co[:, 0] <= high + 0.002)]
        if len(part) > 20:
            body("part", hull(part), None, "ACTIVE", "CONVEX_HULL", parent)
    # Waits far away, is held still over the pile for a moment, and is then let go.
    release = 6 + 22 * len(bodies)
    place = parent.location.copy()
    if len(bodies):
        parent.location = (4 + 2 * len(bodies), 0, 3)
        parent.keyframe_insert("location", frame=1)
        parent.location = place
        parent.keyframe_insert("location", frame=release - 5)
        for layer in parent.animation_data.action.layers:
            for curve in layer.strips[0].channelbags[0].fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = "CONSTANT"
        parent.rigid_body.kinematic = True
        parent.rigid_body.keyframe_insert("kinematic", frame=1)
        parent.rigid_body.kinematic = False
        parent.rigid_body.keyframe_insert("kinematic", frame=release)
    bodies[number] = (parent, middle)
print("bodies", len(bodies))

before, LAST = {}, 6 + 22 * len(bodies) + 70
world.point_cache.frame_end = LAST
for frame in range(1, LAST + 1):
    scene.frame_set(frame)
    if frame == LAST - 30:
        graph = bpy.context.evaluated_depsgraph_get()
        before = {k: b.evaluated_get(graph).matrix_world.copy() for k, (b, _) in bodies.items()}
graph = bpy.context.evaluated_depsgraph_get()
places = {}
for number, (parent, middle) in bodies.items():
    m = parent.evaluated_get(graph).matrix_world.copy()
    still = (m.translation - before[number].translation).length * 1000
    places[number] = m @ Matrix.Translation(-Vector(middle.tolist())) @ Matrix.Scale(SIZE, 4)
    print(f"piece {number}: at {[round(v, 2) for v in m.translation]}, moved {still:.1f} mm in the last half second")
with open(os.path.join(here, "pile.json"), "w", newline="\n") as f:
    json.dump({str(k): [[round(v, 5) for v in row] for row in m] for k, m in sorted(places.items())}, f, indent=0)

# A quick picture from the camera of the scene.
for o in list(scene.objects):
    if o not in grounds:
        bpy.data.objects.remove(o)
for number, m in places.items():
    obj = bpy.data.objects.new(f"wood{number}", meshes[number])
    scene.collection.objects.link(obj)
    obj.matrix_world = m
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
camera.location, camera.data.lens = (0, -4.3, 0.80), 100
camera.rotation_euler = (Vector((0, 0, 0.2)) - camera.location).to_track_quat("-Z", "Y").to_euler()
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.rotation_euler = 3, (math.radians(45), math.radians(-25), 0)
for o in (camera, sun):
    scene.collection.objects.link(o)
scene.camera = camera
scene.render.engine = "CYCLES"
scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising = "GPU", 16, True
scene.view_settings.view_transform = "Standard"
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
scene.render.filepath = os.path.join(here, "out", "pile.png")
bpy.ops.render.render(write_still=True)
