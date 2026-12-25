"""Stage 0: where can the reindeer walk? Uses the exact depth map of the finished forest. No rendering.

./tools/win/blender.ps1 blender/forest_reindeer/path.py --survey     how much of a standing female is seen at each place
./tools/win/blender.ps1 blender/forest_reindeer/path.py --number 01  the paths from above, their times, and sizes in the forest
"""
import os
import sys

import bpy  # noqa: F401  (brings numpy and OpenImageIO)
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
W, H = 3840, 2160


def functions(name):
    """The functions of a snowfall script, without running its main()."""
    path = os.path.join(here, "..", "snowfall", name)
    text = open(path, encoding="utf-8").read().rstrip()
    if not text.endswith("\nmain()"):
        raise SystemExit("ERROR: " + name + " has changed, check path.py")
    space = {"__file__": path, "__name__": "snowfall"}
    exec(compile(text[:-len("main()")], path, "exec"), space)
    return space


forest = functions("scene.py")
ground = forest["ground"]
EYE, F = float(ground(0, 0)) + forest["EYE"], forest["FOCAL"] * W


def load():
    """Picture (linear) and depth map from scene.bin."""
    with open(os.path.join(here, "..", "snowfall", "cache", "final", "scene.bin"), "rb") as f:
        w, h, dw, dh = np.fromfile(f, np.int32, 4)
        if (w, h, dw, dh) != (W, H, W, H):
            raise SystemExit(f"ERROR: scene.bin is {w}x{h}, depth {dw}x{dh}")
        picture = np.fromfile(f, np.float32, w * h * 3).reshape(h, w, 3)
        f.seek(int(h) * 12, 1)
        return picture, np.fromfile(f, np.float32, dw * dh).reshape(dh, dw)


def seen(depth, x, y, long, high):
    """Shares of an upright box from the side: (seen, hidden by something nearer, outside the picture)."""
    z = float(ground(x, y))
    u = np.linspace(x - long / 2, x + long / 2, 60) * F / y + W / 2
    v = H * forest["HORIZON"] - F * (z + np.linspace(.05, high, 40) - EYE) / y
    u, v = np.meshgrid(u.astype(int), v.astype(int))
    inside = (u >= 0) & (u < W) & (v >= 0) & (v < H)
    free = depth[np.clip(v, 0, H - 1), np.clip(u, 0, W - 1)] > y - .3
    return (inside & free).mean(), (inside & ~free).mean(), (~inside).mean()


def survey(depth):
    xs = np.arange(-12, 12.6, .5)
    print("percent of a 1.9 x 0.95 m box that is seen (- = nothing)")
    print("  y\\x " + " ".join(f"{x:4.0f}" if x % 1 == 0 else "   ." for x in xs))
    for y in np.arange(11, 17.1, .5):
        print(f"{y:5.1f} " + " ".join("   -" if s < .005 else f"{s * 100:4.0f}" for s in (seen(depth, x, y, 1.9, .95)[0] for x in xs)))
    print("percent that is hidden by a tree or drift (the rest is outside the picture)")
    for y in np.arange(11, 17.1, .5):
        print(f"{y:5.1f} " + " ".join(f"{seen(depth, x, y, 1.9, .95)[1] * 100:4.0f}" for x in xs))


def survey_tracks(depth):
    """How much of the snow surface itself is seen, in 50 x 50 cm squares: footprints vanish where a rise hides them."""
    xs = np.arange(-11, 12.6, .5)
    print("percent of the ground that is seen, and how flat it looks: pixels at 1920 for each metre away from the camera")
    print("  y\\x " + " ".join(f"{x:4.0f}" if x % 1 == 0 else "   ." for x in xs))
    a, b = np.meshgrid(np.linspace(-.25, .25, 12), np.linspace(-.25, .25, 12))

    def row(x, y):
        return H * forest["HORIZON"] - F * (ground(x, y) - EYE) / y

    for y in np.arange(12, 18.1, .5):
        shares, flat = [], []
        for x in xs:
            u, v = (W / 2 + F * (x + a) / (y + b)).astype(int), row(x + a, y + b).astype(int)
            inside = (u >= 0) & (u < W) & (v >= 0) & (v < H)
            far = depth[np.clip(v, 0, H - 1), np.clip(u, 0, W - 1)]
            shares.append((inside & (far > y + b - .35)).mean() * 100)
            flat.append(float(row(x, y - .5) - row(x, y + .5)) / 2)
        print(f"{y:5.1f} " + " ".join(f"{s:4.0f}" for s in shares) + "\n   px " + " ".join(f"{s:4.0f}" for s in flat))


