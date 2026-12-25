"""Stage 2: the movement without the forest. The camera follows both animals; below is the path from above.

./tools/win/blender.ps1 blender/forest_reindeer/preview.py --check                     measures the feet of the finished models
./tools/win/blender.ps1 blender/forest_reindeer/preview.py --folder move_01 [--frames 1 900] [--every 1]
./tools/win/blender.ps1 blender/forest_reindeer/preview.py --folder move_01 --map      the strip with the path from above

Reads cache/visit.npz and cache/visit_mother.rdr, visit_calf.rdr. Writes out/<folder>/NNNN.png and map_NNNN.png. Fast light (Eevee), no
prints in the snow, no forest: only for judging the movement.
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from reindeer_data import Data  # noqa: E402

WHO = ("mother", "calf")


def place(p):
    return Matrix.Translation(p[:3]) @ Matrix.Rotation(p[3] + math.pi / 2, 4, "Z")


def check(visit):
    """Takes the hooves of the real models, and measures how far each moves while it should stand still."""
    for name in WHO:
        d = Data(os.path.join(here, "cache", f"visit_{name}.rdr"))
        size = .70 if name == "calf" else 1
        used = np.zeros(len(d.p), bool)
        used[d.faces[d.skin_faces:].ravel()] = True
        low = used & (d.p[:, 2] < .06 * size)
        legs = [low & (d.p[:, 0] * sx > 0) & ((d.p[:, 1] < 0) == front) for sx, front in ((-1, False), (-1, True), (1, False), (1, True))]
        spots = np.zeros((900, 4, 3))
        for f in range(900):
            m = np.array(place(visit[f"{name}_place"][f]), np.float32)
            b = np.einsum("ij,njk->nik", m[:3, :3], d.poses[f])
            b[:, :, 3] += m[:3, 3]
            for i, leg in enumerate(legs):
                q = np.nonzero(leg)[0][::7]
                spots[f, i] = d.move(b, d.bone[q], d.weight[q], d.p[q]).mean(0)
        stands, worst = visit[f"{name}_stands"], []
        for i in range(4):
            on = np.nonzero(stands[:, i])[0]
            for run in np.split(on, np.nonzero(np.diff(on) > 1)[0] + 1):
                if len(run) > 2:
                    p = spots[run, i, :2]
                    worst.append((float(np.linalg.norm(p - p[len(p) // 2], axis=1).max()) * 1000, i, int(run[0]) + 1, int(run[-1]) + 1))
        worst.sort(reverse=True)
        off = spots - visit[f"{name}_feet"]
        jump = np.abs(np.diff(spots, n=2, axis=0)).max(2)
        print(f"{name}: {len(worst)} footfalls, slide mm: median {np.median([w[0] for w in worst]):.1f}, worst (mm, foot, frames)",
              [(round(w[0], 1), *w[1:]) for w in worst[:5]])
        print("  hoof against its planned place, cm: sideways", (off[..., 1][stands].mean() * 100).round(1), "up", (off[..., 2][stands].mean() * 100).round(1),
              "| largest sudden change of speed, cm a frame:", (jump.max() * 100).round(1), "at frame", int(np.unravel_index(jump.argmax(), jump.shape)[0]) + 2)


def png(path, image):
    import OpenImageIO as oiio
    data = np.ascontiguousarray((np.clip(image, 0, 1) * 255 + .5).astype(np.uint8))
    out = oiio.ImageOutput.create(path)
    out.open(path, oiio.ImageSpec(data.shape[1], data.shape[0], 3, "uint8"))
    out.write_image(data)
    out.close()


def draw_map(visit, folder, wanted):
    """1280 x 200: x from -13 to 14 m, distance 13-17.2 m. Grey = outside the camera's picture."""
    import path as way
    k = 1280 / 27
    x, y = np.meshgrid(-13 + (np.arange(1280) + .5) / k, 17.2 - (np.arange(200) + .5) / k)
    z = np.asarray(way.ground(x, y))
    base = (.66 + .28 * (z - z.min()) / np.ptp(z))[..., None] * np.array([.93, .97, 1.])
    base[np.abs(x) > y * .5 / way.forest["FOCAL"]] *= .5
    for _, tx, ty, high, *_ in way.forest["NEAR"]:
        base[np.hypot(x - tx, y - ty) < high * .16] = (.10, .30, .18)
    colours = ((.85, .25, .05), (.05, .45, .25))
    marks = sorted(((p[4], p[0], p[1], c) for n, c in zip(WHO, colours) for p in visit[f"{n}_prints"]), key=lambda m: m[0])

    def dot(image, a, b, r, c):
        u, v = int((a + 13) * k), int((17.2 - b) * k)
        image[max(v - r, 0):max(v + r + 1, 0), max(u - r, 0):max(u + r + 1, 0)] = c

    at = 0
    for f in range(1, 901):
        while at < len(marks) and marks[at][0] <= (f - 1) / 30:
            dot(base, marks[at][1], marks[at][2], 1, marks[at][3])
            at += 1
        if f not in wanted:
            continue
        image = base.copy()
        for n, c, size in zip(WHO, colours, (1, .7)):
            px, py, _, a = visit[f"{n}_place"][f - 1]
            for d in np.linspace(-.62, .62, 40) * size:
                dot(image, px + d * math.cos(a), py + d * math.sin(a), 4 if size == 1 else 3, c)
            dot(image, px + .9 * size * math.cos(a), py + .9 * size * math.sin(a), 2, c)
        image[196:, :int(1280 * f / 900)] = (.2, .3, .8)
        png(os.path.join(folder, f"map_{f:04}.png"), image)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    visit = np.load(os.path.join(here, "cache", "visit.npz"))
    if "--check" in args:
        return check(visit)
    folder = os.path.join(here, "out", args[args.index("--folder") + 1])
    os.makedirs(folder, exist_ok=True)
    a, b = (int(v) for v in args[args.index("--frames") + 1:args.index("--frames") + 3]) if "--frames" in args else (1, 900)
    every = int(args[args.index("--every") + 1]) if "--every" in args else 1
    wanted = list(range(a, b + 1, every))
    if "--map" in args:
        draw_map(visit, folder, set(wanted))
        print("map drawn")
        return
    from reindeer_model import Reindeer
    import move_ground
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    begin, scene = time.time(), bpy.context.scene
    animals = [Reindeer(f"cache/visit_{n}.rdr", n) for n in WHO]
    for animal in animals:                                         # the fast renderer does not know the hair material
        nodes, link = animal.hair.data.materials[0].node_tree.nodes, animal.hair.data.materials[0].node_tree.links.new
        nodes.clear()
        s, tint = nodes.new("ShaderNodeBsdfPrincipled"), nodes.new("ShaderNodeAttribute")
        tint.attribute_name = "tint"
        s.inputs["Roughness"].default_value, s.inputs["Specular IOR Level"].default_value = .9, .05
        link(tint.outputs["Color"], s.inputs["Base Color"])
        link(s.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    xs, ys = np.meshgrid(np.arange(-19, 19, .03), np.arange(11, 19, .03))
    zs = move_ground.height(xs, ys)
    h, w = xs.shape
    i = np.arange(h * w).reshape(h, w)
    snow = bpy.data.meshes.new("snow")
    snow.from_pydata(np.stack([xs, ys, zs], 2).reshape(-1, 3).tolist(), [],
                     np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], 2).reshape(-1, 4).tolist())
    snow.shade_smooth()
    white = bpy.data.materials.new("white")
    next(n for n in white.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (.60, .66, .74, 1)
    snow.materials.append(white)
    scene.collection.objects.link(bpy.data.objects.new("snow", snow))
    world = bpy.data.worlds.new("day")
    scene.world = world
    back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    back.inputs[0].default_value, back.inputs[1].default_value = (.70, .80, 1, 1), .55
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 2.2, math.radians(25), (math.radians(38), math.radians(-22), 0)
    scene.collection.objects.link(sun)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type, camera.data.ortho_scale = "ORTHO", 5.2
    camera.rotation_euler = (math.radians(75), 0, 0)               # looks down more than in the forest, so that the feet are seen
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 8
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 520
    scene.render.image_settings.file_format = "PNG"
    m, c = visit["mother_place"], visit["calf_place"]
    middle = (m[:, :3] + c[:, :3]) / 2
    k = np.ones(31) / 31                                           # the camera does not follow small movements
    middle = np.stack([np.convolve(np.pad(middle[:, j], 15, mode="edge"), k, "valid") for j in range(3)], 1)
    print(f"built in {time.time() - begin:.0f} s", flush=True)
    begin = time.time()
    for f in wanted:
        for n, animal in zip(WHO, animals):
            animal.apply(f - 1, place(visit[f"{n}_place"][f - 1]))
        x, y, z = middle[f - 1]
        camera.location = (x + .25, y - 11, z + .70 + 11 * math.tan(math.radians(15)))
        scene.render.filepath = os.path.join(folder, f"{f:04}.png")
        bpy.ops.render.render(write_still=True)
    print(f"{len(wanted)} frames, {(time.time() - begin) / len(wanted):.2f} s each")


main()
