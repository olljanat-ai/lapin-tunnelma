"""Stage 2: the whole visit as movement only, 900 frames. No rendering.

./tools/win/blender.ps1 blender/forest_hare/move.py

Writes cache/motion.npz: for each frame with the hare its bones, distance and speed, and all tracks with their times.
The model's own hop keeps its feet still on the ground when the body moves 2.4 cm a frame. Longer jumps add distance and
height only while no foot is on the ground, so feet do not slide. When it sits down or sets off, the hind feet stay in place.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
import hare as animal  # noqa: E402

FPS, STEP = 30, .024
SIT = (-.15, 7.5)          # where it sits
HIDDEN = (4.25, 15.65)     # behind the drift on the right
BEGIN = 1.1                # seconds; it is still outside the picture
HOP, WALK = "Rabbit_WalkSlow_F", (10., 21.5, 24.5, 35.)  # gathered, both ends of the flight, gathered again


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def functions(name):
    path = os.path.join(here, "..", "snowfall", name)
    text = open(path, encoding="utf-8").read().rstrip()
    space = {"__file__": path, "__name__": "snowfall"}
    exec(compile(text[:-len("main()")], path, "exec"), space)
    return space


forest = functions("scene.py")
plain = forest["ground"]
big = forest["relief"]("snow_02/textures/snow_02_disp_4k.png", 2.3, .075)
fine = forest["relief"]("snow_010a/Snow010A_2K-JPG_Displacement.jpg", .9, .028)


def height(x, y):
    return plain(x, y) + (.5 * big(x, y) + .5 * fine(x, y)) * forest["step"](24, 13, np.asarray(y, float))


h = animal.Hare(3000)
all_bones = [b for b in h.arm.pose.bones if "_end" not in b.name]
front = np.array([b.name.startswith("LegF") for b in all_bones])


def store():
    out = np.empty((len(all_bones), 7))
    for i, b in enumerate(all_bones):
        place, turn, _ = b.matrix_basis.decompose()
        out[i] = (*place, *turn)
    return out


def mix(a, b, w):
    w = np.broadcast_to(np.asarray(w, float), len(a))[:, None]
    sign = np.where((a[:, 3:] * b[:, 3:]).sum(1) < 0, -1, 1)[:, None]
    out = np.hstack([a[:, :3] + (b[:, :3] - a[:, :3]) * w, a[:, 3:] * (1 - w) + sign * b[:, 3:] * w])
    out[:, 3:] /= np.linalg.norm(out[:, 3:], axis=1, keepdims=True)
    return out


def show(pose):
    for b, p in zip(all_bones, pose):
        b.matrix_basis = Matrix.Translation(p[:3]) @ Quaternion(p[3:]).to_matrix().to_4x4()
    bpy.context.view_layer.update()


walk = []
for f in range(1, 27):
    h.use(HOP, f)
    walk.append(store())
sitting = []
for up in np.linspace(0, 1, 9):
    h.sit(up)
    sitting.append(store())


def hop_pose(f):
    f = (f - 1) % 25
    return mix(walk[int(f)], walk[int(f) + 1], f - int(f))


def sit_pose(up):
    k = min(int(up * 8), 7)
    return mix(sitting[k], sitting[k + 1], up * 8 - k)


def hind():
    """How far behind the body's place the hind feet are."""
    return sum(h.at(f"LegB{s}3", "tail").y for s in "LR") / 2 * animal.SIZE


def settle(w):  # from the gathered hop to sitting: the front feet are lifted and set down further on
    a, m, b, w = hop_pose(10), hop_pose(17.5), sit_pose(0), float(smooth(w))
    return np.where(front[:, None], mix(mix(a, m, w), mix(m, b, w), w), mix(a, b, w))


def take(w):    # from sitting to the push of the hind legs
    return mix(sit_pose(0), hop_pose(20), w ** 1.8)  # leaves the ground at full speed


def locked(shape):
    out = []
    for w in np.linspace(0, 1, 17):
        show(shape(w))
        out.append(hind())
    return np.array(out) - out[0]


moves = {"settle": locked(settle), "take": locked(take)}
print("the body moves", {k: round(float(v[-1]), 3) for k, v in moves.items()}, "m when it sits down and sets off")

# ---- The course of events: (kind, seconds, way of the body, height of the jump)
parts = []


def hops(jumps, begin=WALK[0]):
    for long, speed in jumps:
        air = long - STEP * (WALK[1] - WALK[0] + WALK[3] - WALK[2])
        a = STEP * (WALK[1] - begin)
        parts.append(("walk", a / speed, a, 0, begin, WALK[1]))
        seconds = air / speed
        parts.append(("walk", seconds, air, min(9.81 * seconds ** 2 / 8, .24), WALK[1], WALK[2]))
        b = STEP * (WALK[3] - WALK[2])
        parts.append(("walk", b / speed, b, 0, WALK[2], WALK[3]))
        begin = WALK[0]


def wait(seconds):
    parts.append(("walk", seconds, 0, 0, WALK[0], WALK[0]))


