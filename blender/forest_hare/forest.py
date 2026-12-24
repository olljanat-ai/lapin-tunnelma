"""Stage 1B: the hare, its shadow and its tracks as layers for tools/render/snowfall_hare.c.

./tools/win/blender.ps1 blender/forest_hare/forest.py --frame 330 --pose sit|hop --distance 8.25 --folder <name>

Uses the camera, light and ground of blender/snowfall/scene.py by reading its functions; nothing there is changed.
Three small renders at 3840x2160: the hare alone (the ground cuts its feet), the ground with shadow and tracks, and the same
ground without them. The last two divided give how much darker or lighter the snow of the finished picture becomes.
Writes cache/<name>/NNNN.bin:
  int32 x, y, w, h; float32 distance; w*h*4 float32: light of the hare (already multiplied by its cover), cover
  int32 x, y, w, h; w*h*4 float32: change of the snow (RGB), its distance
All places are in pixels of the 3840x2160 forest.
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
import hare as animal  # noqa: E402

W, H = 3840, 2160


def functions(name):
    """The functions of a snowfall script, without running its main()."""
    path = os.path.join(here, "..", "snowfall", name)
    text = open(path, encoding="utf-8").read().rstrip()
    if not text.endswith("\nmain()"):
        raise SystemExit("ERROR: " + name + " has changed, check forest.py")
    space = {"__file__": path, "__name__": "snowfall"}
    exec(compile(text[:-len("main()")], path, "exec"), space)
    return space


forest, prepare = functions("scene.py"), functions("prepare.py")
plain = forest["ground"]


def snow_height():
    """The same ground as land() in scene.py, as a function."""
    big = forest["relief"]("snow_02/textures/snow_02_disp_4k.png", 2.3, .075)
    fine = forest["relief"]("snow_010a/Snow010A_2K-JPG_Displacement.jpg", .9, .028)
    return lambda x, y: plain(x, y) + (.5 * big(x, y) + .5 * fine(x, y)) * forest["step"](24, 13, np.asarray(y, float))


def tracks(path, stop, stride=.62):
    """Prints of slow hops along the path up to the hare: (x, y, direction, length, width, depth) for each foot.

    In each group the two small front feet land first, one after the other, and the large hind feet pass them and land side
    by side, further on in the direction of travel."""
    rng, out, s = np.random.default_rng(11), [], stop
    while True:
        s -= stride * rng.uniform(.9, 1.12)
        x, y = path(s)
        if x < -7.6:
            return out
        x1, y1 = path(s + .05)
        a = math.atan2(y1 - y, x1 - x)
        for along, side, long, wide, deep in ((-.24, .015, .075, .060, .052), (-.11, -.02, .075, .060, .052),
                                              (.05, .070, .145, .085, .070), (.065, -.070, .145, .085, .070)):
            along, side = along + rng.normal(0, .012), side + rng.normal(0, .006)
            out.append((x + along * math.cos(a) - side * math.sin(a), y + along * math.sin(a) + side * math.cos(a),
                        a + rng.normal(0, .08), long, wide, deep * rng.uniform(.85, 1.15)))


def press(height, prints):
    """The ground with prints: a soft-edged hollow and a low rim."""
    def at(x, y):
        z = height(x, y)
        for px, py, a, long, wide, deep in prints:
            near = (np.abs(x - px) < .2) & (np.abs(y - py) < .2)
            dx, dy = x[near] - px, y[near] - py
            u, v = (dx * math.cos(a) + dy * math.sin(a)) / (long / 2), (-dx * math.sin(a) + dy * math.cos(a)) / (wide / 2)
            r = np.sqrt(u * u + v * v)
            z[near] += -deep * (1 - forest["step"](.55, 1.25, r)) + .12 * deep * np.exp(-((r - 1.45) / .25) ** 2)
        return z
    return at


def project(p, eye):
    p = np.atleast_2d(p)
    f = forest["FOCAL"] * W
    return np.stack([W / 2 + f * p[:, 0] / p[:, 1], H * forest["HORIZON"] - f * (p[:, 2] - eye) / p[:, 1]], 1)


def box(points, margin):
    low = np.maximum(np.floor((points.min(0) - margin) / 6) * 6, 0).astype(int)
    high = np.minimum(np.ceil((points.max(0) + margin) / 6) * 6, (W, H)).astype(int)
    return [int(low[0]), int(low[1]), int(high[0] - low[0]), int(high[1] - low[1])]


def render(name, place, samples, folder):
    """Renders one part of the picture and returns its layers."""
    s, (x, y, w, h) = bpy.context.scene, place
    r = s.render
    r.resolution_x, r.resolution_y = W, H
    r.use_border = r.use_crop_to_border = True
    e = .01
    r.border_min_x, r.border_max_x = (x + e) / W, (x + w + e) / W
    r.border_min_y, r.border_max_y = (H - y - h + e) / H, (H - y + e) / H
    s.cycles.samples = samples
    r.filepath = os.path.join(folder, name + ".exr")
    start = time.time()
    bpy.ops.render.render(write_still=True)
    parts = prepare["read"](r.filepath)
    colour = np.stack([next(v for k, v in parts.items() if k.endswith("Combined." + c)) for c in "RGBA"], -1)
    depth = next(v for k, v in parts.items() if ".Depth." in "." + k)
    if colour.shape[:2] != (h, w):
        raise SystemExit(f"ERROR: {name} is {colour.shape}, not {h} x {w}")
    print(f"{name}: {w}x{h}, {time.time() - start:.0f} s")
    return colour, depth


def main():
    args = sys.argv[sys.argv.index("--") + 1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    frame, pose, far = int(option("--frame", 330)), option("--pose", "sit"), float(option("--distance", 8.25))
    folder = os.path.join(here, "cache", option("--folder", "still"))
    os.makedirs(folder, exist_ok=True)
    begin, scene = time.time(), bpy.context.scene
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()

    # The hare: from left to right, a little away from the camera
    def path(s):
        return s, far + .035 * s + .10 * math.sin(s * .9)

    height = snow_height()
    x, y = path(float(option("--x", 0)))
    h = animal.Hare(int(option("--hairs", 260000)))
    if pose == "sit":
        h.sit()
    else:
        h.use("Rabbit_WalkSlow_F", float(option("--step", 19)))
    turn = Matrix.Rotation(math.pi / 2 + float(option("--turn", 0)), 4, "Z")
    skin = h.update(turn)
    low = float(np.percentile(skin[:, 2], .3))
    under = float(np.mean(height(x + np.linspace(-.2, .2, 9), np.full(9, y))))
    lift = float(option("--lift", .010 if pose == "sit" else .050))
    skin = h.update(Matrix.Translation((x, y, under - low - .018 + lift)) @ turn)
    prints = tracks(path, x + (-.22 if pose == "sit" else .32))  # in the hop its hind feet are just leaving the last ones
    if pose == "sit":  # the snow gives way under the feet
        for start, long, wide in (("LegB", .15, .075), ("LegF", .07, .05)):
            for side in "LR":
                f = skin[h.w[:, h.names.index(f"{start}{side}Ankle")] > .5].mean(0) if f"{start}{side}Ankle" in h.names else None
                if f is not None:
                    prints.append((f[0] - (.04 if start == "LegB" else 0), f[1], 0, long, wide, .026))

    white, _ = None, None
    with bpy.data.libraries.load(os.path.join(forest["shared"], "Snow", "Snow.blend"), link=False) as (_, dst):
        dst.materials = ["Snow"]
    white = dst.materials[0]
    y0, y1 = far - 2.4, far + 2.4
    grounds = []
    for name, shape in (("printed", press(height, prints)), ("untouched", height)):
        forest["ground"] = shape
        grounds.append(forest["grid"](name, -9, 9, y0, y1, .010, white))
    forest["ground"] = height
    forest["grid"]("behind", -20, 20, y1 - .05, 22, .06, white, .3)
    forest["ground"] = plain
    forest["light"]()
    eye = float(plain(0, 0)) + forest["EYE"]
    c = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(c)
    c.data.sensor_width, c.data.lens, c.data.clip_start, c.data.clip_end = 36, 36 * forest["FOCAL"], .3, 2000
    c.location, c.rotation_euler = (0, 0, eye), (math.pi / 2, 0, 0)
    c.data.shift_y = (forest["HORIZON"] - .5) * H / W
    scene.camera = c
    scene.render.engine = "CYCLES"
    k = scene.cycles
    k.device, k.seed, k.use_denoising, k.use_adaptive_sampling = "GPU", 7, True, False
    k.max_bounces, k.diffuse_bounces, k.glossy_bounces, k.transmission_bounces, k.sample_clamp_indirect = 14, 4, 10, 14, 4
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    bpy.context.view_layer.use_pass_z = True
    scene.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
    scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    scene.render.image_settings.color_depth = "32"
    print(f"scene built in {time.time() - begin:.0f} s, hare at {x:.2f}, {y:.2f}, {under:.2f}, eye {eye:.2f}, prints {len(prints)}")

    mine = [h.skin, h.hair, h.snow] + [o for o, _ in h.eyes]
    seen = project(skin, eye)
    print("hare in the 1920 picture: length", round(float(np.ptp(seen[:, 0])) / 2), "height", round(float(np.ptp(seen[:, 1])) / 2),
          "middle", (seen.mean(0) / 2).round())
    hare_box = box(seen, 24)
    marks = np.array([(p[0], p[1], under) for p in prints if abs(p[0]) < .8 * p[1]])
    snow_box = box(np.vstack([seen, project(marks, eye), project(np.array([[x + d, y + e, under] for d in (-.9, 1.1) for e in (-.7, .7)]), eye)]), 36)
    samples = int(option("--samples", 160))
    only = grounds[1]
    only.hide_render = True
    for o in bpy.data.objects:
        if o.type == "MESH" and o not in mine:
            o.is_holdout = True
    hare, _ = render("hare", hare_box, samples, folder)
    for o in bpy.data.objects:
        o.is_holdout = False
    for o in mine:
        o.visible_camera = False
    after, _ = render("after", snow_box, samples, folder)
    for o in mine:
        o.hide_render = True
    grounds[0].hide_render, only.hide_render = True, False
    before, depth = render("before", snow_box, samples, folder)

    # The same colours and haze as in snowfall/prepare.py
    light = hare[..., :3] * prepare["BLUE"] * prepare["LIGHT"]
    clear = math.exp(-max(y - prepare["CLEAR"], 0) / prepare["HAZE"])
    fog = prepare["sky"](H)[int(H * (prepare["HORIZON"] - .13))] * np.array([.86, .98, 1.02])
    light = light * clear + fog * (1 - clear) * hare[..., 3:]
    change = np.where(before[..., 3:] > .99, after[..., :3] / np.maximum(before[..., :3], 1e-3), 1)
    change = 1 + (np.clip(change, .2, 1.6) - 1) * clear
    print("light of the hare", (hare[..., :3].sum((0, 1)) / hare[..., 3].sum()).round(3), "of the snow", before[..., :3].mean((0, 1)).round(3),
          "darkest", change.min().round(2), "lightest", change.max().round(2))
    with open(os.path.join(folder, f"{frame:04}.bin"), "wb") as f:
        np.array(hare_box, np.int32).tofile(f)
        np.array([y], np.float32).tofile(f)
        np.ascontiguousarray(np.concatenate([light, hare[..., 3:]], 2).astype(np.float32)).tofile(f)
        np.array(snow_box, np.int32).tofile(f)
        np.ascontiguousarray(np.concatenate([change, depth[..., None]], 2).astype(np.float32)).tofile(f)
    print("saved", os.path.join(folder, f"{frame:04}.bin"), f"{time.time() - begin:.0f} s together")


main()
