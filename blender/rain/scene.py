"""Rain on the cabin window: drops and trails on the glass, a dark forest behind, warm light from inside.

python blender/rain/scene.py --shot glass|sill --preset draft|check|still

The room is at y < 0, the glass at y = 0 with the drops on its outer side, and the forest is a panorama far away.
The drops are real geometry and refract the forest.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "shared"))
from common import *  # noqa: E402,F403

rng = np.random.default_rng(11)


def heights(x0, x1, z0, z1, cell, count, mist, trails):
    """Water on the glass as a height map: drops of all sizes, and trails left by those that have run down."""
    nx, nz = int((x1 - x0) / cell) + 1, int((z1 - z0) / cell) + 1
    h = np.zeros((nz, nx), np.float32)

    def drop(x, z, r, tall=1.0, high=.42, wobble=.12):
        px, pz = (x - x0) / cell, (z - z0) / cell
        n = int(r * 1.5 * tall / cell) + 2
        i0, i1, j0, j1 = max(0, int(px) - n), min(nx, int(px) + n + 1), max(0, int(pz) - n), min(nz, int(pz) + n + 1)
        if i0 >= i1 or j0 >= j1:
            return
        u = (np.arange(i0, i1)[None] - px) * cell / r
        v = (np.arange(j0, j1)[:, None] - pz) * cell / (r * tall)
        # Heavier at the bottom, and never quite round
        u = u / (1 - .14 * np.clip(v, -1, 1) * (tall > 1.02))
        a = np.arctan2(v, u)
        p, q, s = rng.uniform(0, 6.28, 3)
        edge = 1 + wobble * (.5 * np.sin(2 * a + p) + .35 * np.sin(3 * a + q) + .2 * np.sin(5 * a + s))
        d = np.clip(1 - (u * u + v * v) / edge ** 2, 0, None)
        part = h[j0:j1, i0:i1]
        np.maximum(part, r * high * np.power(d, .56), out=part)

    # Clean lanes: a drop that runs down takes the small ones with it
    lanes = []
    for _ in range(trails):
        x, z = rng.uniform(x0, x1), rng.uniform(z0 + .1 * (z1 - z0), z1 * 1.02)
        r = rng.uniform(.0017, .0030)
        end = max(z0, z - rng.uniform(.25, .9) * (z1 - z0))
        path, phase = [], rng.uniform(0, 6.28, 3)
        for zz in np.arange(z, end, -.0011):
            path.append((x + .0035 * math.sin(zz * 55 + phase[0]) + .0018 * math.sin(zz * 170 + phase[1]), zz))
        lanes.append((path, r))
    free = np.ones((nz, nx), bool)
    for path, r in lanes:
        for x, z in path:
            i, j, n = int((x - x0) / cell), int((z - z0) / cell), int(r * 1.05 / cell)
            free[max(0, j - n):j + n + 1, max(0, i - n):i + n + 1] = False
    for size_low, size_high, power, number in ((.00022, .00055, 1.5, mist), (.0005, .0019, 2.6, count), (.0020, .0046, 1.5, count // 22)):
        xs, zs = rng.uniform(x0, x1, number), rng.uniform(z0, z1, number)
        rs = size_low + (size_high - size_low) * rng.random(number) ** power
        for x, z, r in zip(xs, zs, rs):
            if free[min(nz - 1, int((z - z0) / cell)), min(nx - 1, int((x - x0) / cell))]:
                drop(x, z, r, 1 + max(0, (r - .0012) / .0024) * rng.uniform(.1, .6))
    for path, r in lanes:
        # The trail breaks into small beads, and the drop itself is at the lower end
        z_next = path[0][1]
        for x, z in path[:-4]:
            if z < z_next:
                b = r * rng.uniform(.18, .55)
                drop(x + rng.normal(0, r * .12), z, b, rng.uniform(1., 2.3), .40)
                z_next = z - b * rng.uniform(1.5, 6.)
        x, z = path[-1]
        drop(x, z, r * 1.15, 1.45, .50)
    return h


def water(name, x0, x1, z0, z1, cell, count, mist, trails):
    h = heights(x0, x1, z0, z1, cell, count, mist, trails)
    nz, nx = h.shape
    # Only the wet cells become faces
    wet = np.maximum.reduce([h[:-1, :-1], h[1:, :-1], h[:-1, 1:], h[1:, 1:]]) > 0
    j, i = np.nonzero(wet)
    quads = np.stack([j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i], 1)
    used, back = np.unique(quads, return_inverse=True)
    x, z = x0 + (used % nx) * cell, z0 + (used // nx) * cell
    p = np.stack([x, h.ravel()[used] + .0021, z], 1)
    m, n = material("water")
    # One surface only, so the drop is a lens in front of the glass: bends the view as water does
    n("OutputMaterial", n("BsdfGlass", Roughness=0., IOR=1.33))
    # The flat back of each drop, or light would think it is still inside water when it reaches the room
    count = len(p)
    q = p.copy()
    q[:, 1] = .0020
    f = back.reshape(-1, 4)
    print("faces of water", len(f) * 2, flush=True)
    add(name, mesh(name, np.concatenate([p, q]), np.concatenate([f[:, ::-1], f + count]), [m], True))


def pane(x0, x1, z0, z1):
    m, n = material("pane")
    n("OutputMaterial", n("MixShader", n.math("MULTIPLY", n("Fresnel", 1.5), 1.6), n("BsdfTransparent", (.97, .985, .98, 1)),
                          n("BsdfGlossy", Roughness=.0)))
    add("pane", mesh("pane", [(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)], [(0, 1, 2, 3)], [m]))


def painted(name, colour):
    """Old paint on wood, with grain and wear."""
    m, n = material(name)
    p = n("TexCoord").outputs["Object"]
    size = n("ObjectInfo").outputs["Random"]
    p = n("VectorMath", p, n("CombineXYZ", size, n.math("MULTIPLY", size, 7.), 0.), a_operation="ADD")
    grain = n("TexNoise", n("Mapping", p, Scale=(1.5, 42, 42)), Scale=2., Detail=6.)
    worn = n("TexNoise", p, Scale=22., Detail=9., Roughness=.7)
    c = n.mix(1, colour, n.ramp(grain, (.3, .62), (.65, 1.1)), "MULTIPLY")
    c = n.mix(n.ramp(worn, (.60, 0.), (.68, .8)), colour, (.17, .10, .055))
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=c, Roughness=.48,
                          Normal=n("Bump", .35, .0012, Height=n.math("ADD", grain, n.math("MULTIPLY", worn, .4)))))
    return m


def bar(x0, x1, z0, z1, y0, y1, paint, bevel=.004):
    """Grain runs along the longer side."""
    if x1 - x0 >= z1 - z0:
        return box("bar", x0, x1, y0, y1, z0, z1, paint, bevel)
    o = box("bar", z0, z1, y0, y1, -x1, -x0, paint, bevel)
    o.matrix_world = Matrix.Rotation(-math.pi / 2, 4, "Y") @ o.matrix_world
    return o


def forest(strength, column, up):
    # Dusk: darker and bluer than the photographed day
    sky("niederwihl_forest", column=column, up=up, strength=strength, tint=(.50, .74, 1.0), saturation=.75)


def lantern(at, power=1.):
    body, glass = load("Lantern_01")
    for o in (glass, body):
        link(o)
        o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(.7, 4, "Z") @ Matrix.Scale(1.0, 4)
    clear, n = material("lantern_glass")
    n("OutputMaterial", n("MixShader", n("Fresnel", 1.45), n("BsdfTransparent", (1, .95, .88, 1)), n("BsdfGlossy", Roughness=.05)))
    glass.data.materials.clear()
    glass.data.materials.append(clear)
    x, y, z = at
    # Flame: a teardrop, pale at the top and blue at the root
    a, b = np.linspace(0, 1, 24), np.linspace(0, 2 * math.pi, 25)[:-1]
    r = .0062 * np.sin(np.pi * a ** .62) ** .9 * (1 - .35 * a)
    p = [(r[i] * math.cos(j), r[i] * .6 * math.sin(j), .034 * a[i]) for i in range(24) for j in b]
    f = [(i * 24 + j, i * 24 + (j + 1) % 24, (i + 1) * 24 + (j + 1) % 24, (i + 1) * 24 + j) for i in range(23) for j in range(24)]
    m, n = material("flame")
    h = n.math("DIVIDE", n("SeparateXYZ", n("TexCoord").outputs["Object"]).outputs["Z"], .034)
    n("OutputMaterial", n("Emission", n.ramp(h, (0, (.12, .12, .5)), (.18, (1, .25, .04)), (.55, (1, .55, .17)), (1, (1, .38, .08))), 45.))
    add("flame", mesh("flame", p, f, [m], True), Matrix.Translation((x, y, z + .095)))
    lamp("lantern_light", "POINT", (x, y, z + .115), 5.5 * power, (1, .50, .17), size=.012)


def mug(at):
    """An enamel mug, dark blue with a pale rim."""
    enamel = plain("enamel", (.012, .035, .075), .16)
    pale = plain("pale", (.75, .72, .66), .2)
    profile = [(.0, 0), (.036, 0), (.040, .004), (.041, .078), (.0425, .080), (.041, .0815), (.0385, .079), (.0375, .006), (0, .005)]
    n = 64
    a = np.linspace(0, 2 * math.pi, n + 1)[:-1]
    p = [(r * math.cos(t), r * math.sin(t), z) for r, z in profile for t in a]
    f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(profile) - 1) for j in range(n)]
    index = [1 if 3 <= i <= 7 else 0 for i in range(len(profile) - 1) for j in range(n)]
    add("mug", mesh("mug", p, f, [enamel, pale], True, index), Matrix.Translation(at))
    bpy.ops.mesh.primitive_torus_add(major_radius=.024, minor_radius=.0042, major_segments=40, minor_segments=12,
                                     location=(at[0] + .046, at[1] - .006, at[2] + .043), rotation=(math.pi / 2, 0, -.15))
    o = bpy.context.object
    o.scale = (.8, 1.05, 1)
    o.data.materials.append(enamel)
    o.data.shade_smooth()
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=.038, fill_type="NGON", location=(at[0], at[1], at[2] + .068))
    bpy.context.object.data.materials.append(plain("coffee", (.012, .005, .002), .03))


def room():
    """What the glass mirrors: a dark room with one warm lamp far behind the camera."""
    dark = plain("room", (.09, .05, .03), .8)
    box("room_back", -3, 3, -4.1, -4, -1, 2.5, dark, 0)


def main():
    shot, preset = arguments(["glass", "sill"])
    start()
    if shot == "glass":
        # Close to the glass, a corner of the frame on the left and below
        forest(.95, .565, 13)
        water("water", -.27, .27, -.165, .165, .00016, 4600, 13000, 24)
        pane(-.6, .6, -.4, .4)
        paint = painted("paint", (.42, .37, .30))
        bar(-.235, -.197, -.4, .4, -.028, .012, paint)
        room()
        # Lamp inside, seen as a soft mirror image in the glass
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=.05, location=(.36, -1.75, .22))
        bpy.context.object.data.materials.append(glowing("lamp", (1, .50, .17), 14))
        lamp("lamp_light", "POINT", (-.75, -.85, .35), 7, (1, .55, .24), size=.08)
        camera((.0, -.62, .0), (.0, 0, .0), 45, (0., .002, 0.), 1.5)
        render(__file__, shot, preset, .35, samples=1.2, bounces=12)
    else:
        forest(.75, .575, 9)
        water("water", -.50, .54, -.02, .66, .00033, 11500, 21000, 42)
        pane(-.9, .9, -.1, 1.0)
        paint = painted("paint", (.46, .42, .35))
        old = painted("sill", (.24, .125, .055))
        bar(-.60, .60, -.075, -.018, -.045, .03, paint)
        bar(-.60, -.50, -.1, 1.1, -.05, .03, paint)
        bar(.54, .64, -.1, 1.1, -.05, .03, paint)
        bar(-.006, .026, -.03, 1.1, -.030, .012, paint)
        bar(-.5, .54, .405, .435, -.028, .012, paint)
        box("sill", -.9, .9, -.27, -.03, -.105, -.075, old, .006)
        wall = painted("wall", (.12, .065, .035))
        for x0, x1 in ((-1.6, -.60), (.64, 1.6)):
            box("wall", x0, x1, -.02, .05, -.8, 1.2, wall, 0)
        box("wall", -1.6, 1.6, -.02, .05, -.9, -.09, wall, 0)
        lantern((.335, -.145, -.075), 1.1)
        mug((-.24, -.155, -.075))
        room()
        lamp("room_light", "AREA", (-1.0, -1.3, .9), 4.5, (1, .60, .30), (0, 0, .1), .4)
        camera((.03, -1.20, .25), (.03, 0, .150), 40, (0., -.03, .15), 2.0)
        render(__file__, shot, preset, .45, samples=1.2, bounces=12)


main()
