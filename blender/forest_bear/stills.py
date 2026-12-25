"""Stage 1B: the bear in the forest, three stills, as layers for tools/render/snowfall_hare.c.

./tools/win/blender.ps1 blender/forest_bear/stills.py --folder stills_01 [--only 0|1|2] [--samples 96]
    then snowfall_hare.exe <scene.bin> 1920 30 1.7 blender/forest_bear/out/stills_01 layers=blender/forest_bear/cache/stills_01 <frames - 1>

The layers are made as in forest_reindeer/stills.py. The prints come from the bear's own walk, so they lie where its feet land.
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
from bear import Bear  # noqa: E402


def functions(folder, name):
    """The functions of another script, without running its main()."""
    file = os.path.join(here, "..", folder, name)
    text = open(file, encoding="utf-8").read().rstrip()
    if not text.endswith("\nmain()"):
        raise SystemExit("ERROR: " + name + " has changed, check stills.py")
    space = {"__file__": file, "__name__": "one"}
    exec(compile(text[:-len("main()")], file, "exec"), space)
    return space


one, route = functions("forest_hare", "forest.py"), functions("forest_bear", "path.py")
forest, prepare, plain, box, project, press = (one[n] for n in ("forest", "prepare", "plain", "box", "project", "press"))
W, H = 3840, 2160
MIDDLE = Matrix.Translation((0, .27, 0))   # the middle of the body on the path
SINK = .075                                # metres into the snow
FEET = [(end + side, end == "LegB") for end in ("LegB", "LegF") for side in "LR"]
LONG, WIDE, DEEP = (.150, .215), (.150, .135), (.075, .080)     # prints of the front and the hind foot


def spread(mask, r):
    """The mask grown by r pixels in each direction."""
    for axis in (0, 1):
        sums = np.cumsum(np.pad(mask.astype(int), [(r + 1, r) if a == axis else (0, 0) for a in (0, 1)]), axis)
        n = mask.shape[axis]
        mask = np.take(sums, np.arange(n) + 2 * r + 1, axis) - np.take(sums, np.arange(n), axis) > 0
    return mask


def behind(light, hidden, picture):
    """Cuts away what is hidden. A stalk is thinner than its pixels, which also hold bright snow: there the bear is only darkened."""
    thick = spread(~spread(~hidden, 4), 5) & hidden
    thin = hidden & ~thick
    tone = picture.mean(2)
    snow = np.maximum.reduce([np.roll(tone, s, 1) for s in range(-8, 9, 2)])
    share = np.where(thin, np.clip(1 - tone / np.maximum(snow, 1e-4), 0, 1), 0)
    light = light.copy()
    light[..., :3] *= 1 - .7 * share[..., None]
    return np.where(thick[..., None], 0, light)


class Walk:
    """Where and when each foot stands in the model's own walk. Metres forward from the middle of the body."""
    def __init__(self, bear):
        self.bear, self.stride = bear, route["SPEED"] * 30 / 24
        self.points = [bear.w[:, [n.startswith((f + "Ankle", f + "Digit")) for n in bear.names]].sum(1) > .5 for f, _ in FEET]
        places = []
        for f in range(30):
            bear.walk(f + 1)
            places.append(self.feet())
        places = np.array(places)                                # frame, foot, (forward, to the camera's side, lowest)
        self.land = []
        for i in range(4):
            # It stands when it hardly moves over the ground: the longest such time in the walk
            speed = np.roll(places[:, i, 0], -1) - places[:, i, 0] + self.stride / 30
            down = np.abs(speed) < .45 * self.stride / 30
            runs = [[f for f in range(a, a + 30) if down[[g % 30 for g in range(a, f + 1)]].all()] for a in range(30) if down[a] and not down[a - 1]]
            run = max(runs, key=len)
            start = run[0]
            at = [places[f % 30, i, 0] + self.stride * f / 30 for f in run]
            self.land.append((start, float(np.mean(at)), float(np.mean([places[f % 30, i, 1] for f in run]))))
            print(f"{FEET[i][0]}: lands in frame {start + 1}, down {len(run)} of 30, slides {np.ptp(at) * 100:.0f} cm")

    def feet(self):
        """Middle of each foot, forward and sideways, and its lowest point, in the present pose."""
        bones, out = self.bear.bones(MIDDLE), []
        for mine in self.points:
            each = np.einsum("vn,nij->vij", self.bear.w[mine], bones)
            p = np.einsum("nij,nj->ni", each[:, :, :3], self.bear.p[mine]) + each[:, :, 3]
            out.append((-(p[:, 1].min() + p[:, 1].max()) / 2, p[:, 0].mean(), p[:, 2].min()))
        return np.array(out)

    def marks(self, frame):
        """Prints behind the bear and under it: metres forward from its middle now, sideways, is it a hind foot. frame None: it stands."""
        out, now = [], self.feet()
        for i, (_, hind) in enumerate(FEET):
            start, along, side = self.land[i]
            f = 30 if frame is None else frame - 1
            for k in range(-14, 2):
                at = along + self.stride * (k - f / 30)
                if start + 30 * k <= f and (frame is not None or at < now[i, 0] - .30):
                    out.append((at, side, hind))
            if frame is None:
                out.append((now[i, 0], now[i, 1], hind))
        return out