hops([(.82, 1.40), (.84, 1.40), (.80, 1.35), (.86, 1.40)])
wait(.10)
hops([(.78, 1.25), (.74, 1.15)])
wait(.75)
hops([(.74, 1.15), (.80, 1.25)])
wait(.08)
hops([(.70, 1.10)])
arrive = sum(p[2] for p in parts)
parts.append(("settle", .55, None, 0, 0, 1))
sat = len(parts)
parts.append(("sit", 14.0 - BEGIN - sum(p[1] for p in parts), 0, 0, 0, 0))
left = len(parts)
parts.append(("take", .34, None, 0, 0, 1))
leaving = [(.95, 1.7), (1.45, 2.5), (1.85, 3.1), (1.95, 3.3), (1.85, 3.1), (1.2, 2.3)]
hops(leaving, 20.)

ends = np.cumsum([p[1] for p in parts])
starts = ends - [p[1] for p in parts]
way = [0.]
for p in parts:
    way.append(way[-1] + (moves[p[0]][-1] if p[2] is None else p[2]))
print(f"arrives {way[sat - 1]:.2f} m, sits from {BEGIN + starts[sat]:.2f} to {BEGIN + ends[sat]:.2f} s, "
      f"leaves {way[-1] - way[left]:.2f} m, ends at {BEGIN + ends[-1]:.2f} s")

# ---- The path: a calm line to the sitting place, then a curve to the drift
s_sit, s_end = way[sat], way[-1]
line = [(SIT[0] - d, SIT[1] + .055 * d + .10 * math.sin(d * .8)) for d in np.linspace(12, 0, 600)]
p0, p3 = np.array(SIT), np.array(HIDDEN)
p1, p2 = p0 + (2.4, .05), p3 - (1.0, 3.2)
t = np.linspace(0, 1, 800)[1:, None]
curve = p0 * (1 - t) ** 3 + 3 * p1 * t * (1 - t) ** 2 + 3 * p2 * t * t * (1 - t) + p3 * t ** 3
track = np.vstack([line, curve])
along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(track, axis=0), axis=1))])
along += s_sit - along[len(line) - 1]
print(f"curve {along[-1] - s_sit:.2f} m long, the jumps need {s_end - s_sit:.2f} m")
stretch = (along[-1] - s_sit) / (s_end - s_sit)
if abs(stretch - 1) > .06:
    raise SystemExit("ERROR: change the leaving jumps so that they end behind the drift")


def where(s):
    x, y = (np.interp(s, along, track[:, i]) for i in (0, 1))
    a, b = ([np.interp(s + d, along, track[:, i]) for i in (0, 1)] for d in (-.22, .22))
    return x, y, math.atan2(b[1] - a[1], b[0] - a[0])


