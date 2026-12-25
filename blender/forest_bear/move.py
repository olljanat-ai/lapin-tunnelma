"""Stage 2: the whole visit of the bear as movement only, 900 frames. No rendering.

./tools/win/blender.ps1 blender/forest_bear/move.py

Writes cache/motion.npz: the bones of each frame with their place in the forest, and all prints with their times.
Every footfall has one fixed place on the snow. The body does the model's own walk or stands, and each leg is bent so that its
foot stays on that place, with its lowest point on the snow. Between two places the correction changes softly.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
text = open(os.path.join(here, "stills.py"), encoding="utf-8").read().rstrip()
still = {"__file__": os.path.join(here, "stills.py"), "__name__": "still"}
exec(compile(text[:-len("main()")], "stills.py", "exec"), still)   # its functions, without running it
one, route, MIDDLE, SINK, FEET = (still[n] for n in ("one", "route", "MIDDLE", "SINK", "FEET"))
from bear import SIZE, Bear  # noqa: E402

FPS, N = 30, 900
SPEED, STRIDE = route["SPEED"], route["SPEED"] * 30 / 24
STAY, SLOW, QUICK = 3.9, 1.2, 0.9            # seconds: standing, slowing down, setting off
rng = np.random.default_rng(17)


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
    """Slow, uneven wandering between -1 and 1."""
    r = np.random.default_rng(seed).uniform(-1, 1, 400)
    i = np.asarray(t, float) / each
    k = np.floor(i).astype(int)
    return r[k] + (r[k + 1] - r[k]) * smooth(i - k)


# ---------------------------------------------------------------- poses

bear = Bear(3000)
pose_bones = list(bear.arm.pose.bones)
paws = [np.nonzero(bear.w[:, [n.startswith((f + "Ankle", f + "Digit")) for n in bear.names]].sum(1) > .5)[0][::5] for f, _ in FEET]


def store():
    out = np.empty((len(pose_bones), 10))
    for i, b in enumerate(pose_bones):
        place, turn, scale = b.matrix_basis.decompose()
        out[i] = (*place, *turn, *scale)
    return out


def mix(a, b, w):
    sign = np.where((a[:, 3:7] * b[:, 3:7]).sum(1) < 0, -1, 1)[:, None]
    out = a + (b - a) * w
    q = a[:, 3:7] * (1 - w) + sign * b[:, 3:7] * w
    out[:, 3:7] = q / np.linalg.norm(q, axis=1, keepdims=True)
    return out


def show(pose):
    for b, p in zip(pose_bones, pose):
        b.matrix_basis = Matrix.LocRotScale(Vector(p[:3]), Quaternion(p[3:7]), Vector(p[7:]))
    bpy.context.view_layer.update()


def feet(bones):
    """Middle and lowest height of each foot."""
    out = []
    for v in paws:
        each = np.einsum("vn,nij->vij", bear.w[v], bones)
        p = np.einsum("nij,nj->ni", each[:, :, :3], bear.p[v]) + each[:, :, 3]
        out.append((*p.mean(0)[:2], np.sort(p[:, 2])[:4].mean()))
    return np.array(out)


walk, step = [], []
for f in range(30):
    bear.use("WalkFast_F", f + 1)
    walk.append(store())
    step.append(feet(bear.bones(MIDDLE)))
step = np.array(step)                                            # frame, foot, (sideways, -forward, lowest)
FLOOR = float(step[:, :, 2].min())
bear.use("BlackBear_Idle", 1)
rest = feet(bear.bones(MIDDLE))
idle = []
for f in range(1, 200, 6):
    bear.use("BlackBear_Idle", f)
    idle.append(store())


def walk_pose(turn):
    f = (turn % 1) * 30
    return mix(walk[int(f) % 30], walk[(int(f) + 1) % 30], f - int(f))


def idle_pose(t):
    f = min(max(t, 0) * 24 / 6, len(idle) - 1.001)
    return mix(idle[int(f)], idle[int(f) + 1], f - int(f))


# When each foot stands in the walk: landing (share of the cycle), how long, and where before the middle of the body
stand = []
for i in range(4):
    forward = -step[:, i, 1]
    down = np.abs(np.roll(forward, -1) - forward + STRIDE / 30) < .45 * STRIDE / 30
    runs = [[f for f in range(a, a + 30) if down[[g % 30 for g in range(a, f + 1)]].all()] for a in range(30) if down[a] and not down[a - 1]]
    run = max(runs, key=len)
    stand.append((run[0] / 30, len(run) / 30, float(np.mean([forward[f % 30] + STRIDE * f / 30 for f in run])),
                  float(np.mean([step[f % 30, i, 0] for f in run]))))


def fits(phase, leaving):
    """How badly the walk at this phase fits the standing feet: the smaller, the calmer it stops or sets off."""
    bad = 0
    for i, (land, share, along, _) in enumerate(stand):
        since = (phase - land) % 1
        if since < share:
            ahead = along - STRIDE * (land + since) + rest[i, 1]  # the walk has the foot so much farther forward than it stands
            bad += (4 if leaving and ahead > 0 else 1) * abs(ahead)
        else:
            u = (since - share) / (1 - share)
            bad += .5 * (u if leaving else 1 - u)
    return bad


phases = np.arange(0, 1, 1 / 60)
END = phases[np.argmin([fits(p, False) for p in phases])]
START = phases[np.argmin([fits(p, True) for p in phases])]

# ---------------------------------------------------------------- the way and the feet on it

height = one["snow_height"]()
_, far = route["way"].load()
line = route["bent"]()[::-1]
first = next(i for i in range(len(line)) if route["way"].seen(far, *line[i], route["LONG"], route["HIGH"])[0] > 0) / 100
stop = int(np.argmin(np.abs(line[:, 0] - route["STOP"]))) / 100


def place(s):
    """x, y and direction after s metres."""
    def spot(q):
        i = np.clip(q * 100, 0, len(line) - 1)
        p = np.array([np.interp(i, np.arange(len(line)), line[:, k]) for k in (0, 1)])
        return p + (q * 100 - i) * ((line[1] - line[0]) if q < 0 else (line[-1] - line[-2]))
    a, b = spot(s - .3), spot(s + .3)
    return (*spot(s), math.atan2(b[1] - a[1], b[0] - a[0]))


fine = np.arange(0, 31, 1 / 240)
wander = 1 + .05 * drift(fine, 3, 1.9)
go = (stop - first) / SPEED - SLOW / 2
for _ in range(20):
    v = SPEED * wander * np.clip((route["BEGIN"] + go + SLOW - fine) / SLOW, 0, 1) * (fine >= route["BEGIN"])
    go += (stop - first - v.sum() / 240) / SPEED
S = route["BEGIN"] + go + SLOW
L = S + STAY
v = v + SPEED * wander * smooth((fine - L) / QUICK) * (fine >= L)
way = first + np.cumsum(v) / 240


def when(s):
    return float(fine[min(np.searchsorted(way, s), len(fine) - 1)])


def turned(t):
    s = float(np.interp(t, fine, way))
    return (END if t < (S + L) / 2 else START) + (s - stop) / STRIDE


def still_share(t):
    """0 = walks, 1 = stands."""
    return float(smooth((t - S + .6) / 1.0) * (1 - smooth((t - L) / .9)))


def plan(i):
    """Places of foot i: [lands, leaves, forward on the path, sideways]."""
    land, share, along, side = stand[i]
    out, here_rest = [], stop - rest[i, 1] + rng.normal(0, .02)

    def add(t0, t1, at, across=side):
        out.append([t0, t1, at + rng.normal(0, .012), across + rng.normal(0, .010)])

    k = math.floor((first - stop) / STRIDE + END) - 2
    while k + land < END - .02:                                  # walking in
        begins, ends = (stop + (k + x - END) * STRIDE for x in (land, land + share))
        t1 = when(ends) if ends < stop - .02 else 99
        t0 = -1 if begins < first else when(begins)
        if out and out[-1][1] < 90 and out[-1][1] > 0:
            t0 = min(t0, out[-1][1] + .75)
        add(t0, t1, stop + along + (k - END) * STRIDE)
        k += 1
    if out[-1][1] < 90:                                          # it was in the air: straight to its place
        add(out[-1][1] + .62, 99, here_rest, rest[i, 0])
    elif abs(out[-1][2] - here_rest) > .06:
        waiting.append((i, out, here_rest))
    k = math.floor(START) - 1                                    # setting off
    while k + land + share <= START + .01:
        k += 1
    if START < k + land:                                         # the walk has this foot in the air now
        lift = max(when(stop + (k + land - START) * STRIDE) - .70, L + .04)
    else:                                                        # no longer than the leg reaches back in the walk
        reach = min((k + land + share - START) * STRIDE, -rest[i, 1] - along + STRIDE * (land + share))
        lift = max(when(stop + reach), L + .1)
        k += 1
    later.append((out, lift, k, land, share, along, side, add))
    return out


waiting, later = [], []
plants = [plan(i) for i in range(4)]
for n, (i, out, goal) in enumerate(sorted(waiting, key=lambda w: w[1][-1][2] - w[2])):   # one after the other, the farthest behind first
    t = S + .12 + .42 * n
    out[-1][1] = t
    out.append([t + .40, 99, goal, rest[i, 0]])
for out, lift, k, land, share, along, side, add in later:
    out[-1][1] = lift
    while True:
        begins, ends = (stop + (k + x - START) * STRIDE for x in (land, land + share))
        if begins > way[-1] - .1:
            add(out[-1][1] + .5, 99, stop + along + (k - START) * STRIDE)
            break
        add(min(when(begins), out[-1][1] + .90), when(ends) if ends < way[-1] else 99, stop + along + (k - START) * STRIDE)
        k += 1

prints, spots = [], []
for i, foot in enumerate(plants):
    mine = []
    for t0, t1, forward, side in foot:
        x, y, a = place(forward)
        x, y = x - side * math.sin(a), y + side * math.cos(a)    # its left side is towards the camera
        deep = SINK * rng.uniform(.75, 1.15)
        mine.append((t0, t1, x, y, float(height(np.array(x), np.array(y))) - deep))
        prints.append((x, y, a + rng.normal(0, .07), FEET[i][1], deep, t0))
    spots.append(mine)

# ---------------------------------------------------------------- the frames

ground = []
for f in range(N):                                               # softened, so that small lumps do not shake it
    x, y, a = place(float(np.interp(f / FPS, fine, way)))
    e = np.linspace(-.25, .25, 9)
    ground.append([float(np.mean(height(x + (d + e) * math.cos(a), y + (d + e) * math.sin(a)))) for d in (-.45, .50)])
ground = np.array(ground)


def body(t):
    """Base pose with the head, before the legs are corrected."""
    b = still_share(t)
    pose = walk_pose(turned(t))
    show(mix(pose, idle_pose(t - S + .6), b) if b > 0 else pose)
    sniff = keys(t, (S + .9, 0), (S + 1.2, 1), (S + 2.5, 1), (S + 2.8, 0))
    bear.turn("Neck1", 11 + 2.5 * drift(t, 5, 1.6) - keys(t, (S - .3, 0), (S + 1.1, 23), (S + 2.6, 21), (S + 3.4, 12), (L - .2, 14), (L + 1.2, 0)))
    bear.turn("Neck2", keys(t, (S + .5, 0), (S + 1.2, 8), (S + 2.1, 44), (S + 2.8, 40), (S + 3.6, -10), (S + 4.0, -8), (L + .7, 0)) + 2 * drift(t, 6, 1.1), "Z")
    bear.turn("Head", -keys(t, (S + .3, 0), (S + 1.1, 17), (S + 2.6, 15), (S + 3.3, 2), (L, 0)) + sniff * (1.8 * math.sin(t * 6.283 * 2.3) + 1.5 * drift(t, 8, .3)))


bases, before, places = [], [], []
for f in range(N):
    t = f / FPS
    x, y, a = place(float(np.interp(t, fine, way)))
    tilt = math.atan2(ground[f, 1] - ground[f, 0], .95)
    z = ground[f, 0] + .45 * math.tan(tilt) - SINK * .95 - FLOOR
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(a + math.pi / 2, 4, "Z") @ Matrix.Rotation(-tilt * .85, 4, "X") @ MIDDLE
    body(t)
    bases.append(store())
    before.append(feet(bear.bones(m)))
    places.append(m)
before = np.array(before)

move, planted = np.zeros((N, 4, 3)), np.zeros((N, 4), bool)
for i, mine in enumerate(spots):
    for t0, t1, x, y, z in mine:
        on = (np.arange(N) / FPS >= t0) & (np.arange(N) / FPS <= t1)
        move[on, i] = np.array([x, y, z]) - before[on, i]
        planted[on, i] = True
    for a, b in zip(mine[:-1], mine[1:]):
        inside = np.nonzero(~planted[:, i] & (np.arange(N) / FPS > a[1]) & (np.arange(N) / FPS < b[0]))[0]
        if len(inside) and 0 < inside[0] and inside[-1] < N - 1:
            u = (inside - inside[0] + 1) / (len(inside) + 1)
            move[inside, i] = move[inside[0] - 1, i] + (move[inside[-1] + 1, i] - move[inside[0] - 1, i]) * smooth(u)[:, None]
            # The standing pose does not lift the foot, and in the snow it must rise out of its print
            move[inside, i, 2] += np.sin(math.pi * u) * (.035 + .075 * np.array([still_share(f / FPS) for f in inside]))
            p = before[inside, i] + move[inside, i]              # over the snow in the middle of the step, not through it
            under = np.maximum(height(p[:, 0], p[:, 1]) + .025 - p[:, 2], 0)
            move[inside, i, 2] += under * np.minimum(1, 5 * u * (1 - u))


def bend(foot, shift):
    """Moves a foot by bending the leg. It keeps its own direction. shift: in the model's own size and directions."""
    bones = bear.arm.pose.bones
    upper, lower = foot + "1", foot + "2"
    end = foot + "3" if foot + "3" in bones else foot + "Ankle"
    keep = bones[end].matrix.copy()
    a, b, c = bear.at(upper), bear.at(lower), bear.at(end)
    d = c + shift - a
    l1, l2 = (b - a).length, (c - b).length
    reach = min(max(d.length, abs(l1 - l2) * 1.02), (l1 + l2) * .997)
    d.normalize()
    old = (c - a).normalized()
    side = (b - a) - old * (b - a).dot(old)
    side = side - d * side.dot(d)
    side.normalize()
    x = (l1 * l1 - l2 * l2 + reach * reach) / (2 * reach)
    bear.aim(upper, d * x + side * math.sqrt(max(l1 * l1 - x * x, 0)), lower)
    bear.aim(lower, a + d * reach - bear.at(lower), end)
    keep.translation = bones[end].matrix.translation
    bones[end].matrix = keep
    bpy.context.view_layer.update()


