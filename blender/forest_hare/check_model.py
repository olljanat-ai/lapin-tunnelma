"""Stage 0: pictures of the downloaded model as it is, in soft daylight.

./tools/win/blender.ps1 blender/forest_hare/check_model.py

Writes review/model_NN_<sheet>.png (never overwritten) and prints measurements. The hare faces -y; metres.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
review, out = os.path.join(here, "review"), os.path.join(here, "out", "model")
os.makedirs(review, exist_ok=True)
os.makedirs(out, exist_ok=True)
W, H = 900, 640

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
bpy.ops.import_scene.fbx(filepath=os.path.join(here, "cache", "source", "source", "RABBIT_DEMO.fbx"))
scene = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
hare = next(o for o in bpy.data.objects if o.type == "MESH")
actions = {a.name.split("|")[-1]: a for a in bpy.data.actions}


def plain(name, colour):
    m = bpy.data.materials.new(name)
    s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    s.inputs["Base Color"].default_value, s.inputs["Roughness"].default_value = (*colour, 1), .8
    return m


bpy.ops.mesh.primitive_plane_add(size=40)
floor = bpy.context.object
floor.data.materials.append(plain("floor", (.30, .35, .42)))
clay, fur = plain("clay", (.6, .6, .6)), hare.data.materials[0]
world = bpy.data.worlds.new("day")
scene.world = world
back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
back.inputs[0].default_value, back.inputs[1].default_value = (.75, .85, 1, 1), .7
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle = 2.0, math.radians(40)
sun.rotation_euler = (math.radians(35), math.radians(25), 0)
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
cam.data.lens = 85
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "CYCLES"
scene.cycles.samples, scene.cycles.use_denoising = 64, True
scene.view_settings.view_transform = "Standard"
scene.render.image_settings.file_format = "PNG"


def use(action, frame=1):
    arm.data.pose_position = "POSE" if action else "REST"
    if action:
        arm.animation_data.action = actions[action]
        arm.animation_data.action_slot = actions[action].slots[0]
        scene.frame_set(frame)
    bpy.context.view_layer.update()


def turn(name, degrees):
    """Turns a bone, with everything below it, about the sideways axis. Positive: the front end goes down."""
    b = arm.pose.bones[name]
    m = arm.matrix_world @ b.matrix
    h = m.translation.copy()
    r = Matrix.Translation(h) @ Matrix.Rotation(math.radians(degrees), 4, "X") @ Matrix.Translation(-h)
    b.matrix = arm.matrix_world.inverted() @ r @ m
    bpy.context.view_layer.update()


def points():
    e = hare.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = e.to_mesh()
    p = np.array([e.matrix_world @ v.co for v in me.vertices])
    e.to_mesh_clear()
    return p


def shot(name, around, up=8, close=None, material=fur, size=(W, H)):
    """around: degrees from the front of the hare, 90 = its left side."""
    p = points()
    low, high = p.min(0), p.max(0)
    floor.location.z = low[2]
    middle, far = Vector((low + high) / 2), 2.4
    if close:
        middle, far = arm.matrix_world @ arm.pose.bones["Head"].head + Vector(close), 1.1
    a, u = math.radians(around), math.radians(up)
    way = Vector((math.sin(a) * math.cos(u), -math.cos(a) * math.cos(u), math.sin(u)))
    cam.location, cam.rotation_euler = middle + way * far, way.to_track_quat("Z", "Y").to_euler()
    hare.data.materials[0] = material
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = path = os.path.join(out, name + ".png")
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(path, check_existing=False)
    a = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(a)
    print("SHOT", name, "size", (high - low).round(3))
    return a.reshape(size[1], size[0], 4)[::-1]


def sheet(name, rows):
    n = 1
    while os.path.exists(path := os.path.join(review, f"model_{n:02}_{name}.png")):
        n += 1
    a = np.concatenate([np.concatenate(r, 1) for r in rows], 0)[::-1]
    image = bpy.data.images.new(name, a.shape[1], a.shape[0])
    image.pixels.foreach_set(np.ascontiguousarray(a).ravel())
    image.filepath_raw, image.file_format = path, "PNG"
    image.save()
    print("saved", path)


use("Rabbit_Idle")
views = (("side", 90), ("half_front", 35), ("behind", 155))
sheet("sides", [[shot("fur_" + n, a) for n, a in views], [shot("clay_" + n, a, material=clay) for n, a in views]])
sheet("head", [[shot("head_side", 90, close=(0, -.04, .05)), shot("head_front", 30, close=(0, -.04, .05))]])

# Included movements
idle = [shot(f"idle_{f}", 90) for f in (60, 120, 180)]
walk = []
for f in (1, 7, 13, 19):
    use("Rabbit_WalkSlow_F", f)
    walk.append(shot(f"walk_{f}", 90))
sheet("included", [idle, walk[:3]])

# Two poses made with the bones: they show how the mesh bends where the hare needs it.
use("Rabbit_Idle")
arm.animation_data.action = None
rest = {b.name: b.matrix_basis.copy() for b in arm.pose.bones}
for n, d in (("Pelvis", -38), ("LegBL1", 10), ("LegBR1", 10), ("LegBL2", 28), ("LegBR2", 28), ("Spine2", -14), ("Chest", -8),
             ("Neck1", 25), ("Head", 30), ("LegFL1", 25), ("LegFR1", 25), ("LegFL2", 30), ("LegFR2", 30)):
    turn(n, d)
up = [shot("pose_up_side", 90), shot("pose_up_front", 35), shot("pose_up_clay", 90, material=clay)]
for b in arm.pose.bones:
    b.matrix_basis = rest[b.name]
bpy.context.view_layer.update()
for n, d in (("Pelvis", 6), ("Spine2", -8), ("LegFL1", -50), ("LegFR1", -40), ("LegFL2", -15), ("LegFR2", -15), ("LegBL1", 45),
             ("LegBR1", 38), ("LegBL2", 20), ("LegBR2", 20), ("LegBL3", 25), ("LegBR3", 25), ("EarL1", 45), ("EarR1", 45)):
    turn(n, d)
leap = [shot("pose_leap_side", 90), shot("pose_leap_front", 35), shot("pose_leap_clay", 90, material=clay)]
sheet("poses", [up, leap])

# Measurements in the resting pose
use(None)
p = points()
names = {g.index: g.name for g in hare.vertex_groups}
part = np.array([names[max(v.groups, key=lambda g: g.weight).group] for v in hare.data.vertices])
print("VERTICES", {n: int((part == n).sum()) for n in sorted(set(part))})
for label, starts in (("ear", ("EarL",)), ("head", ("Head", "Nose", "Jaw", "Eye")), ("tail", ("Tail",)),
                      ("hind foot", ("LegBL3", "LegBLAnkle")), ("front foot", ("LegFL3", "LegFLAnkle")), ("body", ("Pelvis", "Spine", "Chest"))):
    q = p[[n.startswith(starts) for n in part]]
    if len(q):
        longest = max(np.linalg.norm(q - v, axis=1).max() for v in q)
        print("MEASURE", label, "size", np.ptp(q, axis=0).round(3), "longest", round(float(longest), 3), "lowest", q[:, 2].min().round(3))
