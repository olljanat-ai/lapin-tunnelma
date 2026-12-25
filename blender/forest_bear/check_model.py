"""Stage 0: pictures and measurements of the downloaded bear as it is, in soft daylight.

./tools/win/blender.ps1 blender/forest_bear/check_model.py

Writes review/model_NN_<sheet>.png (never overwritten), and out/model/cutout.png, a bear from the side for path.py.
The bear faces -y. Metres, after SIZE.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

here = os.path.dirname(os.path.abspath(__file__))
review, out = os.path.join(here, "review"), os.path.join(here, "out", "model")
os.makedirs(review, exist_ok=True)
os.makedirs(out, exist_ok=True)
SIZE = .60  # of the downloaded model, which is 2.9 m long
W, H = 900, 640

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
bpy.ops.import_scene.fbx(filepath=os.path.join(here, "cache", "source", "source", "BEAR_DEMO.fbx"))
scene = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
bear = next(o for o in bpy.data.objects if o.type == "MESH")
sized = bpy.data.objects.new("size", None)  # the movements set the scale of the bones themselves
scene.collection.objects.link(sized)
sized.scale = (SIZE,) * 3
arm.parent = sized
actions = {a.name.split("|")[-1]: a for a in bpy.data.actions}


def plain(name, colour):
    m = bpy.data.materials.new(name)
    s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    s.inputs["Base Color"].default_value, s.inputs["Roughness"].default_value = (*colour, 1), .8
    return m


bpy.ops.mesh.primitive_plane_add(size=40)
floor = bpy.context.object
floor.data.materials.append(plain("floor", (.30, .35, .42)))
clay, fur = plain("clay", (.6, .6, .6)), bear.data.materials[0]
world = bpy.data.worlds.new("day")
scene.world = world
back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
back.inputs[0].default_value, back.inputs[1].default_value = (.75, .85, 1, 1), 1.0
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle = 3.0, math.radians(40)
sun.rotation_euler = (math.radians(35), math.radians(25), 0)
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
cam.data.lens = 85
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "CYCLES"
scene.cycles.samples, scene.cycles.use_denoising = 32, True
scene.view_settings.view_transform = "Standard"
scene.render.image_settings.file_format = "PNG"


def use(action, frame=1):
    arm.animation_data.action = actions[action]
    arm.animation_data.action_slot = actions[action].slots[0]
    whole = math.floor(frame)
    scene.frame_set(whole, subframe=frame - whole)
    bpy.context.view_layer.update()


def points():
    e = bear.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = e.to_mesh()
    p = np.array([e.matrix_world @ v.co for v in me.vertices])
    e.to_mesh_clear()
    return p


def render(path, size):
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(path, check_existing=False)
    a = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(a)
    return a.reshape(size[1], size[0], 4)[::-1]


def shot(name, around, up=6, head=False, material=fur):
    """around: degrees from the front of the bear, 90 = its left side."""
    p = points()
    low, high = p.min(0), p.max(0)
    floor.location.z = low[2]
    middle, far = Vector((low + high) / 2), 6.4
    if head:
        middle, far = arm.matrix_world @ arm.pose.bones["Head"].head + Vector((0, -.14, 0)), 2.6
    a, u = math.radians(around), math.radians(up)
    way = Vector((math.sin(a) * math.cos(u), -math.cos(a) * math.cos(u), math.sin(u)))
    cam.location, cam.rotation_euler = middle + way * far, way.to_track_quat("Z", "Y").to_euler()
    bear.data.materials[0] = material
    return render(os.path.join(out, name + ".png"), (W, H))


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


use("BlackBear_Idle")
sheet("sides", [[shot("side", 90), shot("half_front", 35)], [shot("clay_side", 90, material=clay), shot("clay_behind", 155, material=clay)]])
sheet("head", [[shot("head_side", 90, head=True), shot("head_front", 25, head=True)]])
walk = []
for f in np.linspace(1, 31, 7)[:6]:
    use("WalkFast_F", float(f))
    walk.append(shot(f"walk_{f:.0f}", 90, material=clay))
sheet("walk", [walk[:3], walk[3:]])

# Measurements, standing
use("BlackBear_Idle")
p = points()
ground = p[:, 2].min()
names = {g.index: g.name for g in bear.vertex_groups}
part = np.array([names[max(v.groups, key=lambda g: g.weight).group] for v in bear.data.vertices])
print("MEASURE length", np.ptp(p[:, 1]).round(3), "width", np.ptp(p[:, 0]).round(3), "highest", np.ptp(p[:, 2]).round(3))
for share in np.arange(.05, 1, .1):
    y = p[:, 1].min() + share * np.ptp(p[:, 1])
    near = np.abs(p[:, 1] - y) < .03
    middle = near & (np.abs(p[:, 0]) < .06)
    if middle.any():
        print(f"  {share * 100:3.0f} % from the nose: back {p[near, 2].max() - ground:.2f} m, belly {p[middle, 2].min() - ground:.2f} m")

# How far does the included walk go, and which foot is on the ground when?
feet = {n: [] for n in ("LegFLAnkle", "LegFRAnkle", "LegBLAnkle", "LegBRAnkle")}
for f in range(1, 32):
    use("WalkFast_F", f)
    for n, v in feet.items():
        v.append(tuple(arm.matrix_world @ arm.pose.bones[n].head))
for n, v in feet.items():
    v = np.array(v)
    low = v[:, 2] < v[:, 2].min() + .015
    speed = np.median(np.diff(v[:, 1])[low[1:] & low[:-1]]) * 24 if (low[1:] & low[:-1]).any() else 0
    print(f"WALK {n}: moves {np.ptp(v[:, 1]):.2f} m, lifts {np.ptp(v[:, 2]):.2f} m, down {low[:-1].mean() * 100:.0f} % of the time "
          f"in frames {np.nonzero(low)[0] + 1}, speed on the ground {speed:.2f} m/s")

# A cutout from exactly the side, facing right as on its way through the picture: 2.4 m wide, feet at the lower edge
use("WalkFast_F", 1)
p = points()
floor.hide_render = True
scene.render.film_transparent = True
cam.data.type, cam.data.ortho_scale = "ORTHO", 2.4
cam.location = (-8, float(p[:, 1].min() + p[:, 1].max()) / 2, float(p[:, 2].min()) + .75)
cam.rotation_euler = (math.radians(90), 0, math.radians(-90))
bear.data.materials[0] = clay
render(os.path.join(out, "cutout.png"), (1200, 750))