def pose(bear, number):
    """The frame of the walk, or None when the bear stands."""
    if number == 1:                                              # nose up, a little towards the camera
        bear.use("BlackBear_Idle")
        bear.turn("Neck1", -10)
        bear.turn("Head", -16)
        bear.turn("Neck2", 24, "Z")
        return None
    frame = (26, None, 11)[number]
    bear.walk(frame, 12)
    return frame


def main():
    args = sys.argv[sys.argv.index("--") + 1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    folder = os.path.join(here, "cache", option("--folder", "stills_01"))
    for d in (folder, os.path.join(here, "out", os.path.basename(folder))):
        os.makedirs(d, exist_ok=True)
    begin, scene, samples = time.time(), bpy.context.scene, int(option("--samples", 96))
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    height = one["snow_height"]()
    picture, far = route["way"].load()
    line = route["bent"]()[::-1]                                 # from right to left
    spot, share, arrive, leave = route["plan"](far, line, route["STOP"])
    bear = Bear()
    walk = Walk(bear)
    mine = [bear.skin, bear.hair, bear.snow, bear.claws] + [o for o, _ in bear.eyes]
    with bpy.data.libraries.load(os.path.join(forest["shared"], "Snow", "Snow.blend"), link=False) as (_, dst):
        dst.materials = ["Snow"]
    white = dst.materials[0]
    forest["ground"] = height
    forest["grid"]("front", -12, 12, 8, 12.65, .04, white)
    untouched = forest["grid"]("untouched", -14, 14, 12.6, 18.5, .014, white)
    forest["grid"]("behind", -30, 30, 18.4, 45, .10, white, .3)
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
    bpy.context.view_layer.use_pass_z = True
    scene.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
    scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    scene.render.image_settings.color_depth = "32"
    print(f"scene built in {time.time() - begin:.0f} s", flush=True)

    for number in [int(option("--only", 0))] if "--only" in args else range(3):
        second, rng = (4.5, arrive + 1.5, leave + 6)[number], np.random.default_rng(5)
        frame = int(second * 30)
        px, py = spot[frame]
        i = int(np.argmin(np.hypot(*(line - (px, py)).T)))

        def on_path(forward, side):
            """Place on the bent path, 'side' metres towards the camera, and the direction there."""
            j = int(np.clip(round(i + forward * 100), 5, len(line) - 6))
            d = line[j + 5] - line[j - 5]
            a = math.atan2(d[1], d[0])
            return line[j, 0] - side * math.sin(a), line[j, 1] + side * math.cos(a), a

        step_frame = pose(bear, number)
        _, _, a = on_path(0, 0)
        prints = []
        for forward, side, hind in walk.marks(step_frame):
            x, y, b = on_path(forward, side)
            prints.append((x + rng.normal(0, .008), y + rng.normal(0, .008), b + rng.normal(0, .08), LONG[hind], WIDE[hind],
                           DEEP[hind] * rng.uniform(.75, 1.2)))
        reach = np.array([-.45, .50])                            # hind and front feet
        low = [float(np.mean(height(px + d * math.cos(a) + np.linspace(-.1, .1, 5), np.full(5, py + d * math.sin(a))))) for d in reach]
        tilt = math.atan2(low[1] - low[0], reach[1] - reach[0])
        z = low[0] - reach[0] * math.tan(tilt) - SINK - float(walk.feet()[:, 2].min())
        skin = bear.update(Matrix.Translation((px, py, z)) @ Matrix.Rotation(a + math.pi / 2, 4, "Z") @ Matrix.Rotation(-tilt, 4, "X") @ MIDDLE)
        seen = project(skin, eye) / 2
        print(f"still {number}, frame {frame}: x {px:.1f}, distance {py:.1f}, slope {math.degrees(tilt):.0f} degrees, {np.ptp(seen[:, 0]):.0f} x "
              f"{np.ptp(seen[:, 1]):.0f} px at 1920, {share[frame] * 100:.0f} % seen, {len(prints)} prints", flush=True)
        forest["ground"] = press(height, prints)
        printed = forest["grid"]("printed", -14, 14, 12.6, 18.5, .014, white)
        forest["ground"] = plain
        lands = [o for o in bpy.data.objects if o.type == "MESH" and o not in mine]
        body_box = box(project(skin, eye), 30)
        spots = np.array([(m[0], m[1], float(height(np.array(m[0]), np.array(m[1])))) for m in prints if abs(m[0]) < .8 * m[1]])
        around = np.array([(x, y, float(skin[:, 2].min())) for x in (skin[:, 0].min() - 1, skin[:, 0].max() + 1)
                           for y in (skin[:, 1].min() - .8, skin[:, 1].max() + .8)])
        snow_box = box(np.vstack([project(spots, eye), project(around, eye)]), 30)

        untouched.hide_render = True
        for o in lands:
            o.is_holdout = True
        light, near = one["render"](f"bear_{number}", body_box, samples, folder)
        for o in lands:
            o.is_holdout = False
        for o in mine:
            o.visible_camera = False
        after, _ = one["render"](f"after_{number}", snow_box, samples, folder)
        for o in mine:
            o.visible_camera, o.hide_render = True, True
        printed.hide_render, untouched.hide_render = True, False
        before, depth = one["render"](f"before_{number}", snow_box, samples, folder)
        for o in mine:
            o.hide_render = False
        bpy.data.objects.remove(printed)

        # Cut away what a tree, stalk or drift hides
        x0, y0, w, h = body_box
        mine_at = np.where((light[..., 3] > .02) & (near < 40), near, py)
        hidden = far[y0:y0 + h, x0:x0 + w] < mine_at - .30
        light = behind(light, hidden, picture[y0:y0 + h, x0:x0 + w])
        cover = light[..., 3:]
        clear = np.exp(-np.maximum(mine_at - prepare["CLEAR"], 0) / prepare["HAZE"])[..., None]
        fog = prepare["sky"](H)[int(H * (prepare["HORIZON"] - .13))] * np.array([.86, .98, 1.02])
        colour = light[..., :3] * prepare["BLUE"] * prepare["LIGHT"] * clear + fog * (1 - clear) * cover
        change = np.where((before[..., 3:] > .99) & (after[..., 3:] > .99), after[..., :3] / np.maximum(before[..., :3], 1e-3), 1)
        change = np.clip(change, .2, 1.5) - 1
        change = 1 + change * forest["step"](.008, .035, np.abs(change).mean(2))[..., None] * \
            np.exp(-np.maximum(np.minimum(depth, 100) - prepare["CLEAR"], 0) / prepare["HAZE"])[..., None]
        with open(os.path.join(folder, f"{frame:04}.bin"), "wb") as f:
            np.array(body_box, np.int32).tofile(f)
            # 2 m nearer than it is: the drawing program would otherwise cut out the stalks again, with their bright pixels
            np.array([py - 2], np.float32).tofile(f)
            np.ascontiguousarray(np.concatenate([colour, cover], 2).astype(np.float32)).tofile(f)
            np.array(snow_box, np.int32).tofile(f)
            np.ascontiguousarray(np.dstack([change, depth]).astype(np.float32)).tofile(f)
        print(f"saved {frame:04}.bin, {hidden[near < 40].mean() * 100:.0f} % of the bear is behind something, mean light "
              f"{(colour.sum((0, 1)) / max(cover.sum(), 1)).round(3)}, {time.time() - begin:.0f} s together", flush=True)


main()
