"""Stage 0: where and when does the bear walk? Uses the exact depth map of the finished forest. No rendering.

./tools/win/blender.ps1 blender/forest_bear/path.py --number 01    needs out/model/cutout.png from check_model.py

The path is the reindeer's, bent back from the branch on the right. The bear stops at another place.
"""
import importlib.util
import os
import sys

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("reindeer_path", os.path.join(here, "..", "forest_reindeer", "path.py"))
way = importlib.util.module_from_spec(spec)
spec.loader.exec_module(way)
forest, ground, W, H, F, EYE = way.forest, way.ground, way.W, way.H, way.F, way.EYE

LONG, HIGH = 1.75, 1.05     # of the bear, metres
SPEED, BEGIN = 1.15, .75    # m/s, the included walk at this size; seconds before it starts
STOP, STAY = .6, 4.2        # x where it stops, and for how many seconds


def bent():
    """The reindeer's path as in forest_reindeer/move.py, one place for each centimetre."""
    line = way.route(way.PLANS["A"]["points"])
    u, w = np.clip((line[:, 0] - 6) / 4.5, 0, 1), np.clip((line[:, 0] - 10) / 4.5, 0, 1)
    line = line + np.stack([0 * u, .9 * u ** 2 * (3 - 2 * u) - 1.3 * w ** 2 * (3 - 2 * w)], 1)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    even = np.arange(0, s[-1], .01)
    return np.stack([np.interp(even, s, line[:, k]) for k in (0, 1)], 1)


def plan(depth, line, stop):
    """Place for each of the 900 frames, and the share of the bear that is seen."""
    t = np.arange(900) / 30
    first = next(i for i in range(len(line)) if way.seen(depth, *line[i], LONG, HIGH)[0] > 0)
    rest = int(np.argmin(np.abs(line[:, 0] - stop)))
    arrive = BEGIN + (rest - first) / 100 / SPEED + .5
    leave = arrive + STAY
    where = np.where(t < leave, np.minimum(first + np.maximum(t - BEGIN, 0) * SPEED * 100, rest), rest + (t - leave - .3) * SPEED * 100)
    where = np.where(t > leave, np.maximum(where, rest), where).astype(int)
    spot = line[np.clip(where, 0, len(line) - 1)]
    share = np.array([way.seen(depth, *p, LONG, HIGH)[0] if w < len(line) else 0 for w, p in zip(where, spot)])
    return spot, share, arrive, leave


def tracks(depth, spot, leave):
    """When and where the last footprints are made that can be seen."""
    out = []
    for i in range(0, 900, 3):
        x, y = spot[i]
        a, b = np.meshgrid(x + np.linspace(-.2, .2, 9), y + np.linspace(-.2, .2, 9))
        u, v = (W / 2 + F * a / b).astype(int), (H * forest["HORIZON"] - F * (ground(a, b) - EYE) / b).astype(int)
        inside = (u >= 0) & (u < W) & (v >= 0) & (v < H)
        if i / 30 > leave and (inside & (depth[np.clip(v, 0, H - 1), np.clip(u, 0, W - 1)] > b - .35)).mean() > .15:
            out.append((i / 30, round(float(x), 1)))
    return out


def main():
    number = sys.argv[sys.argv.index("--number") + 1]
    review = os.path.join(here, "review")
    os.makedirs(review, exist_ok=True)
    names = [os.path.join(review, f"{kind}_{number}.png") for kind in ("path_from_above", "sizes_in_forest")]
    if any(os.path.exists(n) for n in names):
        raise SystemExit("ERROR: this number is used already, choose a new one")
    picture, depth = way.load()
    tone, write = (way.functions("prepare.py")[n] for n in ("tone", "write"))
    right = bent()
    for label, line, stop in (("left to right", right, STOP), ("right to left", right[::-1], STOP)):
        spot, share, arrive, leave = plan(depth, line, stop)
        on, late = np.nonzero(share > .005)[0], tracks(depth, spot, leave)
        print(f"{label}: seen {on[0] / 30:.1f}-{on[-1] / 30:.1f} s, stops {arrive:.1f}, walks on {leave:.1f}, last tracks {late[-12:]}")
    spot, share, arrive, leave = plan(depth, right, STOP)

    # From above: 60 pixels a metre
    k, x0, y1 = 60, -14, 21
    gx, gy = np.meshgrid(x0 + (np.arange(28 * k) + .5) / k, y1 - (np.arange(14 * k) + .5) / k)
    z = np.asarray(ground(gx, gy))
    top = np.repeat((.62 + .3 * (z - z.min()) / np.ptp(z))[..., None], 3, 2).astype(np.float32)
    top[np.abs(gx) > gy * .5 / forest["FOCAL"]] *= .55
    for _, tx, ty, high, *_ in forest["NEAR"]:
        top[np.hypot(gx - tx, gy - ty) < high * 3.2] = (.10, .30, .18)
    for (x, y), r in [(p, 3) for p in right[::12]] + [(spot[int(arrive * 30) + 5], 11)]:
        a, b = int((x - x0) * k), int((y1 - y) * k)
        top[max(b - r, 0):max(b + r, 0), max(a - r, 0):max(a + r, 0)] = (.85, .1, .1)
    write(names[0], top)

    # In the forest: the model's own outline at the right size and distance, hidden by what stands nearer
    image = bpy.data.images.load(os.path.join(here, "out", "model", "cutout.png"))
    w, h = image.size
    a = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(a)
    cut = a.reshape(h, w, 4)                     # lowest row first, WIDE metres wide
    wide = 2.4
    shown = tone(picture)
    for second in (4.5, arrive + 1.5, leave + 6):
        x, y = spot[int(second * 30)]
        base = float(ground(x, y)) - .06
        us = np.arange(int(W / 2 + F * (x - wide / 2) / y), int(W / 2 + F * (x + wide / 2) / y))
        vs = np.arange(int(H * forest["HORIZON"] - F * (base + wide * h / w - EYE) / y), int(H * forest["HORIZON"] - F * (base - EYE) / y))
        us, vs = us[(us >= 0) & (us < W)], vs[(vs >= 0) & (vs < H)]
        col = np.clip((((us + .5 - W / 2) * y / F - x) / wide + .5) * w, 0, w - 1).astype(int)
        row = np.clip(((H * forest["HORIZON"] - vs - .5) * y / F + EYE - base) / wide * w, 0, h - 1).astype(int)
        part = cut[row][:, col]
        r = np.s_[vs[0]:vs[-1] + 1, us[0]:us[-1] + 1]
        free = (part[..., 3] > .5) & (depth[r] > y - .3)
        shown[r] = np.where(free[..., None], part[..., :3] * np.array([.20, .13, .09]), shown[r])
        print(f"at {second:.1f} s: x {x:.1f}, distance {y:.1f} m, {LONG * F / y / 2:.0f} px long, {HIGH * F / y / 2:.0f} px high at 1920, "
              f"seen {share[int(second * 30)] * 100:.0f} %")
    write(names[1], shown[::2, ::2])
    print("saved", *names)


main()
