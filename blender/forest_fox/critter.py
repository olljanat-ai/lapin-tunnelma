"""A furry four-legged animal made only of numbers: used by fox.py and ../forest_lynx/lynx.py. No bought or downloaded model.

The body is a list of soft cones between joints. In the resting pose they are melted into one skin, which gets real hair. A pose is
the same list with its joints in other places, and gives one matrix for each cone. Skin and hair follow them as in forest_hare/hare.py.

Places here are (forward, to its left, up) in metres, snow at 0. In Blender the animal faces -y, as the hare does.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "forest_hare"))
import hare  # noqa: E402
from hare import POINTS, step, unit, waves  # noqa: E402

LEGS = ("FL", "FR", "HL", "HR")
FPS, N = 30, 900


def blender(p):
    """(forward, left, up) to Blender's x, y, z."""
    p = np.asarray(p, float)
    return np.stack([p[..., 1], -p[..., 0], p[..., 2]], -1)


def rotation(pitch=0., yaw=0., roll=0.):
    """Radians. + pitch = nose up, + yaw = to its left, + roll = its left side up."""
    c, s = math.cos(pitch), math.sin(pitch)
    a = np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])
    c, s = math.cos(yaw), math.sin(yaw)
    b = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    c, s = math.cos(roll), math.sin(roll)
    return b @ a @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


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


def cone(p, a, b, ra, rb, flat, side):
    """Distance from points to a cone with round ends, made thinner along 'side'."""
    q = p - a
    across = q @ side
    q = q + np.multiply.outer(across * (1 / flat - 1), side)
    line = b - a
    size = line @ line
    h = np.clip(q @ line / size, 0, 1) if size > 1e-9 else np.zeros(len(p))
    return (np.linalg.norm(q - np.multiply.outer(h, line), axis=1) - (ra + (rb - ra) * h)) * min(1, flat + .1)


def surface_net(value, low, h):
    """The zero surface of a grid of distances, as points and quads."""
    inside = value < 0
    shape = np.array(value.shape) - 1
    corner = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]

    def part(a, c):
        return a[c[0]:c[0] + shape[0], c[1]:c[1] + shape[1], c[2]:c[2] + shape[2]]

    count = sum(part(inside, c).astype(int) for c in corner)
    cells = np.argwhere((count > 0) & (count < 8))
    total, many = np.zeros((len(cells), 3)), np.zeros(len(cells))
    for c in corner:
        for axis in range(3):
            if c[axis]:
                continue
            d = np.array(c)
            d[axis] = 1
            f, g = value[tuple((cells + c).T)], value[tuple((cells + d).T)]
            cross = (f < 0) != (g < 0)
            t = np.where(cross, f / np.where(cross, f - g, 1), 0)
            place = np.tile(np.array(c, float), (len(cells), 1))
            place[:, axis] += t
            total += place * cross[:, None]
            many += cross
    points = low + h * (cells + total / many[:, None])
    number = np.full(tuple(shape), -1)
    number[tuple(cells.T)] = np.arange(len(cells))
    quads = []
    for axis in range(3):
        a, b = np.zeros(3, int), np.zeros(3, int)
        a[(axis + 1) % 3], b[(axis + 2) % 3] = 1, 1
        first = inside[tuple(slice(0, n - (i == axis)) for i, n in enumerate(value.shape))]
        after = inside[tuple(slice(int(i == axis), None) for i in range(3))]
        at = np.argwhere(first != after)
        at = at[(at[:, (axis + 1) % 3] > 0) & (at[:, (axis + 2) % 3] > 0) & (at < shape).all(1)]
        q = np.stack([number[tuple((at - d).T)] for d in (a + b, b, 0 * a, a)], 1)
        out = first[tuple(at.T)]
        quads.append(np.where(out[:, None], q, q[:, ::-1]))
    quads = np.vstack(quads)
    return points, quads[(quads >= 0).all(1)]


