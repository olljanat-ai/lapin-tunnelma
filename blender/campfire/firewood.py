"""Birch firewood in different stages of burning, made from the two birch scans and the "Burn wood" material.

./tools/win/blender.ps1 blender/campfire/firewood.py                    all pieces, and a picture of them
./tools/win/blender.ps1 blender/campfire/firewood.py --only 0 4 7       a quick look at some of them
Pictures go to the next free review/wood_NN.png. All pieces together are saved to cache/firewood.blend, for scene.py.

Each piece is a dense mesh of its own (points 1.3 mm apart), with its colours stored in the points.
Units are metres. A piece lies along x, and its underside burns first.
"""
import argparse
import math
import os
import re
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

here = os.path.dirname(os.path.abspath(__file__))
assets, review = os.path.join(here, "assets"), os.path.join(here, "review")
VOXEL = 0.0013

# scan, scale, mirrored, part of the length, bend, split (angle, offset as part of the thickness) or None, turn around its
# own length, burning: list of (end or place from 0 to 1, how far in metres), shrink, broken ends
PIECES = [
    (1, 1.55, 0, (0.00, 0.93), 0.10, None, 20, [(1.0, 0.05)], 0.05, 0),                    # fresh, one end just caught fire
    (0, 1.50, 0, (0.00, 0.60), 0.00, (95, 0.02), 10, [(0.0, 0.07)], 0.05, 0),              # fresh, split
    (1, 1.70, 1, (0.08, 1.00), -0.15, None, 130, [(0.0, 0.20)], 0.10, 0),                  # bark burning
    (0, 1.60, 1, (0.02, 0.90), 0.00, None, 200, [(0.55, 0.12)], 0.12, 0),                  # bark burning in the middle
    (1, 1.80, 0, (0.00, 0.72), 0.12, (80, -0.10), -15, [(1.0, 0.19)], 0.10, 0),            # split, burning
    (1, 1.60, 1, (0.00, 1.00), 0.18, (100, 0.05), 25, [(0.0, 0.29)], 0.14, 0),             # split, half charred
    (0, 1.70, 0, (0.30, 1.00), 0.00, None, 70, [(0.0, 0.24)], 0.16, 1),                    # half charred
    (1, 1.45, 0, (0.25, 1.00), -0.20, (60, 0.10), 5, [(1.0, 0.24)], 0.16, 1),              # split, half charred
    (0, 1.45, 1, (0.09, 0.80), 0.25, None, 160, [(0.5, 0.60)], 0.34, 2),                   # charcoal
    (1, 1.35, 1, (0.30, 0.95), 0.00, (90, 0.00), 40, [(0.5, 0.60)], 0.32, 2),              # charcoal, split
    # Not burnt: these have rolled off the woodpile. pile.py and flames.py do not use them.
    (1, 1.75, 0, (0.04, 1.00), 0.08, None, 80, [], 0, 0),
    (0, 1.85, 1, (0.00, 0.60), 0.00, (75, 0.06), 35, [], 0, 0),
]

p = argparse.ArgumentParser()
p.add_argument("--only", type=int, nargs="+")
p.add_argument("--samples", type=int, default=48)
args = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
chosen = args.only if args.only is not None else range(len(PIECES))

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene


# --- Helpers --------------------------------------------------------------------------------------

def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t)[:, None]
    return a * (1 - t) + np.asarray(b) * t


