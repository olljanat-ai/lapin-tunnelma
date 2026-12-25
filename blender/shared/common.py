"""Small helpers shared by the rain, summer_lake, sauna and ruska scenes. Units are metres. Blender 5.2 or newer."""
import glob
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
# width, height, samples
PRESETS = {"draft": (640, 360, 16), "check": (960, 540, 48), "still": (1920, 1080, 40)}


def arguments(shots):
    """--shot a --preset draft"""
    a = sys.argv
    preset = a[a.index("--preset") + 1] if "--preset" in a else "draft"
    shot = a[a.index("--shot") + 1] if "--shot" in a else shots[0]
    return shot, preset


def start():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.world = bpy.data.worlds.new("world")
    return s


def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def mesh(name, points, faces, materials=(), smooth=False, index=None):
    """points (n, 3), faces (m, 3 or 4) or a list of polygons. index: material number of each face."""
    me = bpy.data.meshes.new(name)
    points = np.asarray(points, np.float32)
    if isinstance(faces, np.ndarray):
        me.vertices.add(len(points))
        me.vertices.foreach_set("co", points.ravel())
        me.loops.add(faces.size)
        me.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
        me.polygons.add(len(faces))
        me.polygons.foreach_set("loop_start", np.arange(0, faces.size, faces.shape[1], dtype=np.int32))
        me.update(calc_edges=True)
    else:
        me.from_pydata(points.tolist(), [], faces)
    for m in materials:
        me.materials.append(m)
    if index is not None:
        me.polygons.foreach_set("material_index", np.asarray(index, np.int32))
    if smooth:
        me.shade_smooth()
    return me


def add(name, data, matrix=None):
    o = bpy.data.objects.new(name, data)
    if matrix is not None:
        o.matrix_world = matrix
    return link(o)