class Critter(hare.Hare):
    """Needs from the animal: TRUNK, NECK, HEAD, EARS, TAIL, FRONT, HIND, HAIR, sizes, and tint()."""
    CELL, SOFT = .005, .012
    THIN = .00016
    TUFT, SLIDE = 60, (.18, .05)       # hairs in a tuft; how much and how far the shoulder blade follows the foot

    def __init__(self, hairs=280000, seed=5):
        self.rng = np.random.default_rng(seed)
        self.missed = 0
        self.rest = self.skeleton({})
        self.names = [p[0] for p in self.rest]
        self.build()
        self.grow(hairs)
        hare.EYE_SIZE = self.EYE_SIZE
        hare.EYE = self.eye_place()
        self.make_objects()
        self.claws = []

    # ---------------------------------------------------------------- the pose

    def base(self, i):
        """Where foot i stands: forward and to the left."""
        leg = self.FRONT if i < 2 else self.HIND
        return np.array([leg["ball"][0], leg["side"] * (1 if i % 2 == 0 else -1), leg["ball"][1]])

    def skeleton(self, q):
        """The cones of a pose: name, begin, end, radii, flatness, melting, direction of the thin side. q: see DEFAULT below."""
        g = q.get
        middle, sh = np.array([0, 0, self.MIDDLE]), np.array([self.FRONT["joint"][0], 0, self.FRONT["joint"][1]])
        whole = rotation(g("pitch", 0), g("yaw", 0), g("roll", 0))
        sit = rotation(g("sit", 0))
        move = np.array([g("shift", 0), 0, g("z", 0)])
        arch, bend = g("arch", 0), g("bend", 0)

        def body(p, r=np.eye(3)):
            """A place of the resting body in this pose, and the direction frame there."""
            p = np.asarray(p, float)
            w = float(smooth((.04 - p[0]) / .16))                 # the spine bends in the middle: + arch = hunched, + bend = rump to its left
            turn = rotation(arch * w, -bend * w)
            p = turn @ (p - (.04, 0, middle[2])) + (.04, 0, middle[2])
            p = sit @ (p - sh) + sh
            return whole @ (p - middle) + middle + move, whole @ sit @ turn @ r

        out = []

        def add(name, a, b, ra, rb, flat, melt, side):
            out.append((name, np.asarray(a, float), np.asarray(b, float), ra, rb, flat, melt, unit(np.asarray(side, float))))

        for name, a, b, ra, rb, flat, melt in self.TRUNK:
            pa, r = body((a[0], 0, a[1]))
            pb, _ = body((b[0], 0, b[1]))
            add(name, pa, pb, ra, rb, flat, melt, r[:, 1])

        # Neck and head. 'head' is the direction of the face itself, whatever the neck and body do
        root, skull = (np.array([p[0], 0, p[1]]) for p in self.NECK["line"])
        place, frame = body(root)
        nape = rotation(g("neck", 0), g("neckyaw", 0))
        top = place + frame @ nape @ (skull - root)
        face = rotation(0, g("yaw", 0)) @ rotation(g("head", 0), g("neckyaw", 0) + g("headyaw", 0), g("headroll", 0))
        for name, a, b, ra, rb, flat, melt in self.NECK["parts"]:
            pa, pb = (place + frame @ nape @ (np.array([p[0], 0, p[1]]) - root) for p in (a, b))
            if name.startswith("Nape"):
                pb = top + face @ (np.array([b[0], 0, b[1]]) - skull)
            add(name, pa, pb, ra, rb, flat, melt, (frame @ nape)[:, 1])
        for name, a, b, ra, rb, flat, melt in self.HEAD:
            sides = (1, -1) if a[1] or b[1] else (0,)
            for s in sides:
                pa, pb = (top + face @ (np.array([p[0], s * p[1], p[2]]) - skull) for p in (a, b))
                add(name + ("L" if s > 0 else "R" if s else ""), pa, pb, ra, rb, flat, melt, face[:, 1])
        for s, twist in zip((1, -1), g("ears", (0, 0))):          # + = turned back, thin from front to back
            e = self.EARS
            a, b = (np.array([p[0], s * p[1], p[2]]) for p in e["line"])
            tilt = rotation(.5 * twist, s * twist)
            way = tilt @ (b - a)
            thin = unit(tilt @ np.array([1., s * .55, .1]))
            for name, u, w, ra, rb in (("EarA", 0, .5, e["r"][0], e["r"][1]), ("EarB", .5, 1, e["r"][1], e["r"][2])):
                add(name + "LR"[s < 0], top + face @ (a + way * u - skull), top + face @ (a + way * w - skull), ra, rb, e["flat"], e["melt"], face @ thin)

        # Tail: 'tail' degrees below the line of the back, 'curl' more for each piece, 'sway' to its left
        t = self.TAIL
        p, frame = body((t["root"][0], 0, t["root"][1]))
        many = len(t["r"]) - 1
        for i in range(many):
            down = math.radians(g("tail", t["down"]) + g("curl", t["curl"]) * i)
            way = rotation(0, g("sway", 0) * (i + 1) / many) @ np.array([-math.cos(down), 0, -math.sin(down)])
            to = p + frame @ way * t["long"] / many
            add(f"Tail{i}", p, to, t["r"][i], t["r"][i + 1], 1, t["melt"], frame[:, 1])
            p = to

        feet = g("feet") or [(*self.base(i), 0., 0.) for i in range(4)]
        for i, (name, foot) in enumerate(zip(LEGS, feet)):
            s, front, leg = (1 if i % 2 == 0 else -1), i < 2, self.FRONT if i < 2 else self.HIND
            ball, lean, hang = np.array(foot[:3], float), foot[3], foot[4]
            side = leg["side"]
            joint = np.array([leg["joint"][0], s * leg["wide"], leg["joint"][1]])
            away = ball[0] - self.base(i)[0] - g("shift", 0)
            if front:                                              # the shoulder blade slides on the chest
                joint = joint + (np.clip(self.SLIDE[0] * away, -self.SLIDE[1], self.SLIDE[1]), 0, 0)
            joint, frame = body(joint)
            low = np.array([leg["ball"][0], 0, leg["ball"][1]])
            rise = np.array([leg["low"][0], 0, leg["low"][1]]) - low
            wrist = ball + rotation(-lean) @ rise
            l1 = np.linalg.norm(np.array(leg["mid"]) - leg["joint"])
            l2 = np.linalg.norm(np.array(leg["low"]) - leg["mid"])
            d = wrist - joint
            far = np.linalg.norm(d)
            reach = min(max(far, abs(l1 - l2) * 1.05 + .002), (l1 + l2) * .995)
            d = d / far
            if abs(reach - far) > .0001:
                self.missed = max(self.missed, abs(reach - far))
                ball = ball + d * (reach - far)
                wrist = joint + d * reach
            x = (l1 * l1 - l2 * l2 + reach * reach) / (2 * reach)
            bent = np.array([-1. if front else 1., s * leg.get("out", .0), 0])
            bent = unit(bent - d * (bent @ d))
            knee = joint + d * x + bent * math.sqrt(max(l1 * l1 - x * x, 0))
            toe = ball + rotation(-hang) @ np.array([leg["toe"][0], 0, leg["toe"][1]])
            across, r = frame[:, 1], leg["r"]
            blade, _ = body((leg["blade"][0], s * leg["wide"] * leg.get("blade_wide", .7), leg["blade"][1]))
            add(name + "0", blade, joint, r[0], r[1], leg["flat"][0], leg["melt"][0], across)
            add(name + "1", joint, knee, r[1], r[2], leg["flat"][1], leg["melt"][0], across)
            if not front:                                          # back of the thigh
                add(name + "back", body((leg["blade"][0] - leg["seat"][0], s * leg["wide"] * .8, leg["blade"][1] - leg["seat"][1]))[0],
                    knee + .45 * (wrist - knee), leg["seat"][2], r[3], .6, leg["melt"][0], across)
            add(name + "2", knee, knee + .5 * (wrist - knee), r[2] * .92, r[3], leg["flat"][2], leg["melt"][1], across)
            add(name + "3", knee + .5 * (wrist - knee), wrist, r[3], r[4], .9, leg["melt"][1], across)
            add(name + "4", wrist, ball, r[4], r[5], .95, leg["melt"][2], across)
            add(name + "5", ball, toe, r[6], r[7], 1, leg["melt"][2], across)
        return out

    def bones(self, q, place=None):
        """One 3 x 4 matrix for each cone, from the resting shape to the scene."""
        def frame(p):
            a, b, side = blender(p[1]), blender(p[2]), blender(p[7])
            u = unit(b - a)
            w = unit(side - u * (u @ side))
            return a, np.stack([u, w, np.cross(u, w)], 1)

        out = np.empty((len(self.rest), 3, 4))
        for i, (r, p) in enumerate(zip(self.rest, self.skeleton(q))):
            (a, m), (b, n) = frame(r), frame(p)
            out[i, :, :3] = n @ m.T
            out[i, :, 3] = b - out[i, :, :3] @ a
        if place is not None:
            place = np.array(place)
            out[:, :, 3] = out[:, :, 3] @ place[:3, :3].T + place[:3, 3]
            out[:, :, :3] = np.einsum("ij,njk->nik", place[:3, :3], out[:, :, :3])
        return out

    # ---------------------------------------------------------------- the skin

    def distances(self, p):
        """Of each cone, for each point (forward, left, up)."""
        return np.stack([cone(p, a, b, ra, rb, flat, side) for _, a, b, ra, rb, flat, _, side in self.rest], 1)

    def melted(self, p):
        d = np.full(len(p), 9.)
        for _, a, b, ra, rb, flat, melt, side in self.rest:
            e = cone(p, a, b, ra, rb, flat, side)
            h = np.clip(.5 + .5 * (d - e) / melt, 0, 1)
            d = d + (e - d) * h - melt * h * (1 - h)
        return d

    def build(self):
        ends = np.array([np.append(p[k], max(p[3], p[4])) for p in self.rest for k in (1, 2)])
        low = (ends[:, :3] - ends[:, 3:]).min(0) - 4 * self.CELL
        high = (ends[:, :3] + ends[:, 3:]).max(0) + 4 * self.CELL
        n = ((high - low) / self.CELL).astype(int) + 1
        grid = np.stack(np.meshgrid(*[low[i] + self.CELL * np.arange(n[i]) for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
        value = np.concatenate([self.melted(grid[i:i + 400000]) for i in range(0, len(grid), 400000)]).reshape(n)
        points, quads = surface_net(value, low, self.CELL)
        self.q = points                                            # the resting skin as (forward, left, up)
        d = self.distances(points)
        w = np.exp(-(d - d.min(1, keepdims=True)) / self.SOFT)
        w[w < .01] = 0
        self.w = w / w.sum(1, keepdims=True)
        self.p = blender(points)
        me = self.mesh = bpy.data.meshes.new("skin")
        me.from_pydata(self.p.tolist(), [], quads.tolist())
        me.update()
        self.edges = np.empty(len(me.edges) * 2, np.int32)
        me.edges.foreach_get("vertices", self.edges)
        self.edges = self.edges.reshape(-1, 2)
        self.tri = np.vstack([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]).astype(np.int32)
        self.n = np.empty(len(points) * 3, np.float32)
        me.vertex_normals.foreach_get("vector", self.n)
        self.n = self.n.reshape(-1, 3).astype(float)
        if (self.n * (self.p - self.p.mean(0))).sum(1).mean() < 0:
            raise SystemExit("ERROR: the skin is inside out")

    def part(self, *starts):
        """Total weight of the cones whose names begin so, for each point of the skin."""
        return self.w[:, [n.startswith(starts) for n in self.names]].sum(1)

    def eye_place(self):
        """On the skin beside the given place, half sunk."""
        f, l, u = self.EYE
        out = np.linspace(l - .03, l + .05, 400)
        d = self.melted(np.stack([np.full(400, f), out, np.full(400, u)], 1))
        l = out[np.argmax(d > -self.EYE_SIZE * .45)]
        self.eye = np.array([f, l, u])
        return blender(self.eye)

    # ---------------------------------------------------------------- the hair

    def grow(self, count):
        r = self.rng
        self.eye_place()
        lengths, ways, dense = np.zeros(len(self.names)), np.zeros((len(self.names), 3)), np.ones(len(self.names))
        for i, name in enumerate(self.names):
            lengths[i], way, dense[i] = next(v for k, v in self.HAIR if name.startswith(k))
            a, b = self.rest[i][1], self.rest[i][2]
            ways[i] = unit(blender(unit(b - a) if way == "along" else np.array(way, float)))
        length, way = self.w @ lengths, self.w @ ways
        length = length * self.lengths()
        head = self.part("Head", "Muzzle", "Cheek", "Brow")
        for s in (1, -1):
            near = np.linalg.norm(self.q - self.eye * (1, s, 1), axis=1)
            length *= 1 - (1 - .3 * step(self.EYE_SIZE, self.EYE_SIZE * 3.5, near) - .7 * step(self.EYE_SIZE, self.EYE_SIZE * 4.5, near)) * (head > .3)
        length = np.maximum(self.neighbours(length[:, None], self.edges, 6, .7)[:, 0], .0015)
        for _ in range(3):
            way = unit(way - self.n * (way * self.n).sum(1, keepdims=True))
            way = self.neighbours(way, self.edges, 8, .7)
        way = unit(way - self.n * (way * self.n).sum(1, keepdims=True))
        self.skin_colour = .5 * self.tint(self.q, self.w, self.n, np.zeros(len(self.q)))

        a, b, c = (self.p[self.tri[:, i]] for i in range(3))
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
        chance = area * (self.w @ dense)[self.tri].mean(1)
        t = r.choice(len(self.tri), count, p=chance / chance.sum())
        u, v = r.random(count), r.random(count)
        u, v = np.where(u + v > 1, 1 - u, u), np.where(u + v > 1, 1 - v, v)
        bary = np.stack([1 - u - v, u, v], 1)

        def at(field):
            return (field[self.tri[t]] * bary.reshape(bary.shape + (1,) * (field.ndim - 1))).sum(1)

        place = at(self.q)
        free = np.linalg.norm((place - self.NOSE[:3]) / np.array([1, 1.1, .9]), axis=1) > self.NOSE[3]
        for s in (1, -1):
            free &= np.linalg.norm(place - self.eye * (1, s, 1), axis=1) > self.EYE_SIZE * 1.08
        t, bary = t[free], bary[free]
        n, place = len(t), place[free]
        root, normal, long, flow, weights = at(self.p), unit(at(self.n)), at(length), at(way), at(self.w)
        big = lengths.max()
        thick = step(.10 * big, .45 * big, long)                   # 0 on short-haired parts, 1 on the body
        guard = r.random(n) < .08 + .10 * thick
        across = np.cross(normal, flow)
        swing = .26 * waves(root, .08, 1) + .24 * waves(root, .025, 2) * thick + r.normal(0, .15, n)
        flow = unit(flow + across * swing[:, None])
        rise0 = np.radians(46 + 10 * waves(root, .035, 6) * thick + r.normal(0, 8, n) + 8 * guard)
        rise1 = np.radians(10 + 12 * waves(root, .030, 7) * thick + r.normal(0, 8, n))
        size = long * np.where(guard, r.uniform(1., 1.35, n), r.uniform(.5, .95, n)) * (1 + .15 * waves(root, .05, 8) * thick)
        s = np.linspace(0, 1, POINTS)
        points = np.empty((n, POINTS, 3))
        points[:, 0] = root - normal * .001
        for i in range(1, POINTS):
            e = rise0 + (rise1 - rise0) * (s[i] + s[i - 1]) / 2
            down = np.array([0, 0, -.14]) * (s[i] * thick)[:, None]
            points[:, i] = points[:, i - 1] + (size / (POINTS - 1))[:, None] * unit(flow * np.cos(e)[:, None] + normal * np.sin(e)[:, None] + down)
        leaders = r.choice(n, n // self.TUFT, replace=False)             # tufts: the tips lean towards the nearest leading hair
        near = KDTree(len(leaders))
        for i, l in enumerate(leaders):
            near.insert(root[l], i)
        near.balance()
        lead = leaders[np.array([near.find(q)[1] for q in root])]
        pull = (r.uniform(.2, .85, n)[lead] * np.where(guard, .5, 1) * (.15 + .85 * thick))[:, None, None] * (s ** 1.4)[None, :, None]
        points += (points[lead] - points) * pull
        tip = self.tint(place, weights, normal, .5 * r.normal(0, 1, n) + .5 * r.normal(0, 1, n)[lead])
        base = self.UNDER * tip + .10 * self.PALE_WOOL * thick[:, None]
        colour = base[:, None] + (tip - base)[:, None] * step(.10, .75, s)[None, :, None]
        colour *= r.normal(1, .09, n)[:, None, None] * r.normal(1, .08, n)[lead][:, None, None]
        legs = weights[:, [name[:2] in LEGS and name[2] in "2345" for name in self.names]].sum(1)
        snow = step(.45, .85, normal[:, 2]) * thick * (1 - legs) * step(-.1, .5, waves(root, .06, 12) + .4 * waves(root, .02, 13)) * (r.random(n) < self.SNOW)
        colour += (np.array([.80, .83, .88]) - colour) * (snow[:, None] * step(.55, .85, s)[None])[..., None]
        radius = self.THIN * np.where(guard, 1.2, 1.) * (.62 + .38 * thick)
        self.tie(t, bary, points, colour, radius[:, None] * (1 - .70 * s ** 1.5))
        upward = np.where((snow > .4) & guard)[0]
        self.crystals = r.choice(upward, min(200, len(upward)), replace=False)

    def lengths(self):
        return 1

    def make_objects(self):
        super().make_objects()
        for node in self.hair.data.materials[0].node_tree.nodes:
            if node.type == "BSDF_HAIR_PRINCIPLED":                # dull winter fur, as the reindeer's
                node.inputs["Roughness"].default_value, node.inputs["Radial Roughness"].default_value = .55, .8
                node.inputs["IOR"].default_value = 1.40
        for (o, m), s in zip(self.eyes, (1, -1)):
            for node in o.data.materials[0].node_tree.nodes:
                if node.type == "VECT_MATH" and node.operation == "DOT_PRODUCT":
                    node.inputs[1].default_value = Vector((s * .60, -.80, .05)).normalized()
                if node.type == "VALTORGB":
                    for e, c in zip(node.color_ramp.elements, self.IRIS):
                        e.color = (*c, 1)

    @property
    def objects(self):
        return [self.skin, self.hair, self.snow] + [o for o, _ in self.eyes]


# ---------------------------------------------------------------- the way and the feet


def curve(points):
    """A smooth line through the points, one place for each centimetre."""
    p = np.array(points, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, 400, endpoint=False)[:, None]
    line = np.vstack([.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
                      for a, b, c, d in zip(q[:-3], q[1:-2], q[2:-1], q[3:])])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    even = np.arange(0, s[-1], .01)
    return np.stack([np.interp(even, s, line[:, k]) for k in (0, 1)], 1)


class Walk:
    """Plans every footfall on the snow. The body follows, so a planted foot never slides."""
    def __init__(self, animal, line, height, sink, seed, calm=False):
        """calm: begins with the foot that is easiest to lift, and no foot is left far behind. The fox was made without it."""
        self.animal, self.line, self.height, self.sink, self.calm = animal, line, height, sink, calm
        self.rng = np.random.default_rng(seed)
        self.t = np.arange(0, N / FPS + 1, 1 / 240)
        self.s = np.zeros(len(self.t))
        self.gait = [None] * 4
        self.feet = [[] for _ in range(4)]                         # [lands, leaves, forward on the path, to its left, kind of the step before]

    def at_x(self, x):
        return float(np.argmin(np.abs(self.line[:, 0] - x))) / 100

    def place(self, s):
        """x, y and direction after s metres."""
        def spot(q):
            i = np.clip(q * 100, 0, len(self.line) - 1)
            p = np.array([np.interp(i, np.arange(len(self.line)), self.line[:, k]) for k in (0, 1)])
            return p + (q * 100 - i) * ((self.line[1] - self.line[0]) if q < 0 else (self.line[-1] - self.line[-2]))
        a, b = spot(s - .2), spot(s + .2)
        return (*spot(s), math.atan2(b[1] - a[1], b[0] - a[0]))

    def stand(self, i, s, more=0.):
        """Resting place of foot i when the body is at s."""
        base = self.animal.base(i)
        r = self.rng
        return s + base[0] + more + r.normal(0, .012), base[1] * r.uniform(.9, 1.1)

    def begin(self, s):
        self.s[:] = s
        for i in range(4):
            self.feet[i].append([-1, 99, *self.stand(i, s), "step"])

    def go(self, t0, to, speed, gait, quick=.7, slow=.8, seed=1):
        """Walks or trots from where it is at t0 to 'to'. Returns the second when it stops. gait: stride, duty, beginning of each foot in the cycle."""
        stride, duty, order, _ = gait
        start = float(np.interp(t0, self.t, self.s))
        v = speed * (1 + .05 * drift(self.t, seed, 1.3))
        lasts = (to - start) / speed + (quick + slow) / 2
        for _ in range(30):
            now = v * smooth((self.t - t0) / quick if quick else self.t >= t0) * smooth((t0 + lasts - self.t) / slow if slow else self.t < t0 + lasts)
            way = np.cumsum(now) / 240
            lasts += (to - start - way[-1]) / speed
        way = start + way * (to - start) / way[-1]
        self.s = np.where(self.t >= t0, way, self.s)
        end = t0 + lasts

        def when(s):
            if s >= to - .003:
                return 99.
            return float(self.t[np.searchsorted(way, s)])

        cycle = stride / speed
        shift = self.rng.uniform(0, 1)
        if self.calm and quick:
            def bad(v):                                            # how far from comfortable the first steps are
                first = [(math.floor(start / stride - v - o + .02) + 1 + v + o) * stride - (1 - duty) * stride - start for o in order]
                return sum(max(0, d - duty * stride * .45) + max(0, -d) for d in first)
            shift = min(np.arange(0, 1, .02), key=bad)
        for i in range(4):
            base, half, foot = self.animal.base(i), duty * stride / 2, self.feet[i]
            n = math.floor(start / stride - shift - order[i]) - 1
            goal, side = self.stand(i, to)
            while True:
                n += 1
                land = (n + shift + order[i]) * stride
                spot = land + base[0] + half
                if land <= start + .02 * stride:
                    continue
                lift = max(when(max(land - (1 - duty) * stride, start + .002)), t0)
                if lift > 90:                                      # it has stopped before this step begins
                    if abs(foot[-1][2] - goal) > .05 * stride:     # one more small step to stand well
                        lift = end - .10 + .16 * [2, 0, 3, 1][i]
                        foot[-1][1] = lift
                        foot.append([lift + .26, 99, goal, side, "step"])
                    break
                late = self.calm and quick and land <= start + stride * 1.03
                if late:
                    lift = min(lift, max(when(start + half * .85), t0))
                natural = when(land)
                final = natural > 90 or spot > goal - .03 * stride
                foot[-1][1] = max(lift, foot[-1][0] + .02)
                t1 = min(natural, foot[-1][1] + max((1 - duty) * cycle * (2.4 if late else 1.5), .24))
                across = side if final else base[1] * gait[3] * self.rng.uniform(.85, 1.15)
                foot.append([t1, 99, goal if final else spot + self.rng.normal(0, .010), across, "step"])
                if final:
                    break
        return end

    def step(self, i, t0, seconds, along, side=None, kind="step"):
        """One separate step of foot i to 'along'."""
        self.feet[i][-1][1] = t0
        self.feet[i].append([t0 + seconds, 99, along, self.feet[i][-1][3] if side is None else side, kind])

    def spot(self, along, left):
        x, y, a = self.place(along)
        x, y = x - left * math.sin(a), y + left * math.cos(a)
        return np.array([x, y, float(self.height(np.array(x), np.array(y)))])

    def foot(self, i, t):
        """World place of the ball of foot i, height above its bed, how far the step is (None = it stands), kind and length of the step."""
        plants = self.feet[i]
        n = max(j for j, p in enumerate(plants) if p[0] <= t or j == 0)
        p = plants[n]
        a = self.spot(p[2], p[3])
        if t <= p[1] or n == len(plants) - 1:
            return a, None, p[4], 0
        q = plants[n + 1]
        b, u = self.spot(q[2], q[3]), (t - p[1]) / (q[0] - p[1])
        e = smooth(smooth(u) * .35 + u * .65)
        return a + (b - a) * e, u, q[4], abs(q[2] - p[2])

    def prints(self, long, wide):
        out, r = [], self.rng
        for i, plants in enumerate(self.feet):
            for t0, _, along, side, _ in plants:
                x, y, _ = self.spot(along, side)
                out.append((x, y, self.place(along)[2] + r.normal(0, .07), long * r.uniform(.95, 1.2), wide * r.uniform(.95, 1.15),
                            self.sink * r.uniform(.8, 1.15), max(t0, 1.05)))
        return out

    def frames(self, act):
        """All 900 poses. act(t, speed) gives the pose without feet, and 'air' (0-1) when the body carries the feet."""
        a, poses, places = self.animal, [], []
        fore, hind = a.base(0)[0], a.base(2)[0]
        under = []
        for f in range(N):
            x, y, d = self.place(float(np.interp(f / FPS, self.t, self.s)))
            e = np.linspace(-.14, .14, 7)
            under.append([float(np.mean(self.height(x + (b + e) * math.cos(d), y + (b + e) * math.sin(d)))) for b in (hind, fore)])
        under = np.array(under)
        k = np.hanning(15)[1:-1] / np.hanning(15).sum()
        under = np.stack([np.convolve(np.pad(under[:, j], 6, mode="edge"), k, "valid") for j in (0, 1)], 1)
        speed = np.gradient(self.s, self.t)
        self.worst = []
        for f in range(N):
            t = f / FPS
            s, v = float(np.interp(t, self.t, self.s)), float(np.interp(t, self.t, speed))
            x, y, d = self.place(s)
            slope = math.atan2(under[f, 1] - under[f, 0], fore - hind)
            z = under[f, 0] - hind * math.tan(slope) - self.sink
            q = act(t, v)
            q["pitch"] = q.get("pitch", 0) + .8 * slope
            feet = []
            carried = q.pop("air", 0)
            for i in range(4):
                p, u, kind, far = self.foot(i, t)
                leg = a.FRONT if i < 2 else a.HIND
                along = (p[0] - x) * math.cos(d) + (p[1] - y) * math.sin(d)
                left = -(p[0] - x) * math.sin(d) + (p[1] - y) * math.cos(d)
                up = p[2] - self.sink - z + leg["ball"][1]
                back = np.clip(-(along - q.get("shift", 0) - a.base(i)[0]) / .2, 0, 1)
                lean, hang = leg["roll"] * back, leg["roll"] * .35 * back ** 2
                if u is not None and kind == "step":
                    big = .35 + .65 * min(far / leg["swing"], 1)
                    rise = math.sin(math.pi * u ** .8) ** 1.1
                    up += (leg["lift"] + self.sink) * big * rise
                    fold = big * math.sin(math.pi * min(u ** .75, 1)) ** 1.2
                    lean = lean * (1 - u) + leg["fold"] * fold
                    hang = hang * (1 - u) + leg["fold"] * 1.1 * fold
                feet.append([along, left, up, lean, hang])
            for i, target in enumerate(q.pop("carry", [None] * 4)):  # (share, forward, up, lean): a foot that the body carries, as in a leap
                if target and target[0] > 0:
                    share, df, du, lean = target
                    mid = np.array([0, 0, a.MIDDLE])
                    own = rotation(q["pitch"]) @ (a.base(i) + (df, 0, du) - mid) + mid + (q.get("shift", 0), 0, q.get("z", 0))
                    feet[i] = [*(np.array(feet[i][:3]) * (1 - share) + own * share), feet[i][3] * (1 - share) + lean * share, feet[i][4] * (1 - share) + lean * share]
            for i, (lean, hang) in q.pop("lean", {}).items():
                feet[i][3], feet[i][4] = feet[i][3] + lean, feet[i][4] + hang
            for i, (df, du) in q.pop("paw", {}).items():
                feet[i][0], feet[i][2] = feet[i][0] + df, feet[i][2] + du
            q["feet"] = [tuple(p) for p in feet]
            a.missed = 0
            m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(d + math.pi / 2, 4, "Z")
            poses.append(a.bones(q, m).astype(np.float32))
            self.worst.append((a.missed, f + 1))
            places.append((x, y, z, d))
        return np.array(poses), np.array(places)
