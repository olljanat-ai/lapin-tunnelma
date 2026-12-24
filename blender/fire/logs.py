"""The firewood, shared by the simulation and the render. Units are metres, the fire is at the origin."""
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

# start, end, radius, split angle in degrees (None = round), roll in degrees, seed
LOGS = [
    ((-0.44, -0.13, 0.075), (0.42, -0.17, 0.070), 0.074, None, 0, 1),
    ((-0.40, 0.17, 0.075), (0.45, 0.13, 0.075), 0.070, 150, 100, 2),
    ((-0.30, -0.33, 0.195), (0.16, 0.36, 0.215), 0.062, 170, 60, 3),
    ((0.36, -0.30, 0.200), (-0.10, 0.34, 0.215), 0.058, None, 0, 4),
    ((-0.50, 0.02, 0.120), (0.20, 0.05, 0.460), 0.052, 160, 200, 5),  # leans on the crossing
]


BARK_TILES = 3.4  # bark texture repeats per metre, used by the shader too


def log_mesh(index, rings=220, around=128, bark_relief=None):
    """A log along +X. Attributes: bark (1 where bark is left), endcut (1 on the sawn ends).

    bark_relief is the bark height texture as a 2D array from 0 to 1. Without it the bark is only rough.
    """
    start, end, radius, split, roll, seed = LOGS[index]
    a, b = Vector(start), Vector(end)
    length = (b - a).length
    offset = Vector((seed * 17.3, seed * 5.1, seed * 9.7))
    rng = random.Random(seed)
    knots = [(rng.uniform(0.12, 0.88) * length, rng.uniform(0, 2 * math.pi), rng.uniform(0.006, 0.013),
              rng.uniform(0.016, 0.028)) for _ in range(4)]
    # A whole number of bark tiles around the log, so that the texture has no seam.
    circumference = max(1, round(2 * math.pi * radius * BARK_TILES)) / BARK_TILES
    verts, bark, endcut = [], [], []
    cap = 14

    def ring_point(x, angle, scale):
        # Slow bends and swellings along the log, the same for the whole ring.
        bend = noise.noise(Vector((x * 2.2, 0, 0)) + offset) * 0.012
        bend_z = noise.noise(Vector((x * 2.2, 7, 0)) + offset) * 0.012
        c, s = math.cos(angle), math.sin(angle)
        r = radius * (1.04 - 0.08 * x / length + 0.13 * noise.noise(Vector((x * 3, c * 0.9, s * 0.9)) + offset))
        for knot_x, knot_angle, tall, wide in knots:
            around_knot = radius * ((angle - knot_angle + math.pi) % (2 * math.pi) - math.pi)
            r += tall * math.exp(-((x - knot_x) ** 2 + around_knot ** 2) / wide ** 2)
        is_bark = 1.0
        if split:
            # A split face: cut the circle with a plane, and roughen it with long splinters.
            half = math.radians(split) / 2
            away = abs((angle + math.pi) % (2 * math.pi) - math.pi)
            if away < half:
                flat = radius * math.cos(half) / max(math.cos(away), 1e-3)
                flat = min(flat, r) if math.cos(half) > 0.02 else r
                across = r * s
                splinter = noise.noise(Vector((x * 3.0, across * 90, 3)) + offset) * 0.0045
                splinter += noise.noise(Vector((x * 9.0, across * 260, 5)) + offset) * 0.0018
                r = max(flat, radius * 0.18) + splinter
                is_bark = 0.0
        if is_bark:
            # Bark has broken off near the ends and in patches, and leaves a step down to bare wood.
            edge = min(x, length - x)
            ragged = noise.noise(Vector((c * 2.5, s * 2.5, 11 + (x > length / 2) * 5)) + offset)
            patch = noise.fractal(Vector((x * 6, c * 1.3, s * 1.3)) + offset * 1.7, 0.9, 2.0, 4)
            if edge < 0.016 + 0.045 * ragged or patch > 0.42:
                is_bark = 0.0
                r -= 0.0055
            else:
                r += 0.003 * noise.fractal(Vector((x * 14, c * 2.6, s * 2.6)) + offset, 0.8, 2.0, 5)
                if bark_relief is not None:
                    tall, wide = bark_relief.shape
                    u = angle / (2 * math.pi) * circumference * BARK_TILES
                    r += 0.010 * (bark_relief[int(x * BARK_TILES * tall) % tall, int(u * wide) % wide] - 0.5)
        r *= scale
        return (x, r * c + bend, r * s + bend_z), is_bark

    for i in range(-cap, rings + cap):
        if i < 0:
            x, scale, cut = 0.0, (i + cap) / cap, 1.0
        elif i >= rings:
            x, scale, cut = length, (rings + cap - 1 - i) / cap, 1.0
        else:
            x, scale, cut = length * i / (rings - 1), 1.0, 0.0
        for j in range(around):
            p, is_bark = ring_point(x, 2 * math.pi * j / around, max(scale, 0.002))
            if cut:
                rough = noise.noise(Vector((p[1] * 70, p[2] * 70, x * 5)) + offset) * 0.003
                p = (p[0] + rough * (1 - scale), p[1], p[2])
            verts.append(p)
            bark.append(0.0 if cut and scale < 0.93 else is_bark)
            endcut.append(cut)

    faces = []
    total = rings + 2 * cap
    for i in range(total - 1):
        for j in range(around):
            k = (j + 1) % around
            faces.append((i * around + j, i * around + k, (i + 1) * around + k, (i + 1) * around + j))

    mesh = bpy.data.meshes.new(f"log{index}")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.shade_smooth()
    for name, values in (("bark", bark), ("endcut", endcut)):
        mesh.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", np.array(values, dtype=np.float32))
    # UV: metres along the log and around it, so the bark texture keeps its scale.
    uv = mesh.uv_layers.new(name="UVMap")
    data = np.empty(len(mesh.loops) * 2, dtype=np.float32)
    n = 0
    for i in range(total - 1):
        for j in range(around):
            for di, dj in ((0, 0), (0, 1), (1, 1), (1, 0)):
                data[n] = (j + dj) / around * circumference
                data[n + 1] = verts[(i + di) * around][0]
                n += 2
    uv.data.foreach_set("uv", data)
    return mesh


def add_logs(rings=220, around=128, bark_relief=None):
    objects = []
    for index, (start, end, radius, split, roll, seed) in enumerate(LOGS):
        a, b = Vector(start), Vector(end)
        x = (b - a).normalized()
        y = Vector((0, 0, 1)).cross(x).normalized()
        z = x.cross(y)
        rotation = Matrix((x, y, z)).transposed().to_4x4()
        obj = bpy.data.objects.new(f"log{index}", log_mesh(index, rings, around, bark_relief))
        obj.matrix_world = Matrix.Translation(a) @ rotation @ Matrix.Rotation(math.radians(roll), 4, "X")
        bpy.context.scene.collection.objects.link(obj)
        objects.append(obj)
    return objects