# Two possible visits. points: x, y of the mother's path. 'back' = she turns round at the last point and leaves the way she came.
PLANS = {
    # Chosen by the user. From x = 1 to 5 m the drift hides the tracks, and from 9.5 m the tree on the right.
    "A": dict(points=[(-12.6, 16.2), (-7.5, 15.0), (-1.2, 14.4), (3, 15.0), (9, 15.0), (13.5, 16.6)], stop=-1.2, eat=5.0, turn=0),
    "B": dict(points=[(-12.6, 15.7), (-7, 14.4), (-3.5, 13.4)], stop=-3.5, eat=6.0, turn=2.5)}
SPEED, BEGIN = 1.3, .75  # m/s, as measured from the video; seconds before she starts. Nothing may be seen before 1.0 s


def route(points):
    """A smooth line through the points, one place for each centimetre walked."""
    p = np.array(points, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, 400, endpoint=False)[:, None]
    line = np.vstack([.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
                      for a, b, c, d in zip(q[:-3], q[1:-2], q[2:-1], q[3:])])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    even = np.arange(0, s[-1], .01)
    return np.stack([np.interp(even, s, line[:, 0]), np.interp(even, s, line[:, 1])], 1)


def visit(depth, plan):
    """Places of both animals for 900 frames, and the share of each that is seen."""
    line, t = route(plan["points"]), np.arange(900) / 30
    if plan["turn"]:
        line = np.vstack([line, line[::-1]])
    x = line[:, 0]
    first = next(i for i in range(len(x)) if seen(depth, *line[i], 1.9, 1.6)[0] > 0)
    stop = int(np.argmin(np.abs(x[:len(x) // 2 if plan["turn"] else None] - plan["stop"])))
    out = []
    for lag, late, size in ((0, 0, 1), (230, .5, .7)):
        # The calf starts 2.3 m behind her and stops 1.9 m behind her. It leaves a second later and catches up.
        rest = stop - (190 if lag else 0)
        go = BEGIN + (rest - (first - lag)) / 100 / SPEED + .5
        leave = BEGIN + (stop - first) / 100 / SPEED + .5 + plan["eat"] + plan["turn"] + late
        end = stop + (190 if lag and plan["turn"] else 0)  # after turning round it stands on her new way, still behind her
        restart = end if plan["turn"] and not lag else rest if not plan["turn"] else 2 * stop - rest - 380
        a = first - lag + np.maximum(t - BEGIN, 0) * SPEED * 100
        b = restart + np.maximum(t - leave - .5, 0) * SPEED * (1.06 if lag else 1) * 100
        where = np.where(t < go, np.minimum(a, rest), np.maximum(b, rest if not plan["turn"] else restart)).astype(int)
        spot = line[np.clip(where, 0, len(line) - 1)] + (0, .35 if lag else 0)
        share = np.array([0 if w < 0 or w >= len(line) else seen(depth, *p, 1.9 * size, 1.6 if size == 1 else .75)[0]
                          for w, p in zip(where, spot)])
        out.append((spot, share, size, (go, leave)))
    return line, out


def draw(depth, picture):
    prepare = functions("prepare.py")
    review = os.path.join(here, "review")
    os.makedirs(review, exist_ok=True)
    number = sys.argv[sys.argv.index("--number") + 1]
    names = [os.path.join(review, f"{kind}_{number}.png") for kind in ("path_from_above", "sizes_in_forest")]
    if any(os.path.exists(n) for n in names):
        raise SystemExit("ERROR: this number is used already, choose a new one")
    colours = ((1, .45, .1), (.1, .9, .5))
    # From above: 60 pixels a metre, the camera below the picture's lower edge
    k, x0, y1 = 60, -14, 21
    top = np.ones((14 * k, 28 * k, 3), np.float32)
    gx, gy = np.meshgrid(x0 + (np.arange(28 * k) + .5) / k, y1 - (np.arange(14 * k) + .5) / k)
    z = np.asarray(ground(gx, gy))
    top *= (.62 + .3 * (z - z.min()) / np.ptp(z))[..., None]
    top[np.abs(gx) > gy * .5 / forest["FOCAL"]] *= .55
    for name, tx, ty, high, *_ in forest["NEAR"]:
        top[np.hypot(gx - tx, gy - ty) < high * 3.2] = (.10, .30, .18)

    def dots(image, u, v, r, colour):
        for a, b in zip(np.atleast_1d(u).astype(int), np.atleast_1d(v).astype(int)):
            image[max(b - r, 0):max(b + r, 0), max(a - r, 0):max(a + r, 0)] = colour

    # Darker = outside the picture, green = trees, square = where they eat, red = plan A, blue = plan B
    plans = {}
    for name, plan in PLANS.items():
        line, both = plans[name] = visit(depth, plan)
        dots(top, (line[::12, 0] - x0) * k, (y1 - line[::12, 1]) * k, 3, (.85, .1, .1) if name == "A" else (.1, .2, .9))
        sx, sy = line[int(np.argmin(np.abs(line[:, 0] - plan["stop"])))]
        dots(top, (sx - x0) * k, (y1 - sy) * k, 10, (.85, .1, .1) if name == "A" else (.1, .2, .9))
        for who, (spot, share, size, times) in zip(("mother", "calf"), both):
            on = np.nonzero(share > .005)[0]
            print(f"plan {name} {who}: seen {on[0] / 30:.1f}-{on[-1] / 30:.1f} s, stops {times[0]:.1f}, walks on {times[1]:.1f}, "
                  f"last frame {'still seen' if share[-1] > .005 else 'clear'}")
            # Footprints that can be seen (over 15 % of the ground there), and when they are made
            marks = []
            for i in range(0, 900, 3):
                x, y = spot[i]
                gx1, gy1 = np.meshgrid(x + np.linspace(-.2, .2, 9), y + np.linspace(-.2, .2, 9))
                u = (W / 2 + F * gx1 / gy1).astype(int)
                v = (H * forest["HORIZON"] - F * (ground(gx1, gy1) - EYE) / gy1).astype(int)
                inside = (u >= 0) & (u < W) & (v >= 0) & (v < H)
                if (inside & (depth[np.clip(v, 0, H - 1), np.clip(u, 0, W - 1)] > gy1 - .35)).mean() > .15:
                    marks.append((i / 30, x))
            late = [m for m in marks if m[0] > times[1] + 1]
            print(f"   tracks that can be seen, made after the stop: x {late[0][1]:.1f} to {late[-1][1]:.1f}, with hidden parts between, "
                  f"the last at {late[-1][0]:.1f} s; of these x > 5: {[round(m[1], 1) for m in late if m[1] > 5][::4]}")
    # In the forest: outlines at the right size and distance, hidden by what stands nearer
    shown = prepare["tone"](picture)
    line, both = plans["A"]
    leave = both[0][3][1]
    for second in (4.0, leave - 2.5, leave + 6):
        i = int(second * 30)
        for (spot, share, size, _), colour in zip(both, colours):
            x, y = spot[i]
            z0 = float(ground(x, y))
            u = lambda m: int(W / 2 + F * m / y)
            v = lambda m: int(H * forest["HORIZON"] - F * (z0 + m - EYE) / y)
            # body, legs, neck and head, antlers (metres from the middle of the animal, which walks to the right)
            for a, b, low, high in ((-.75, .25, .46, .95), (-.70, -.60, 0, .46), (.0, .1, 0, .46), (.25, .80, .60, .88),
                                    *(((.55, .65, .88, 1.45),) if size == 1 else ())):
                r = np.s_[v(high * size):v(low * size), max(u(x + a * size), 0):max(u(x + b * size), 0)]
                free = depth[r] > y - .3
                shown[r] = np.where(free[..., None], .35 * shown[r] + .65 * np.array(colour), shown[r])
            print(f"at {second:.1f} s: x {x:.1f}, distance {y:.1f} m, {1.9 * size * F / y / 2:.0f} px long and {.95 * size * F / y / 2:.0f} px "
                  f"high at the shoulder at 1920, seen {share[i] * 100:.0f} %")
    for path, image in ((names[0], top), (names[1], shown[::2, ::2])):
        prepare["write"](path, image)
        print("saved", path)


if __name__ == "__main__":
    if "--survey" in sys.argv:
        survey(load()[1])
    elif "--tracks" in sys.argv:
        survey_tracks(load()[1])
    else:
        light, far = load()
        draw(far, light)