def hashed(i, j, k, seed):
    h = (i * 374761393 + j * 668265263 + k * 1274126177 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 0xFFFFFF


def noise(q, scale, seed, octaves=3):
    """Smooth noise from about -0.5 to 0.5. scale: one number, or one for each direction."""
    q = q * np.asarray(scale, float)
    total, size, amount = 0, 0, 1.0
    for o in range(octaves):
        c = np.floor(q).astype(np.int64)
        f = q - c
        f = f * f * (3 - 2 * f)
        value = 0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                    value = value + w * hashed(c[:, 0] + dx, c[:, 1] + dy, c[:, 2] + dz, seed + o)
        total, size, amount = total + amount * value, size + amount, amount * 0.5
        q = q * 2.03 + 7.7
    return total / size - 0.5


def pixels(image, points):
    """An image as an array, averaged down. Colours stay as they are stored."""
    w, h = image.size
    a = np.empty(w * h * image.channels, np.float32)
    image.pixels.foreach_get(a)
    k = w // points
    return a.reshape(h, w, -1)[:, :, :3].reshape(points, k, points, k, 3).mean((1, 3))


def sample(a, u, v):
    n = a.shape[0]
    u, v = u * n - 0.5, v * n - 0.5
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - i, v - j
    if a.ndim == 3:
        fu, fv = fu[:, None], fv[:, None]
    i, j, i1, j1 = i % n, j % n, (i + 1) % n, (j + 1) % n
    return (a[j, i] * (1 - fu) + a[j, i1] * fu) * (1 - fv) + (a[j1, i] * (1 - fu) + a[j1, i1] * fu) * fv


def linear(c):
    return np.where(c < 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4)


def points_of(mesh):
    co = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", co)
    return co.reshape(-1, 3).astype(float)


# --- Sources --------------------------------------------------------------------------------------

class Scan:
    def __init__(self, file):
        with bpy.data.libraries.load(os.path.join(assets, file), link=False) as (src, dst):
            dst.objects = src.objects
        self.mesh = next(o for o in dst.objects if o.type == "MESH").data
        image = next(n.image for n in self.mesh.materials[0].node_tree.nodes
                     if n.type == "TEX_IMAGE" and "BaseColor" in n.image.name)
        self.color = linear(pixels(image, 2048))
        co = points_of(self.mesh)
        self.co = co - (co.max(0) + co.min(0)) / 2
        self.mesh.calc_loop_triangles()
        n = len(self.mesh.loop_triangles)
        self.tris, loops = np.empty(n * 3, np.int32), np.empty(n * 3, np.int32)
        self.mesh.loop_triangles.foreach_get("vertices", self.tris)
        self.mesh.loop_triangles.foreach_get("loops", loops)
        uv = np.empty(len(self.mesh.loops) * 2, np.float32)
        self.mesh.uv_layers.active.data.foreach_get("uv", uv)
        self.tris, self.uv = self.tris.reshape(-1, 3), uv.reshape(-1, 2)[loops.reshape(-1, 3)]


def height_from_normals(a):
    """The shape that has these normals. The file has the green channel upside down."""
    n = a * 2 - 1
    z = np.maximum(n[:, :, 2], 0.25)
    dx, dy = -n[:, :, 0] / z, n[:, :, 1] / z
    fx, fy = np.meshgrid(np.fft.fftfreq(a.shape[1]), np.fft.fftfreq(a.shape[0]))
    size = fx ** 2 + fy ** 2
    size[0, 0] = 1
    f = -1j * (fx * np.fft.fft2(dx) + fy * np.fft.fft2(dy)) / (2 * np.pi * size)
    f[np.hypot(fx, fy) < 3.5 / a.shape[0]] = 0  # no wide slopes, only blocks and cracks
    h = np.real(np.fft.ifft2(f))
    low, high = np.percentile(h, (1, 98))
    return np.clip((h - low) / (high - low), 0, 1)


begin = time.time()
scans = [Scan("birch_1.blend"), Scan("birch_2.blend")]
with bpy.data.libraries.load(os.path.join(assets, "burn_wood.blend"), link=False) as (src, dst):
    dst.materials = src.materials
CHAR_COLOR = linear(pixels(bpy.data.images["burn_wood_BaseColor.png"], 1024))
CHAR_HEIGHT = height_from_normals(pixels(bpy.data.images["burn_wood_Normal.png"], 1024))
print(f"sources read in {time.time() - begin:.0f} s")


# --- One material for all pieces: the colours are in the points --------------------------------------

wood = bpy.data.materials.new("firewood")
nodes, connect = wood.node_tree.nodes, wood.node_tree.links.new
nodes.clear()


def attribute(name, output):
    n = nodes.new("ShaderNodeAttribute")
    n.attribute_name = name
    return n.outputs[output]


stretched, fine, bump = nodes.new("ShaderNodeMapping"), nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
connect(nodes.new("ShaderNodeTexCoord").outputs["Object"], stretched.inputs[0])
stretched.inputs["Scale"].default_value = (90, 520, 520)
connect(stretched.outputs[0], fine.inputs["Vector"])
fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value = 1.0, 3.0
connect(fine.outputs[0], bump.inputs["Height"])
bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.5, 0.0008
body = nodes.new("ShaderNodeBsdfPrincipled")
connect(attribute("wood_color", "Color"), body.inputs["Base Color"])
connect(attribute("wood_rough", "Fac"), body.inputs["Roughness"])
connect(bump.outputs[0], body.inputs["Normal"])
body.inputs["Specular IOR Level"].default_value = 0.3
connect(body.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])


