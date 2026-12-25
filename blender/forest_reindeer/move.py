"""Stage 2: the whole visit of both reindeer as movement only, 900 frames. No rendering.

./tools/win/blender.ps1 blender/forest_reindeer/move.py

Writes cache/visit_mother.txt and visit_calf.txt (one long line a frame, see reindeer.c) and cache/visit.npz (places, feet, prints).
Then, for each animal: Get-Content .../visit_mother.txt | reindeer.exe model 0 hairs .../visit_mother.rdr

Every footfall is planned on the ground first, and the body moves over the feet. A planted foot has one fixed place, so it cannot slide.
"""
import math
import os
import sys

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import path as way  # noqa: E402
from move_ground import height  # noqa: E402

FPS, N = 30, 900
SINK = .085
LINE = way.route(way.PLANS["A"]["points"])
# The chosen path went through a low branch of the tree on the right (x 10.9, y 15.6). From x = 6 m on it bends
# farther back, and behind the tree it goes straight on, so that the tree hides them soon enough.
_u, _w = np.clip((LINE[:, 0] - 6) / 4.5, 0, 1), np.clip((LINE[:, 0] - 10) / 4.5, 0, 1)
_bent = LINE + np.stack([0 * _u, .9 * _u ** 2 * (3 - 2 * _u) - 1.3 * _w ** 2 * (3 - 2 * _w)], 1)
_s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(_bent, axis=0).T))])
_i = int(np.argmax(LINE[:, 0] > 6))
LINE = np.vstack([LINE[:_i], np.stack([np.interp(np.arange(_s[_i], _s[-1], .01), _s, _bent[:, k]) for k in (0, 1)], 1)])
# right hind, right front, left hind, left front: beginning in the cycle, place behind or before the middle, share on the ground, side, lift
LEGS = ((0, -.375, .70, .088, .085), (.29, .265, .66, .080, .125), (.5, -.375, .70, -.088, .085), (.79, .265, .66, -.080, .125))


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def keys(t, *points):
    """A soft curve through (second, value) points."""
    out = points[0][1]
    for (a, u), (b, w) in zip(points[:-1], points[1:]):
        out = out + (w - u) * smooth((t - a) / (b - a))
    return out


def drift(t, seed, each):
    """Slow, uneven wandering between -1 and 1, a new value every 'each' seconds."""
    r = np.random.default_rng(seed).uniform(-1, 1, 200)
    i = np.asarray(t, float) / each
    k = np.floor(i).astype(int)
    return r[k] + (r[k + 1] - r[k]) * smooth(i - k)