# Time to progress. While it hops, the distance travelled is softened, so that it slows down before each stop.
fine_t = np.arange(0, ends[-1] + .5, 1 / 240)
u = np.interp(fine_t, np.concatenate([[0], ends]), np.arange(len(parts) + 1))
k = 25
for first, last in ((0, sat - 1), (left + 1, len(parts))):
    times = np.concatenate([[starts[first]], ends[first:last]])
    mine = (fine_t >= times[0]) & (fine_t <= times[-1])
    path = np.interp(fine_t[mine], times, way[first:last + 1])
    v0, v1 = (path[1] - path[0], 0) if first else (path[1] - path[0], path[-1] - path[-2])
    before = path[0] - v0 * np.arange(k // 2, 0, -1)
    after = path[-1] + (0 if not first else v1) * np.arange(1, k // 2 + 1)
    path = np.clip(np.convolve(np.concatenate([before, path, after]), np.ones(k) / k, "valid"), way[first], way[last])
    marks = np.array(way[first:last + 1]) + np.arange(last - first + 1) * 1e-9
    u[mine] = np.interp(path, marks, np.arange(first, last + 1))


def bell(t, a, b, soft):
    return float(smooth((t - a) / soft) * smooth((b - t) / soft))


def state(time):
    """Shows the pose of this moment. Returns the way travelled, the jump and how much it sits (0-1)."""
    p = float(np.interp(time - BEGIN, fine_t, u))
    i = min(int(p), len(parts) - 1)
    w = p - i
    kind, _, length, jump, a, b = parts[i]
    if kind == "walk":
        show(hop_pose(a + (b - a) * w))
        return way[i] + length * w, 4 * jump * w * (1 - w), 0
    if kind != "sit":
        show((settle if kind == "settle" else take)(w))
        done = float(np.interp(w, np.linspace(0, 1, 17), moves[kind]))
        return way[i] + done, 0, float(smooth(w if kind == "settle" else 1 - w))
    up = bell(time, 9.0, 12.7, .50)
    pose = sit_pose(up)
    index = {b.name: n for n, b in enumerate(all_bones)}

    def twist(name, degrees, axis):
        q = Quaternion(pose[index[name], 3:]) @ Quaternion(axis, math.radians(degrees))
        pose[index[name], 3:] = q[:]

    twist("EarR1", 55 * bell(time, 10.0, 11.3, .28), (0, 1, 0))          # one ear turns to listen
    twist("EarL1", -35 * bell(time, 11.6, 12.2, .20), (0, 1, 0))
    twist("EarL1", 16 * bell(time, 13.25, 13.45, .07), (1, 0, 0))        # a quick flick
    sniff = max(bell(time, 8.5, 9.1, .1), bell(time, 10.4, 11.4, .1), bell(time, 12.9, 13.7, .1))
    twist("Nose", 9 * sniff * math.sin(time * 6.283 * 4.5), (1, 0, 0))
    twist("Spine2", .5 * math.sin(time * 6.283 * .9), (1, 0, 0))         # breathing
    show(pose)
    h.turn("Head", -16 * bell(time, 10.9, 12.3, .30) + 9 * bell(time, 13.0, 13.8, .25), "Z")
    return way[i], 0, 1


legs = ("LegFL", "LegFR", "LegBL", "LegBR")
foot = {n: h.w[:, h.names.index(n + "Ankle")] > .5 for n in legs}
frames, bones, far, body, feet, low = [], [], [], [], [], []
for frame in range(1, 901):
    time = (frame - 1) / FPS
    if not BEGIN <= time <= BEGIN + ends[-1]:
        continue
    s, jump, seated = state(time)
    if s > s_sit:
        s = s_sit + (s - s_sit) * stretch
    x, y, a = where(s)
    a -= .20 * seated
    ax, ay = math.cos(a), math.sin(a)

    def snow(d):  # the average under the hare, so that small lumps do not shake it
        e = np.linspace(-.16, .16, 9)
        side = np.array([-.05, 0, .05])[:, None]
        return float(np.mean(height(x + (d + e) * ax - side * ay, y + (d + e) * ay + side * ax)))

    pitch = math.atan2(snow(.16) - snow(-.16), .32)
    place = Matrix.Translation((x, y, snow(0) + .004 + jump)) @ Matrix.Rotation(a + math.pi / 2, 4, "Z") @ Matrix.Rotation(-pitch * .8, 4, "X")
    m = h.bones(place)
    each = np.einsum("vn,nij->vij", h.w, m)
    skin = np.einsum("vij,vj->vi", each[:, :, :3], h.p) + each[:, :, 3]
    frames.append(frame)
    bones.append(m.astype(np.float32))
    far.append(y)
    body.append((x, y, place.translation.z))
    feet.append([skin[foot[n]].mean(0) for n in legs])
    low.append([(skin[foot[n], 2] - height(skin[foot[n], 0], skin[foot[n], 1])).min() for n in legs])
feet, low, frames = np.array(feet), np.array(low), np.array(frames)

# ---- Where the feet stood: tracks, and how much they slid
prints, slides = [], []
for i, name in enumerate(legs):
    speed = np.concatenate([[9], np.linalg.norm(np.diff(feet[:, i, :2], axis=0), axis=1)])
    still = (speed < .012) & (low[:, i] < .025)
    at = 0
    while at < len(still):
        if not still[at]:
            at += 1
            continue
        end = at
        while end + 1 < len(still) and still[end + 1]:
            end += 1
        spot = feet[at:end + 1, i, :2]
        slides.append((name, int(frames[at]), int(frames[end]), float(np.linalg.norm(spot - spot[0], axis=1).max())))
        heading = where(np.interp((frames[at] - 1) / FPS - BEGIN, fine_t, np.interp(u, np.arange(len(way)), way)))[2]
        back = name.startswith("LegB")
        centre = spot.mean(0) - (.035 * np.array([math.cos(heading), math.sin(heading)]) if back else 0)
        size = (.145, .085, .070) if back else (.075, .060, .052)
        prints.append((*centre, heading, *size, (frames[at] - 1) / FPS))
        at = end + 1
prints = np.array(prints)
worst = sorted(slides, key=lambda q: -q[3])[:10]
print("steps", len(slides), "slide mm: median", round(np.median([q[3] for q in slides]) * 1000, 1), "worst", [(n, a, b, round(d * 1000)) for n, a, b, d in worst])
print("lowest foot against the snow, cm: least", (low.min(1).min() * 100).round(1), "most while seated",
      (low[(frames > 270) & (frames < 415)].min(1).max() * 100).round(1))
body = np.array(body)
speed = np.linalg.norm(np.diff(body, axis=0), axis=1) * FPS
print("fastest", speed.max().round(2), "m/s at frame", frames[speed.argmax()], "; first and last place", body[0].round(2), body[-1].round(2))
print("speed every 3rd frame", speed[::3].round(1).tolist())
np.savez(os.path.join(here, "cache", "motion.npz"), frames=frames, bones=np.array(bones), far=np.array(far), body=body, prints=prints,
         names=np.array(h.names))
print("saved", len(frames), "frames,", len(prints), "prints; first", frames[0], "last", frames[-1])