def finish(name, co, faces, color, rough, char, crack):
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(co))
    mesh.vertices.foreach_set("co", co.astype(np.float32).ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.shade_smooth()
    rgba = np.concatenate([np.clip(color, 0, 1), np.ones((len(co), 1))], 1).astype(np.float32)
    mesh.attributes.new("wood_color", "FLOAT_COLOR", "POINT").data.foreach_set("color", rgba.ravel())
    for key, value in (("wood_rough", rough), ("wood_char", char), ("wood_crack", crack)):
        mesh.attributes.new(key, "FLOAT", "POINT").data.foreach_set("value", np.asarray(value, np.float32))
    mesh.materials.append(wood)
    return mesh


# --- Making a piece -------------------------------------------------------------------------------

def cut(bm, place, normal):
    """Cut everything on the side of the normal away, and close the hole."""
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(place), plane_no=Vector(normal),
                           clear_outer=True)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)


def make(number):
    kind, scale, mirrored, (low, high), bend, split, turn, burning, shrink, broken = PIECES[number]
    rng = np.random.default_rng(100 + number)
    scan, seed = scans[kind], 1000 * number
    spin = math.radians(turn)

    def shape(q):
        q = q * scale * np.array([-1 if mirrored else 1, 1, 1])
        q[:, 1] += bend * q[:, 0] ** 2
        c, s = math.cos(spin), math.sin(spin)
        return np.stack([q[:, 0], q[:, 1] * c - q[:, 2] * s, q[:, 1] * s + q[:, 2] * c], 1)

    source = shape(scan.co.copy())
    tris = scan.tris[:, ::-1] if mirrored else scan.tris
    uv = scan.uv[:, ::-1] if mirrored else scan.uv
    x0, x1 = source[:, 0].min(), source[:, 0].max()
    left, right = x0 + low * (x1 - x0), x0 + high * (x1 - x0)

    # The middle of the log along its length, and its thickness.
    inside = source[(source[:, 0] > left) & (source[:, 0] < right)]
    line = np.polynomial.Polynomial.fit(inside[:, 0], inside[:, 1], 2), np.polynomial.Polynomial.fit(inside[:, 0], inside[:, 2], 2)
    thick = 2 * float(np.median(np.hypot(inside[:, 1] - line[0](inside[:, 0]), inside[:, 2] - line[1](inside[:, 0]))))

    planes = []  # place, normal, kind
    if low > 0:
        planes.append((np.array([left, 0, 0]), np.array([-1, rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)]), "end"))
    if high < 1:
        planes.append((np.array([right, 0, 0]), np.array([1, rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)]), "end"))
    if split:
        a, offset = math.radians(split[0]), split[1] * thick
        middle = np.array([(left + right) / 2, 0, 0])
        middle[1:] = line[0](middle[0]), line[1](middle[0])
        n = np.array([rng.uniform(-0.04, 0.04), math.cos(a), math.sin(a)])
        planes.append((middle + n * offset, n, "split"))
    planes = [(q, n / np.linalg.norm(n), k) for q, n, k in planes]

    bm = bmesh.new()
    for q in source:
        bm.verts.new(q)
    bm.verts.ensure_lookup_table()
    for t in tris:
        try:
            bm.faces.new([bm.verts[i] for i in t])
        except ValueError:
            pass
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    for q, n, _ in planes:
        cut(bm, q, n)
    rough_mesh = bpy.data.meshes.new("rough")
    bm.to_mesh(rough_mesh)
    bm.free()
    obj = bpy.data.objects.new("rough", rough_mesh)
    scene.collection.objects.link(obj)
    remesh = obj.modifiers.new("remesh", "REMESH")
    remesh.mode, remesh.voxel_size = "VOXEL", VOXEL
    bpy.context.view_layer.update()
    dense = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    co = points_of(dense)
    faces = np.empty(len(dense.loops), np.int32)
    dense.loops.foreach_get("vertex_index", faces)
    faces = faces.reshape(-1, 4)
    normal = np.empty(len(co) * 3, np.float32)
    dense.vertices.foreach_get("normal", normal)
    normal = normal.reshape(-1, 3).astype(float)
    bpy.data.objects.remove(obj)

    # Bark: the colour of the nearest place on the scan.
    tree = BVHTree.FromPolygons(source.tolist(), tris.tolist())
    found = [tree.find_nearest(q) for q in co.tolist()]
    near, index = np.array([f[0][:] for f in found]), np.array([f[2] for f in found])
    a, b, c = (source[tris[index, k]] for k in range(3))
    ab, ac, aq = b - a, c - a, near - a
    d00, d01, d11, d20, d21 = ((s * t).sum(1) for s, t in ((ab, ab), (ab, ac), (ac, ac), (aq, ab), (aq, ac)))
    below = np.maximum(d00 * d11 - d01 * d01, 1e-18)
    v, w = np.clip((d11 * d20 - d01 * d21) / below, 0, 1), np.clip((d00 * d21 - d01 * d20) / below, 0, 1)
    at = uv[index, 0] * (1 - v - w)[:, None] + uv[index, 1] * v[:, None] + uv[index, 2] * w[:, None]
    bark = sample(scan.color, at[:, 0], at[:, 1]) * np.array([1.12, 1.03, 0.90])  # the scans are bluish

    x = co[:, 0]
    pith = np.stack([x, line[0](x), line[1](x)], 1)
    from_pith = np.linalg.norm(co - pith, axis=1)
    is_end, is_split = np.zeros(len(co)), np.zeros(len(co))
    for q, n, kind_ in planes:
        on = step(1.6 * VOXEL, 0.5 * VOXEL, np.abs((co - q) @ n)) * step(0.55, 0.8, normal @ n)
        if kind_ == "end":
            is_end = np.maximum(is_end, on)
        else:
            is_split = np.maximum(is_split, on)
    # The scan's own ends count as ends too.
    scan_end = step(0.75, 0.9, np.abs(normal[:, 0])) * step(0.012, 0.006, np.minimum(x - x0, x1 - x))
    is_end = np.maximum(is_end, scan_end) * (1 - is_split)

    # Fresh wood: long fibres on split faces, growth rings on ends.
    fibre = noise(co, (5, 260, 260), seed + 1, 3)
    wide = noise(co, (3, 38, 38), seed + 2, 3)
    ring_at = from_pith * (1 + 0.10 * noise(co, 28, seed + 3, 2))
    thin = noise(co, (7, 620, 620), seed + 26, 2)
    split_wood = np.array([0.46, 0.335, 0.225]) * (1 + 1.1 * fibre + 0.9 * wide + 0.7 * thin)[:, None]
    split_wood = mix(split_wood, (0.20, 0.12, 0.075), step(0.17, 0.30, fibre + 0.5 * wide) * 0.6)  # dark fibres
    split_wood = mix(split_wood, (0.27, 0.155, 0.085), step(0.30, 0.02, from_pith / thick) * 0.55)
    rings = 0.5 + 0.5 * np.sin(ring_at * 2 * math.pi / 0.0042 + 3 * noise(co, 20, seed + 4, 2))
    around = np.arctan2(co[:, 2] - pith[:, 2], co[:, 1] - pith[:, 1])
    way = np.stack([np.cos(around), np.sin(around), np.zeros(len(co))], 1)
    checks = step(0.075, 0.12, noise(way, 7, seed + 5, 1) - 0.25) * step(0.004, 0.015, from_pith)
    end_wood = np.array([0.40, 0.275, 0.165]) * (0.80 + 0.28 * rings + 0.8 * noise(co, 60, seed + 6, 3))[:, None]
    end_wood = mix(end_wood, (0.05, 0.03, 0.02), checks * 0.85)
    color = mix(mix(bark, split_wood, is_split), end_wood, is_end)

    # Splinters and steps where the axe has torn the wood; saw marks on the ends.
    tear = 0.0130 * noise(co, (4, 40, 40), seed + 7, 2) + 0.0055 * noise(co, (10, 190, 190), seed + 8, 2)
    move = normal * (is_split * tear + is_end * (0.0012 * noise(co, (90, 90, 420), seed + 9, 2) - 0.003 * checks))[:, None]

    # How far the fire has come, in metres: positive is charred. Uneven along the fibres, and further on the underside.
    burnt = np.full(len(co), -1.0)
    for place, reach in burning:
        burnt = np.maximum(burnt, reach - np.abs(x - (left + place * (right - left))))
    burnt = burnt + 0.10 * noise(co, (9, 26, 26), seed + 11, 3) + 0.05 * noise(co, (14, 150, 150), seed + 12, 2) - 0.022 * normal[:, 2]
    char = step(-0.002, 0.014, burnt)
    scorch = step(-0.055, 0.0, burnt + 0.03 * noise(co, 45, seed + 13, 3))
    deep = step(0.01, 0.13, burnt)

    # The middle of what is left, so that charring can thin it.
    bins = np.clip(((x - x.min()) / (np.ptp(x) + 1e-9) * 40).astype(int), 0, 39)
    count = np.maximum(np.bincount(bins, minlength=40), 1)
    centre = np.stack([np.interp(x, (np.arange(40) + 0.5) / 40 * np.ptp(x) + x.min(),
                                 np.convolve(np.pad(np.bincount(bins, co[:, k], 40) / count, 3, "edge"), np.ones(7) / 7, "valid"))
                       for k in (1, 2)], 1)
    out = co[:, 1:] - centre
    radius = np.maximum(np.linalg.norm(out, axis=1), 1e-5)
    out = np.concatenate([np.zeros((len(co), 1)), out / radius[:, None]], 1)

    # Charcoal blocks. The picture goes once around the wood, so it has no seam.
    size = max(math.pi * thick, 0.2)
    turn_around = np.arctan2(out[:, 2], out[:, 1]) / (2 * math.pi)
    warp = 0.03 * noise(co, 16, seed + 14, 2)
    on_side = 1 - step(0.55, 0.8, np.abs(normal[:, 0]))
    offset = number * 0.37
    blocks = (sample(CHAR_HEIGHT, x / size + offset + warp, turn_around + warp) * on_side
              + sample(CHAR_HEIGHT, co[:, 1] / size + offset, co[:, 2] / size) * (1 - on_side))
    black = (sample(CHAR_COLOR, x / size + offset + warp, turn_around + warp) * on_side[:, None]
             + sample(CHAR_COLOR, co[:, 1] / size + offset, co[:, 2] / size) * (1 - on_side)[:, None])
    # Deep gaps between the larger blocks, across the grain and uneven in distance.
    across = np.abs(noise(co, (42, 20, 20), seed + 15, 2))
    gap = step(0.022, 0.003, across) * step(0.02, 0.14, noise(co, 32, seed + 16, 2))
    crack = np.clip(np.maximum(step(0.45, 0.12, blocks), gap), 0, 1)
    flat = step(0.05, 0.50, blocks) * 0.75 + 0.25 * blocks  # flat tops and sharp cracks, not round lumps
    move += out * (char * (0.0065 * (flat - 0.9)) - char * deep * gap * 0.0040
                   + char * 0.007 * noise(co, 24, seed + 17, 2) * (0.3 + deep))[:, None]
    move -= out * (radius * shrink * deep * (1 + 1.4 * noise(co, (13, 5, 5), seed + 18, 2)))[:, None]
    if broken:  # burnt ends are thin and torn
        for end, place in ((0, left), (1, right)):
            hot = broken == 2 or any(abs(q - end) < 0.01 for q, _ in burning)
            if hot:
                away = np.abs(x - place) + 0.05 * noise(co, (0.1, 55, 55), seed + 19, 2)
                move -= out * (radius * 0.30 * step(0.05, 0.0, away))[:, None]
                move[:, 0] += (1 if end == 0 else -1) * 0.06 * step(0.035, 0, np.abs(x - place)) * (0.5 + 1.3 * noise(co, (0.1, 75, 75), seed + 20, 2))

    # White bark turns yellow-brown, dark brown and black; charcoal is dull black with grey ash on top.
    color = mix(color, color * np.array([0.62, 0.40, 0.22]), step(0.0, 0.45, scorch))
    color = mix(color, (0.030, 0.015, 0.008), step(0.35, 1.0, scorch) * 0.92)
    black = black * 0.55 * (1 - 0.75 * crack)[:, None] + 0.002
    color = mix(color, black, char)
    up = normal[:, 2]
    dust = noise(co, 26, seed + 21, 4) + 0.35 * noise(co, 230, seed + 22, 2)
    # A thin film in a few places, thickest where the fire has been longest, and pale edges on some blocks.
    speckle = 0.5 + 1.6 * noise(co, 330, seed + 25, 2)
    ash = char * step(0.1, 0.8, up + dust) * step(0.10, 0.30, dust + 0.07 * deep) * (1 - 0.9 * crack) * np.clip(speckle, 0, 1) * (0.2 + 0.8 * deep)
    edge_ash = char * step(0.80, 1.0, blocks) * step(0.02, 0.25, noise(co, 40, seed + 23, 3)) * np.clip(speckle, 0, 1) * 0.45
    color = mix(color, (0.24, 0.23, 0.22), np.clip(np.maximum(ash * 0.8, edge_ash), 0, 1))
    rough = 0.72 * (1 - char) + char * (0.56 + 0.35 * np.maximum(ash, crack) + 0.25 * noise(co, 60, seed + 27, 2))
    color = color * (1 + 0.25 * noise(co, 400, seed + 24, 1))[:, None]
    result = co + move
    parts = [(result, faces, color, rough, char, crack)]

    # Birch bark comes loose in thin curls where it burns.
    good = np.nonzero((is_end + is_split < 0.05) & (scorch > 0.15) & (char < 0.6) & (up > -0.3) & (on_side > 0.9)
                      & (x > left + 0.03) & (x < right - 0.03))[0]
    if len(good) > 50 and broken < 2:
        taken = []
        for i in rng.choice(good, 40, replace=False):
            if len(taken) < 4 and all(np.linalg.norm(result[i] - q) > 0.045 for q in taken):
                taken.append(result[i])
                parts.append(curl(result[i], out[i], bark[i], rng, seed + int(i) % 997))
    base, sets = 0, [[], [], [], [], [], []]
    for part in parts:
        for k, value in enumerate(part):
            sets[k].append(value + base if k == 1 else value)
        base += len(part[0])
    mesh = finish(f"firewood_{number:02d}", *(np.concatenate(s) for s in sets))
    print(f"piece {number}: {right - left:.2f} m long, {thick:.3f} m thick, {len(mesh.polygons)} faces, {len(parts) - 1} curls")
    return mesh