class Animal:
    def __init__(self, calf, start, stop, begin, speed, eat, creep, after, seed):
        self.calf, self.size = calf, .70 if calf else 1.
        self.stride = (1.22 if calf else 1.18) * self.size
        self.rng = np.random.default_rng(seed)
        fine_t = self.t = np.arange(0, 31, 1 / 240)
        slow, quick = 1.35, 1.0                                    # seconds of slowing down and of setting off
        wander = 1 + .05 * drift(fine_t, seed + 1, 1.7)
        length = stop - start
        go = (length - speed * slow / 2) / speed
        for _ in range(20):                                        # find the time that brings it exactly to the stop
            v = speed * wander * np.clip((begin + go + slow - fine_t) / slow, 0, 1) * (fine_t >= begin)
            go += (length - v.sum() / 240) / speed
        self.stopped = begin + go + slow
        self.leaves = self.stopped + eat
        away = np.interp(fine_t - self.leaves, *after) * wander * smooth((fine_t - self.leaves) / quick) * (fine_t >= self.leaves)
        self.creep_at = self.stopped + 3.45
        self.creep = creep
        step = creep * smooth((fine_t - self.creep_at) / .9)
        self.stop, self.start = stop, start
        self.s = start + np.cumsum(v + away) / 240 + step
        self.v = v + away
        self.phase0 = self.rng.uniform(0, 1)                       # its own rhythm
        self.feet = [self.plan(i) for i in range(4)]

    def when(self, s, after=0.):
        """The second when it has come to s."""
        i = np.searchsorted(self.s, s)
        return max(float(self.t[min(i, len(self.t) - 1)]), after)

    def place(self, s):
        """x, y and direction after s metres. The calf walks a little farther away than its mother."""
        def spot(q):
            i = np.clip(q * 100, 0, len(LINE) - 1)
            p = np.array([np.interp(i, np.arange(len(LINE)), LINE[:, k]) for k in (0, 1)])
            p = p + (q * 100 - i) * ((LINE[1] - LINE[0]) if q < 0 else (LINE[-1] - LINE[-2]))  # straight on past both ends of the line
            return np.array([p[0], p[1] +(.35 + .25 * math.exp(-((q - self.stop) / 1.6) ** 2) if self.calf else 0)])
        a, b = spot(s - .25), spot(s + .25)
        return (*spot(s), math.atan2(b[1] - a[1], b[0] - a[0]))

    def ground(self, along, side):
        x, y, a = self.place(along)
        return np.array([x + side * math.sin(a), y - side * math.cos(a)])

    def plan(self, i):
        """The places where foot i stands: [from, to, x, y, depth], and the swings are what is between."""
        off, base, duty, side, _ = LEGS[i]
        k, rng, stride = self.size, self.rng, self.stride
        side, base, half, out = side * k * (.93 if self.calf else 1), base * k, duty * stride / 2, []
        sign = 1 if side > 0 else -1
        rest = self.stop + base + k * ((.085 if i & 1 else -.075) * sign + rng.uniform(-.03, .03))

        def plant(t0, t1, along):
            out.append([t0, t1, *self.ground(along, side + rng.normal(0, .010) * k), k * rng.uniform(.75, 1.15), along])

        # Walking in
        n = math.floor(self.start / stride - off - self.phase0) - 1
        while True:
            land = (n + off + self.phase0) * stride
            if land > self.stop + (1 - duty) * stride:
                break
            lift, goal = land + 2 * half, land + base + half + rng.normal(0, .014) * k
            begins = land - (1 - duty) * stride
            if begins > self.stop - .04 * k:
                break
            t_begin = self.when(begins)
            t0 = min(self.when(land) if land < self.stop - .01 else 99, t_begin + (.42 if begins < self.stop - .5 * k else .50))
            last = goal > rest - .05 * k or land > self.stop
            if out:
                out[-1][1] = t_begin
            if out and last and out[-1][5] > rest - .06 * k:       # it stands well already
                out[-1][1] = 99
                break
            plant(t0 if land > self.start else -1, self.when(lift) if lift < self.stop else 99, rest if last else goal)
            if last:
                out[-1][1] = 99
                break
            n += 1
        out[-1][1] = 99
        self.rest = getattr(self, "rest", {})
        self.rest[i] = rest

        def step(t0, seconds, along):
            out[-1][1] = t0
            plant(t0 + seconds, 99, along)

        # One foot after the other comes to its place, then the small steps while eating
        order = i  # the foot that was left farthest behind is the first
        if abs(out[-1][5] - rest) > .06 * k:
            step(self.stopped + .02 + .30 * order, .30, rest)
        spread = 0
        if not self.calf and i & 1:
            spread = .115 * sign
            step(self.stopped + (2.80 if sign > 0 else 2.36), .33, rest + spread)     # after the digging, which ends at 2.27
        if self.creep:
            step(self.creep_at + .22 * {3: 0, 0: 1, 1: 2, 2: 3}[i], .36, rest + spread + self.creep)

        # Setting off: the right hind foot is the first to leave the ground
        s0, phi, n = self.stop + self.creep, .66, 0
        while (n + off - phi) <= 0.02:
            n += 1
        while True:
            land = s0 + (n + off - phi) * stride
            begins = max(land - (1 - duty) * stride, s0 + .004)
            begins = min(begins, max(out[-1][5] - base + half, s0 + .004)) if land - s0 < stride * 1.05 else begins
            if land > self.s[-1] - .02:
                break
            t0, t1 = self.when(begins), self.when(land)
            out[-1][1] = t0
            plant(min(t1, t0 + .50), 99, land + base + half + rng.normal(0, .014) * k)
            n += 1
        return out

    def foot(self, i, t):
        """World x, y, height of the ground, lift, fold, heel, and whether it stands."""
        plants, k = self.feet[i], self.size
        n = max(j for j, p in enumerate(plants) if p[0] <= t or j == 0)
        p = plants[n]
        low = [float(height(q[2], q[3])) - SINK * q[4] for q in (p, plants[min(n + 1, len(plants) - 1)])]
        if t <= p[1]:
            lift = .0
            heel = max(0, 1 - (p[1] - t) / .15) if p[1] < 90 and self.quick(p[1]) > .3 else 0
            return p[2], p[3], low[0], lift, 0., heel, True
        q = plants[n + 1]
        u = (t - p[1]) / (q[0] - p[1])
        far = min(math.hypot(q[2] - p[2], q[3] - p[3]) / (.5 * self.stride), 1)
        big_step = .45 + .55 * far
        e = smooth(u)
        up = (LEGS[i][4] + .03) * k * big_step * max(math.sin(math.pi * u ** .75), 0) ** 1.2
        fold = big_step * math.sin(math.pi * u ** .7)
        heel = max(0, 1 - u / .25) if self.quick(p[1]) > .3 else 0
        return p[2] + (q[2] - p[2]) * e, p[3] + (q[3] - p[3]) * e, low[0] + (low[1] - low[0]) * e, up, fold, heel, False

    def quick(self, t):
        return float(np.interp(t, self.t, self.v))