bones, after = [], []
for f in range(N):
    show(bases[f])
    turn = places[f].to_3x3().inverted()
    for i, (foot, _) in enumerate(FEET):
        bend(foot, turn @ Vector(move[f, i]) / SIZE)
    m = bear.bones(places[f])
    bones.append(m.astype(np.float32))
    after.append(feet(m))
after = np.array(after)

# ---------------------------------------------------------------- checks

print(f"phases: stops {END:.2f}, sets off {START:.2f}; stops {S:.1f} s, leaves {L:.1f} s, starts at x {place(first)[0]:.1f}, ends at x {place(way[N * 8])[0]:.1f}")
share = np.array([route["way"].seen(far, *place(way[f * 8])[:2], route["LONG"], route["HIGH"])[0] for f in range(N)])
seen = np.nonzero(share > .005)[0]
print(f"seen {seen[0] / 30:.1f}-{seen[-1] / 30:.1f} s")
print("steps while it stands and sets off (lands, leaves):", {FEET[i][0]: [(round(p[0] - S, 2), round(p[1] - S, 2)) for p in plants[i] if S - 1 < p[1] and p[0] < L + 2] for i in range(4)})
wrong = np.linalg.norm(after - before - move, axis=2)
print("a foot does not reach its place, cm: median %.1f, 99 %% %.1f, most %.1f" % tuple(np.percentile(wrong[seen] * 100, (50, 99, 100))),
      "at", [(int(f) + 1, FEET[i][0], round(float(wrong[f, i]) * 100, 1)) for f, i in zip(*np.unravel_index(np.argsort(-wrong.ravel())[:400:80], wrong.shape))])