def curl(place, out, bark, rng, seed):
    """A strip of bark, fixed at one edge, that rolls up away from the wood."""
    nx, ns = 22, 26
    wide, length, tight = rng.uniform(0.010, 0.038), rng.uniform(0.016, 0.034), rng.uniform(0.0035, 0.0065)
    side = np.cross([1.0, 0, 0], out) * rng.choice((-1, 1))
    u, s = np.meshgrid(np.linspace(-0.5, 0.5, nx), np.linspace(0, 1, ns))
    u, s = u.ravel(), s.ravel()
    q = np.stack([u * 3 + seed, s * 2, np.zeros(len(u))], 1)
    reach = length * (0.8 + 0.45 * noise(np.stack([u * 2.2 + seed, 0 * u, 0 * u], 1), 1, seed, 3))
    # Follow the surface first, then roll with a smaller and smaller radius.
    angle = -0.25 + (s * reach / tight) * (0.55 + 0.6 * s) * (1 + 0.3 * noise(q, 1, seed + 1, 2))
    grid = angle.reshape(ns, nx)
    ds = reach.reshape(ns, nx) / (ns - 1)
    along, high = np.cumsum(np.cos(grid) * ds, 0).ravel(), np.cumsum(np.sin(grid) * ds, 0).ravel()
    co = place + np.outer(u * wide * (1 - 0.35 * s) + 0.004 * s * rng.uniform(-1, 1), [1.0, 0, 0]) + np.outer(along, side) + np.outer(high + 0.0004, out)
    thickness = np.outer(np.full(len(u), 0.0007), out)
    i = np.arange(nx * ns).reshape(ns, nx)
    faces = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    burnt = np.clip(s * 1.1 + 0.9 * noise(q, 3, seed + 2, 3), 0, 1)
    # Loose bark is always scorched: white flakes look stuck on.
    outer = mix(np.tile(bark * np.array([0.30, 0.20, 0.13]), (len(u), 1)), (0.05, 0.026, 0.014), step(0.0, 0.5, burnt))
    streaks = 1 + 1.2 * noise(np.stack([u * 2 + seed, s * 22, 0 * u], 1), 1, seed + 3, 3)
    inner = mix(np.array([0.19, 0.105, 0.055]) * streaks[:, None], (0.02, 0.011, 0.007), step(0.15, 0.75, burnt))
    outer, inner = (mix(c, (0.008, 0.007, 0.006), step(0.6, 0.95, burnt)) for c in (outer, inner))
    n = len(u)
    # Two sheets, very close: the pale brown inner side is seen where the bark has rolled over.
    return (np.concatenate([co, co + thickness * np.cos(angle)[:, None]]), np.concatenate([faces, faces[:, ::-1] + n]),
            np.concatenate([inner, outer]), np.full(2 * n, 0.6), np.zeros(2 * n), np.zeros(2 * n))