line_x = LINE[:, 0]
_, far = way.load()
first = next(i for i in range(len(LINE)) if way.seen(far, *LINE[i], 1.9, 1.6)[0] > 0) / 100
stop = int(np.argmin(np.abs(line_x + 1.2))) / 100
mother = Animal(0, first, stop, way.BEGIN + .2, 1.30, 4.8, .13, ([0, 1, 30], [1.24, 1.33, 1.35]), 11)
calf = Animal(1, first - 2.25, stop - 1.75, way.BEGIN, 1.27, 0, 0, ([0, 30], [1, 1]), 23)
wait = mother.leaves + .8 - calf.stopped
calf = Animal(1, first - 2.25, stop - 1.75, way.BEGIN, 1.27, wait, 0, ([0, .8, 4.2, 5.7, 30], [1.2, 1.5, 1.5, 1.35, 1.34]), 23)
if abs(calf.leaves - mother.leaves - .8) > .05:
    raise SystemExit("ERROR: the calf does not leave when it should")
S, L, s2, l2 =mother.stopped, mother.leaves, calf.stopped, calf.leaves
DIG = [S + .95 + d for d in (0, .47, .90)]                     # three strokes of the right front foot, not quite even


def acts(animal, t):
    """head down (0-1, below 0 = raised), head turned to its right, right ear, left ear, tail."""
    slow, bite = drift(t, 5 + animal.calf, 1.3), drift(t, 7, .23)
    if not animal.calf:
        head = keys(t, (S - .7, 0), (S + .75, .62), (S + 2.0, .66), (S + 2.75, 1), (L - .95, 1), (L - .05, -.16), (L + .7, -.12), (L + 2.2, 0))
        eating = keys(t, (S + 2.6, 0), (S + 2.9, 1), (L - 1.05, 1), (L - .8, 0))
        head += .025 * slow * (1 - eating) + eating * (.035 * bite - .02)
        turn = .10 * eating * drift(t, 9, .7) + keys(t, (L - .4, 0), (L + .05, .42), (L + .65, .42), (L + 1.3, 0)) + .03 * slow
        ears = (.5 * keys(t, (L - .3, 0), (L, 1), (L + .9, 1), (L + 1.2, 0)) + .45 * keys(t, (4.1, 0), (4.3, 1), (4.7, 1), (5.0, 0)),
                -.4 * keys(t, (S + 3.4, 0), (S + 3.5, 1), (S + 3.6, 1), (S + 3.75, 0)) + .4 * keys(t, (L + .2, 0), (L + .4, 1), (L + 1, 1), (L + 1.3, 0)))
        flicks = (S + 3.2, S + 3.45, L + 5.1)
    else:
        head = keys(t, (s2 - .6, 0), (s2 + .5, -.20), (s2 + 2.1, -.16), (s2 + 2.9, .80), (s2 + 3.9, .84), (s2 + 4.6, -.10), (l2 + 1.0, 0)) + .03 * slow
        turn = keys(t, (s2 + .2, 0), (s2 + .65, .62), (s2 + 1.25, .55), (s2 + 1.75, -.40), (s2 + 2.2, -.35), (s2 + 2.7, .08), (l2, .15), (l2 + .7, 0)) + .04 * slow
        ears = (.55 * keys(t, (s2 + .5, 0), (s2 + .65, 1), (s2 + 1.1, 1), (s2 + 1.3, 0)) - .4 * keys(t, (6.2, 0), (6.3, 1), (6.4, 1), (6.55, 0)),
                .55 * keys(t, (s2 + 1.5, 0), (s2 + 1.7, 1), (s2 + 2.3, 1), (s2 + 2.5, 0)))
        flicks = (s2 + 1.0, s2 + 1.22, s2 + 3.3, l2 + 3.7)
    tail = sum(math.exp(-((t - f) / .07) ** 2) for f in flicks)
    return float(head), float(turn), float(ears[0]), float(ears[1]), float(min(tail, 1))