slides = []
for i in range(4):
    on = np.nonzero(planted[:, i])[0]
    for run in np.split(on, np.nonzero(np.diff(on) > 1)[0] + 1):
        if len(run) > 2 and run[-1] >= seen[0] and run[0] <= seen[-1]:
            p = after[run, i, :2]
            slides.append((float(np.linalg.norm(p - np.median(p, 0), axis=1).max()) * 1000, FEET[i][0], int(run[0]) + 1, int(run[-1]) + 1))
slides.sort(reverse=True)
print(f"{len(slides)} footfalls, slide mm: median {np.median([s[0] for s in slides]):.1f}, worst", [(round(s[0]), *s[1:]) for s in slides[:6]])
print("feet on the ground, frames with 0-4:", np.bincount(planted[seen].sum(1), minlength=5).tolist())
low = np.array([after[f, i, 2] - float(height(np.array(after[f, i, 0]), np.array(after[f, i, 1]))) for f in seen for i in range(4) if not planted[f, i]])
print(f"lifted feet above the snow, cm: lowest {low.min() * 100:.0f}, middle {np.median(low) * 100:.0f}, highest {low.max() * 100:.0f}")
jump = np.linalg.norm(np.diff(after, n=2, axis=0), axis=2)
top = np.argsort(-jump.ravel())[:200:40]
print("largest sudden changes of a foot, cm a frame:", [(int(n // 4) + 2, FEET[n % 4][0], round(float(jump.ravel()[n]) * 100, 1)) for n in top])
np.savez(os.path.join(here, "cache", "motion.npz"), bones=np.array(bones), body=np.array([list(m.translation) for m in places]), prints=np.array(prints),
         planted=planted, feet=after, seen=np.array([seen[0] + 1, seen[-1] + 1]), times=np.array([S, L]))
print(f"saved, {len(prints)} prints")