# --- Build, lay out on grey ground, and take the pictures -------------------------------------------

objects = []
for slot, number in enumerate(chosen):
    start = time.time()
    mesh = make(number)
    obj = bpy.data.objects.new(mesh.name, mesh)
    scene.collection.objects.link(obj)
    columns = 2 if len(chosen) > 4 else 1
    rows = math.ceil(len(chosen) / columns)
    co = points_of(mesh)
    obj.matrix_world = (Matrix.Translation(((slot % columns - (columns - 1) / 2) * 0.68, ((rows - 1) / 2 - slot // columns) * 0.205, 0))
                        @ Matrix.Rotation(math.radians((-1) ** slot * 5), 4, "Z")
                        @ Matrix.Translation((-(co[:, 0].max() + co[:, 0].min()) / 2, -float(co[:, 1].mean()), -float(np.percentile(co[:, 2], 0.3)))))
    objects.append(obj)
    print(f"  {time.time() - start:.1f} s")
if args.only is None:
    os.makedirs(os.path.join(here, "cache"), exist_ok=True)
    bpy.data.libraries.write(os.path.join(here, "cache", "firewood.blend"), {o.data for o in objects})

bpy.ops.mesh.primitive_plane_add(size=30)
grey = bpy.data.materials.new("grey")
next(n for n in grey.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.20, 0.20, 0.20, 1)
bpy.context.object.data.materials.append(grey)
world = scene.world or bpy.data.worlds.new("day")
scene.world = world
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.85, 0.92, 1, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle = 2.4, math.radians(25)
sun.rotation_euler = (math.radians(35), math.radians(-35), 0)
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
camera.data.lens = 70
for o in (sun, camera):
    scene.collection.objects.link(o)
scene.camera = camera
scene.render.engine = "CYCLES"
c = scene.cycles
c.device, c.samples, c.use_denoising, c.denoiser = "GPU", args.samples, True, "OPENIMAGEDENOISE"
c.denoising_use_gpu, c.denoising_prefilter = True, "ACCURATE"
scene.view_settings.view_transform = "Standard"
scene.render.use_persistent_data = True
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
used = [int(x) for f in os.listdir(review) for x in re.findall(r"^wood_(\d+)", f)]
number = max(used, default=0) + 1
jobs = [("", (0, -0.02, 0.02), 1.0)]
if args.only is None:  # two halves as well, larger
    jobs += [("_left", (-0.34, -0.02, 0.02), 0.62), ("_right", (0.34, -0.02, 0.02), 0.62)]
for name, aim, near in jobs:
    aim = Vector(aim)
    camera.location = aim + Vector((0, -1.75, 2.15)) * (near if len(chosen) > 4 else 0.55)
    camera.rotation_euler = (aim - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(review, f"wood_{number:02d}{name}.png")
    bpy.ops.render.render(write_still=True)
print(f"all: {time.time() - begin:.0f} s")