def main():
    out = {}
    for name, a in (("mother", mother), ("calf", calf)):
        k, rows, places, feet, stands = a.size, [], [], [], []
        back = []
        for f in range(N):                                         # the ground under it, softened, so that small lumps do not shake it
            x, y, d = a.place(float(np.interp(f / FPS, a.t, a.s)))
            e = np.linspace(-.22, .22, 9) * k
            back.append([float(np.mean(height(x + (b * k + e) * math.cos(d), y + (b * k + e) * math.sin(d)))) for b in (-.375, .265)])
        back = np.array(back)
        # Where a front foot must reach far down a slope, the whole body sinks a little, softly, before and after it
        need = np.zeros(N)
        for f in range(N):
            x, y, d = a.place(float(np.interp(f / FPS, a.t, a.s)))
            z = back[f].mean() - SINK * k * .95 + .8 * (back[f, 1] - back[f, 0]) / (.64 * k) * .055 * k
            for i in (1, 3):
                fx, fy, fz, up, *_ = a.foot(i, f / FPS)
                ahead = ((fx - x) * math.cos(d) + (fy - y) * math.sin(d)) / k
                need[f] = max(need[f], min(.07, max(0, -(fz + up - z) / k - .06) * .8 * np.clip((ahead - .45) / .15, 0, 1)))
        wide = np.array([need[max(f - 8, 0):f + 9].max() for f in range(N)])
        crouch = k * np.convolve(np.pad(wide, 8, mode="edge"), np.hanning(19)[1:-1] / np.hanning(19).sum(), "valid")
        for f in range(N):
            t = f / FPS
            s = float(np.interp(t, a.t, a.s))
            x, y, d = a.place(s)
            slope = .8 * (back[f, 1] - back[f, 0]) / (.64 * k)
            z = back[f].mean() - SINK * k * .95 + slope * .055 * k - crouch[f]
            walk = float(np.clip(a.quick(t) / 1.0, 0, 1))
            if t < a.stopped + .5:
                turned = s / a.stride - a.phase0
            else:
                turned = (s - a.stop - a.creep) / a.stride + .66
            row, here_feet, here_stand = [], [], []
            for i in range(4):
                fx, fy, fz, up, fold, heel, stand = a.foot(i, t)
                along, side = (fx - x) * math.cos(d) + (fy - y) * math.sin(d), (fx - x) * math.sin(d) - (fy - y) * math.cos(d)
                if i == 1 and not a.calf:
                    for at in DIG:                                 # up and forward, down, and hard back through the snow
                        u = (t - at) / .42
                        if 0 < u < 1:
                            along += float(np.interp(u, [0, .35, .5, .85, 1], [0, .15, .16, -.09, 0]))
                            up += float(np.interp(u, [0, .2, .38, .55, .85, 1], [0, .13, .12, .012, .02, 0]))
                            fold, stand = float(np.interp(u, [0, .2, .45, 1], [0, .55, .1, 0])), False
                row += [along, fz - z, up, side, fold, heel]
                here_feet.append((fx, fy, fz + up))
                here_stand.append(stand)
            rows.append([a.calf, t + .4 * a.calf, turned * a.stride, walk, *(acts(a, t)), *row])
            rows[-1].insert(5, slope)
            places.append((x, y, z, d))
            feet.append(here_feet)
            stands.append(here_stand)
        with open(os.path.join(here, "cache", f"visit_{name}.txt"), "w") as file:
            for r in rows:
                file.write(" ".join([str(r[0]), *(f"{v:.5f}" for v in r[1:])]) + "\n")
        places, stands, rows = np.array(places), np.array(stands), np.array(rows)
        prints = [(*p[2:4], a.place(p[5])[2], p[4] * SINK, p[0], i) for i in range(4) for p in a.feet[i]]
        out |= {f"{name}_place": places, f"{name}_feet": np.array(feet), f"{name}_stands": stands, f"{name}_prints": np.array(prints)}
        share = np.array([way.seen(far, places[f, 0], places[f, 1], 1.9 * k, 1.6 if k == 1 else .75)[0] for f in range(N)])
        on = np.nonzero(share > .005)[0]
        moving = a.v[::8][:N] > .8
        rows = rows[on[0]:on[-1] + 1]
        inside = np.array([[a.foot(i, t)[:2] for t in (f / FPS for f in range(N))] for i in range(4)])
        jump = np.linalg.norm(np.diff(inside, axis=1), axis=2)
        print(f"{name}: seen {on[0] / 30:.1f}-{on[-1] / 30:.1f} s, stops {a.stopped:.1f}, leaves {a.leaves:.1f}, {a.stride:.2f} m a cycle")
        print("  feet on the ground, frames with 0-4: ", np.bincount(stands.sum(1), minlength=5).tolist(), "| when walking:",
              np.bincount(stands[moving].sum(1), minlength=5).tolist())
        print("  fastest foot %.1f m/s, longest reach front %.2f to %.2f, hind %.2f to %.2f m, slope %.2f to %.2f" % (
            jump.max() * FPS, rows[:, [16, 28]].min() / k, rows[:, [16, 28]].max() / k, rows[:, [10, 22]].min() / k,
            rows[:, [10, 22]].max() / k, rows[:, 5].min(), rows[:, 5].max()))
        speed = np.linalg.norm(np.diff(places[:, :2], axis=0), axis=1) * FPS
        print("  speed every second", speed[::30].round(2).tolist())
        for i in range(4):
            late = [p for p in a.feet[i] if a.stopped - 1.5 < p[0] < a.leaves + 1.5]
            print("  foot", i, "lands", [round(float(p[0] - a.stopped), 2) for p in late], "s after the stop")
    m, c = out["mother_place"], out["calf_place"]
    gap = np.hypot(m[:, 0] - c[:, 0], m[:, 1] - c[:, 1])
    print("middle to middle every second", gap[::30].round(2).tolist())
    print(f"middle to middle:{gap.min():.2f} m at {gap.argmin() / 30:.1f} s, most {gap.max():.2f} m; they touch below about 1.35 m in a line")
    target = os.path.join(here, "cache", "visit.npz")
    if os.path.exists(target):                                     # what must be rendered again
        with np.load(target) as old:
            for name in ("mother", "calf"):
                new = [np.abs(out[f"{name}_{what}"] - old[f"{name}_{what}"]).reshape(N, -1).max(1) for what in ("place", "feet")]
                other = np.nonzero(np.maximum(*new) > 1e-4)[0]
                print(f"{name}: first frame that differs from the last plan:", other[0] + 1 if len(other) else "none")
    np.savez(target, dig=np.array(DIG), **out)
    print("saved")


main()