def box(name, x0, x1, y0, y1, z0, z1, material, bevel=.003):
    c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    h = np.array([x1 - x0, y1 - y0, z1 - z0]) / 2
    p = [(sx * h[0], sy * h[1], sz * h[2]) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = add(name, mesh(name, p, f, [material]), Matrix.Translation(c))
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width, b.segments = bevel, 3
        o.data.shade_smooth()
        o.modifiers.new("normals", "WEIGHTED_NORMAL")
    return o


def load(name, want=lambda n: n.endswith("LOD0") or "LOD" not in n):
    """Objects of a Poly Haven model, not yet in the scene."""
    path = glob.glob(os.path.join(ASSETS, name, "*.blend"))[0]
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = [n for n in src.objects if want(n)]
    return sorted(dst.objects, key=lambda o: o.name)


def surface(name):
    """The material of a Poly Haven texture set."""
    path = glob.glob(os.path.join(ASSETS, name, "*.blend"))[0]
    with bpy.data.libraries.load(path) as (src, dst):
        dst.materials = [n for n in src.materials if n == name] or src.materials[:1]
    return dst.materials[0]


def picture(name, kind):
    """File of one map of a Poly Haven texture set: 'diff', 'rough', 'nor_gl', 'disp'."""
    return [f for f in glob.glob(os.path.join(ASSETS, name, "textures", "*")) if kind in os.path.basename(f)][0]


class Nodes:
    """Short way to write a node tree. n('MixRGB', socket=value or output, attr_x=...) returns the node."""

    def __init__(self, tree, clear=True):
        self.tree = tree
        if clear:
            tree.nodes.clear()

    def __call__(self, kind, *inputs, **named):
        n = self.tree.nodes.new(kind if kind[:6] in ("Shader", "Compos", "NodeGr") else "ShaderNode" + kind)
        for k in [k for k in named if k.startswith("a_")]:
            setattr(n, k[2:], named.pop(k))
        for i, v in list(enumerate(inputs)) + [(k.replace("_", " "), v) for k, v in named.items()]:
            if v is None:
                continue
            if hasattr(v, "outputs"):
                v = next(o for o in v.outputs if o.enabled)
            if hasattr(v, "links"):
                self.tree.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n

    def math(self, op, a, b=0., c=0., clamp=False):
        return self("Math", a, b, c, a_operation=op, a_use_clamp=clamp)

    def ramp(self, value, *stops):
        n = self("ValToRGB", value)
        e = n.color_ramp.elements
        while len(e) < len(stops):
            e.new(.5)
        for x, (at, colour) in zip(e, stops):
            x.position, x.color = at, (*((colour,) * 3 if isinstance(colour, (int, float)) else colour), 1)
        return n

    def mix(self, amount, a, b, blend="MIX"):
        n = self("MixRGB", amount, a_blend_type=blend)
        for i, v in ((1, a), (2, b)):
            if isinstance(v, tuple):
                n.inputs[i].default_value = (*v, 1)[:4]
            else:
                self.tree.links.new(v if hasattr(v, "links") else v.outputs[0], n.inputs[i])
        return n


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, Nodes(m.node_tree)


def plain(name, colour, rough=.6, metal=0., **more):
    m, n = material(name)
    b = n("BsdfPrincipled", Base_Color=(*colour, 1), Roughness=rough, Metallic=metal, **more)
    n("OutputMaterial", b)
    return m


def glowing(name, colour, strength):
    m, n = material(name)
    n("OutputMaterial", n("Emission", (*colour, 1), strength))
    return m


def sky(name, column=.25, up=0., strength=1., tint=(1, 1, 1), saturation=1.):
    """column: the place in the panorama, 0 left to 1 right, that is seen towards +y. up: degrees it is lowered."""
    w = bpy.context.scene.world
    w.use_nodes = True
    n = Nodes(w.node_tree)
    at = n("Mapping", n("TexCoord").outputs["Generated"], Rotation=(math.radians(up), 0, 2 * math.pi * (.25 - column)))
    t = n("TexEnvironment", at)
    t.image = bpy.data.images.load(glob.glob(os.path.join(ASSETS, name, "*.hdr"))[0])
    c = n("HueSaturation", Saturation=saturation, Color=t)
    n("OutputWorld", n("Background", n.mix(1, c, tint, "MULTIPLY"), strength))
    return n


def lamp(name, kind, at, power, colour=(1, 1, 1), to=None, size=.1, **more):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = power, colour
    if kind == "SUN":
        d.angle = size
    elif kind == "AREA":
        d.size = size
    else:
        d.shadow_soft_size = size
    for k, v in more.items():
        setattr(d, k, v)
    o = add(name, d)
    o.location = at
    if to is not None:
        o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    return o


def camera(at, to, lens, focus=None, fstop=None, shift=0.):
    d = bpy.data.cameras.new("camera")
    d.lens, d.shift_y, d.clip_end, d.clip_start = lens, shift, 50000, .01
    o = add("camera", d)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    if focus:
        d.dof.use_dof = True
        d.dof.focus_distance = focus if isinstance(focus, float) else (Vector(focus) - Vector(at)).length
        d.dof.aperture_fstop = fstop
    bpy.context.scene.camera = o
    return o


def render(scene_file, shot, preset, exposure=0., look="AgX - Medium High Contrast", bloom=.25, samples=1., bounces=8,
           volume_step=1.):
    """To out/<shot>_<preset>.png in the scene's folder."""
    s = bpy.context.scene
    w, h, count = PRESETS[preset]
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    c = s.cycles
    c.samples, c.adaptive_threshold = int(count * samples), .02
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.max_bounces, c.transparent_max_bounces, c.volume_bounces = bounces, 32, 1
    c.sample_clamp_indirect, c.caustics_reflective, c.caustics_refractive = 5, False, False
    s.render.use_persistent_data = False
    s.view_settings.view_transform, s.view_settings.look, s.view_settings.exposure = "AgX", look, exposure
    if bloom:
        g = bpy.data.node_groups.new("compose", "CompositorNodeTree")
        g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        n = Nodes(g)
        glare = n("CompositorNodeGlare", n("CompositorNodeRLayers"))
        glare.inputs["Type"].default_value = "Bloom"
        glare.inputs["Strength"].default_value, glare.inputs["Size"].default_value = bloom, .7
        n("NodeGroupOutput", glare)
        s.compositing_node_group = g
    out = os.path.join(os.path.dirname(os.path.abspath(scene_file)), "out", f"{shot}_{preset}.png")
    s.render.filepath = out
    s.render.compositor_device = "CPU"
    c.volume_biased, c.volume_step_rate, c.volume_max_steps = True, volume_step, 96
    began = time.time()
    bpy.ops.render.render(write_still=True)
    print("SAVED", out, round(time.time() - began), "s")
