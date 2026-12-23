"""The firewood, shared by the simulation and the render. Units are metres, the fire is at the origin."""
import math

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


def log_mesh(index, rings=220, around=128):
    """A log along +X. Attributes: bark (1 on the round side), endcut (1 on the sawn ends)."""
    start, end, radius, split, roll, seed = LOGS[index]
    a, b = Vector(start), Vector(end)
    length = (b - a).length
    offset = Vector((seed * 17.3, seed * 5.1, seed * 9.7))
    verts, bark, endcut = [], [], []
    cap = 14

    def ring_point(x, angle, scale):
        # Slow bends and swellings along the log, the same for the whole ring.
        bend = noise.noise(Vector((x * 2.2, 0, 0)) + offset) * 0.012
        bend_z = noise.noise(Vector((x * 2.2, 7, 0)) + offset) * 0.012
        c, s = math.cos(angle), math.sin(angle)
        r = radius * (1 + 0.10 * noise.noise(Vector((x * 3, c * 0.9, s * 0.9)) + offset))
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
            ridge = noise.fractal(Vector((x * 14, c * 2.6, s * 2.6)) + offset, 0.8, 2.0, 5)
            r += 0.0042 * ridge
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
    circumference = 2 * math.pi * radius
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


def add_logs(rings=220, around=128):
    objects = []
    for index, (start, end, radius, split, roll, seed) in enumerate(LOGS):
        a, b = Vector(start), Vector(end)
        x = (b - a).normalized()
        y = Vector((0, 0, 1)).cross(x).normalized()
        z = x.cross(y)
        rotation = Matrix((x, y, z)).transposed().to_4x4()
        obj = bpy.data.objects.new(f"log{index}", log_mesh(index, rings, around))
        obj.matrix_world = Matrix.Translation(a) @ rotation @ Matrix.Rotation(math.radians(roll), 4, "X")
        bpy.context.scene.collection.objects.link(obj)
        objects.append(obj)
    return objects
