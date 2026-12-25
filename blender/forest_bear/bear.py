"""The brown bear: the downloaded black bear with another shape, real hair, own eyes and colours. Used by studio.py and the forest scripts.

Built on forest_hare/hare.py: the same moving of skin and hair, and the same leg and bone functions. The bear faces -y and z is up.
Everything here is in the units of the downloaded model, 2.9 m long; bones() makes it SIZE of that, about 1.74 m.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "forest_hare"))
import hare  # noqa: E402
from hare import POINTS, plain_name, step, unit, waves  # noqa: E402

hare.SOURCE = os.path.join(here, "cache", "source", "source", "BEAR_DEMO.fbx")
hare.SIZE = SIZE = .60
EYE = np.array([.090, -1.660, 1.457])
hare.EYE_SIZE = .0215
NOSE = np.array([0, -1.880, 1.335])
# Start of the bone's name: length of the hair. 0.10 is 6 cm on the finished bear. The first match counts.
HAIR = (("Eyelid", .010), ("Eye", .010), ("Nose", .008), ("Mouth", .014), ("Tongue", .010), ("Jaw", .042), ("Head", .036), ("Ear", .045),
        ("NeckFix1", .165), ("NeckFix2", .150), ("Neck", .135), ("Tail", .110), ("Spine", .120), ("Pelvis", .120), ("Chest", .135),
        ("LegB1", .120), ("LegB2", .070), ("LegB", .026), ("LegFCollarbone", .145), ("LegF1", .110), ("LegF2", .072), ("LegF3", .045),
        ("LegF", .026))


def bump(x, middle, width):
    return np.exp(-((x - middle) / width) ** 2)


def face(p):
    """A brown bear's head: broad, with a high forehead, a dip before the eyes and a wide muzzle. p: points of the head."""
    p = p.copy()
    y, z = p[:, 1].copy(), p[:, 2].copy()
    upper = step(1.36, 1.52, z)
    p[:, 0] *= 1 + .15 * bump(y, -1.40, .17) + .12 * bump(y, -1.80, .10)
    p[:, 2] += upper * (.012 * bump(y, -1.48, .10) - .016 * bump(y, -1.68, .06))
    p[:, 1] -= .050 * step(-1.60, -1.86, y)                 # a longer muzzle: a high forehead and short muzzle look like a cub
    return p


class Bear(hare.Hare):
    def __init__(self, hairs=360000, seed=5):
        super().__init__(hairs, seed)

    # ---------------------------------------------------------------- shape

    def build_skin(self, source):
        self.take_claws(source)
        super().build_skin(source)

    def take_claws(self, source):
        """The claws are pieces of their own in the model: near the ground, and not the body."""
        me = source.data
        co = np.array([source.matrix_world @ v.co for v in me.vertices])
        piece, edges = np.arange(len(co)), np.array([e.vertices[:] for e in me.edges])
        while True:
            low, new = np.minimum(piece[edges[:, 0]], piece[edges[:, 1]]), piece.copy()
            np.minimum.at(new, edges[:, 0], low)
            np.minimum.at(new, edges[:, 1], low)
            if (new == piece).all():
                break
            piece = new
        keep = np.nonzero((piece != piece[0]) & (co[:, 2] < .2))[0]
        new = np.full(len(co), -1)
        new[keep] = np.arange(len(keep))
        self.claw_p = co[keep]
        self.claw_w = np.zeros((len(keep), len(self.names)))
        for i, k in enumerate(keep):
            for g in me.vertices[k].groups:
                self.claw_w[i, g.group] = g.weight
        self.claw_w /= self.claw_w.sum(1, keepdims=True)
        self.claw_faces = [[int(new[i]) for i in f.vertices] for f in me.polygons if new[f.vertices[0]] >= 0]

    def shape(self, p, w, edges):
        """From an American black bear towards a brown bear."""
        p = p.copy()
        trunk = self.weight(w, "Spine", "Pelvis", "Chest", "Neck", "LegFCollarbone")[:, None]
        p = self.neighbours(p, edges, 3, .5 * trunk)
        trunk = trunk[:, 0]
        x, y, z = p.T.copy()
        upper = step(1.15, 1.70, z)
        # The hump of the shoulders, a lower rump, a neck that slopes down to the head
        p[:, 2] += trunk * upper * (.150 * bump(y, -.68, .30) * (1 - .45 * step(.10, .36, np.abs(x))) - .085 * bump(y, .32, .42))
        p[:, 2] -= trunk * (1 - upper) * .05 * bump(y, .0, .45)                         # a heavier belly
        neck = self.weight(w, "Neck")
        p[:, 0] *= 1 + .20 * neck + .06 * trunk
        p[:, 2] += neck * (z - 1.40) * .16
        # Thick legs: away from the line of the bone
        for name, more in (("LegB1", .08), ("LegB2", .20), ("LegF1", .12), ("LegF2", .20), ("LegF3", .12)):
            for side in "LR":
                bone = name[:4] + side + name[4:]
                if bone not in self.names:
                    continue
                a, b = self.rest[bone]
                b = self.rest[name[:4] + side + {"LegB1": "2", "LegF1": "2", "LegF2": "3"}.get(name, "Ankle")][0]
                along = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)[:, None]
                p += w[:, self.names.index(bone)][:, None] * more * (p - (a + (b - a) * along))
        # Broad paws
        for side in "LR":
            for start in ("LegF" + side, "LegB" + side):
                f = w[:, [n.startswith((start + "Ankle", start + "Digit")) for n in self.names]].sum(1)
                p[:, 0] += f * .10 * (p[:, 0] - (p[:, 0] * f).sum() / f.sum())
        # Small round ears, far apart
        for side, s in (("L", 1), ("R", -1)):
            root = self.rest[f"Ear{side}1"][0]
            f = w[:, [n.startswith("Ear" + side) for n in self.names]].sum(1)[:, None]
            p += f * ((p - root) * np.array([-.10, -.10, -.34]) + np.array([s * .022, .012, -.012]))
        tail = self.weight(w, "Tail")[:, None]
        p += tail * (self.rest["Tail1"][0] - p) * .35
        head = self.weight(w, "Head", "Jaw", "Nose", "Eye", "Mouth", "Tongue", "Ear")[:, None]
        p += head * (face(p) - p)
        hare.EYE = face(EYE[None])[0]
        self.nose = face(NOSE[None])[0]
        return p

    # ---------------------------------------------------------------- hair

    def fields(self):
        p, w = self.p, self.w
        lengths, ways = np.zeros(len(self.names)), np.zeros((len(self.names), 3))
        for i, name in enumerate(self.names):
            short = plain_name(name)
            lengths[i] = next((v for k, v in HAIR if short.startswith(k)), .05)
            ways[i] = unit(np.array(next(v for k, v in (
                ("Head", (0, 1, .25)), ("Nose", (0, 1, .2)), ("Eye", (0, 1, .3)), ("Mouth", (0, 1, -.2)), ("Jaw", (0, 1, -.45)), ("Ear", (0, .5, 1)),
                ("Neck", (0, 1, -.55)), ("Tail", (0, .5, -1)), ("LegFCollarbone", (0, .75, -1)), ("LegB1", (0, .8, -1)),
                ("LegF1", (0, .5, -1)), ("LegB2", (0, .25, -1)), ("LegF2", (0, .3, -1)), ("Leg", (0, -.5, -.6)), ("", (0, 1, -.50)))
                if short.startswith(k)), float))
        length, way = w @ lengths, w @ ways
        head = self.weight(w, "Head", "Jaw", "Mouth", "Nose")
        # Cheeks long, forehead shorter, muzzle very short
        length *= 1 + head * (.9 * bump(p[:, 1], -1.36, .12) - .58 * step(-1.56, -1.72, p[:, 1]))
        for side in (1, -1):
            length *= .45 + .55 * step(.022, .075, np.linalg.norm(p - hare.EYE * (side, 1, 1), axis=1))
        trunk = self.weight(w, "Spine", "Pelvis", "Chest", "Neck")
        length *= 1 + .25 * trunk * step(-.1, -.8, self.n[:, 2]) + .25 * trunk * bump(p[:, 1], -.72, .3) * step(1.6, 1.85, p[:, 2])
        self.foot = self.weight(w, "LegBAnkle", "LegBDigit", "LegFAnkle", "LegFDigit")
        self.sole = self.foot * step(-.35, -.65, self.n[:, 2])
        length = np.maximum(self.neighbours(length[:, None], self.edges, 14, .7)[:, 0], .006)
        for _ in range(3):
            way = unit(way - self.n * (way * self.n).sum(1, keepdims=True))
            way = self.neighbours(way, self.edges, 10, .7)
        return length, unit(way - self.n * (way * self.n).sum(1, keepdims=True))

    def colours(self):
        """Of the skin: dark, so that thin places look like shadow in the fur."""
        c = np.tile(np.array([.040, .023, .014]), (len(self.p), 1))
        c += (np.array([.030, .026, .025]) - c) * np.clip(self.sole, 0, 1)[:, None]
        muzzle = self.weight(self.w, "Head", "Jaw", "Mouth", "Nose") * step(-1.60, -1.72, self.p[:, 1])
        c += (np.array([.095, .055, .030]) - c) * muzzle[:, None]
        nose = np.linalg.norm((self.p - self.nose) / np.array([1.15, 1, .9]), axis=1)
        c +=(np.array([.012, .011, .012]) - c) * step(.062, .046, nose)[:, None]
        for side in (1, -1):
            d = np.linalg.norm(self.p - hare.EYE * (side, 1, 1), axis=1)
            c += (np.array([.010, .008, .007]) - c) * step(.036, .026, d)[:, None]
        return c

    def grow(self, count):
        r = self.rng
        length, way = self.fields()
        self.skin_colour = self.colours()
        a, b, c = (self.p[self.tri[:, i]] for i in range(3))
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
        fine = 1 + 2.4 * self.weight(self.w, "Head", "Jaw", "Nose", "Mouth", "Ear", "Eye") + .8 * self.foot
        # The short hair of the muzzle and round the eyes must be much denser to cover the skin
        fine += 9 * self.weight(self.w, "Head", "Jaw", "Nose", "Mouth", "Eye") * step(-1.52, -1.68, self.p[:, 1])
        chance = area * fine[self.tri].mean(1)
        t = r.choice(len(self.tri), count, p=chance / chance.sum())
        u, v = r.random(count), r.random(count)
        u, v = np.where(u + v > 1, 1 - u, u), np.where(u + v > 1, 1 - v, v)
        bary = np.stack([1 - u - v, u, v], 1)

        def at(field):
            return (field[self.tri[t]] * bary.reshape(bary.shape + (1,) * (field.ndim - 1))).sum(1)

        root, normal, long = at(self.p), unit(at(self.n)), at(length)
        # No hair inside the mouth, on the soles, the nose or the eyes
        tree = BVHTree.FromPolygons(self.p.tolist(), self.tri.tolist())
        free = np.array([tree.ray_cast(Vector(q + m * .002), Vector(m), .012)[0] is None for q, m in zip(root, normal)])
        free &= at(self.sole) < .5
        free &= np.linalg.norm((root - self.nose) / np.array([1.15, 1, .9]), axis=1) > .046
        for side in (1, -1):
            free &= np.linalg.norm(root - hare.EYE * (side, 1, 1), axis=1) > .024
        t, bary, root, normal, long = t[free], bary[free], root[free], normal[free], long[free]
        n = len(root)
        flow = at(way)
        thick = step(.03, .09, long)                        # 0 on short-haired parts, 1 on the body
        guard = r.random(n) < .10 + .14 * thick
        across = np.cross(normal, flow)
        swing = .30 * waves(root, .28, 1) + .26 * waves(root, .09, 2) * thick + r.normal(0, .15, n)
        flow = unit(flow + across * swing[:, None])
        rise0 = np.radians(50 + 10 * waves(root, .12, 6) * thick + r.normal(0, 8, n) + 8 * guard)
        rise1 = np.radians(12 + 13 * waves(root, .10, 7) * thick + r.normal(0, 8, n))
        size = long * np.where(guard, r.uniform(.95, 1.30, n), r.uniform(.50, .92, n)) * (1 + .20 * waves(root, .16, 8) * thick)
        s = np.linspace(0, 1, POINTS)
        points = np.empty((n, POINTS, 3))
        points[:, 0] = root - normal * .003
        for i in range(1, POINTS):
            e = rise0 + (rise1 - rise0) * (s[i] + s[i - 1]) / 2
            down = np.array([0, 0, -.16]) * (s[i] * thick)[:, None]          # long hair hangs
            points[:, i] = points[:, i - 1] + (size / (POINTS - 1))[:, None] * unit(flow * np.cos(e)[:, None] + normal * np.sin(e)[:, None] + down)
        # Tufts: the tips lean towards the nearest leading hair
        leaders = r.choice(n, n // 60, replace=False)
        near = KDTree(len(leaders))
        for i, l in enumerate(leaders):
            near.insert(root[l], i)
        near.balance()
        lead = leaders[np.array([near.find(q)[1] for q in root])]
        pull = (r.uniform(.25, .90, n)[lead] * np.where(guard, .5, 1) * (.15 + .85 * thick))[:, None, None] * (s ** 1.4)[None, :, None]
        points += (points[lead] - points) * pull
        # Colour: dark at the root, lighter towards the tip. Legs and feet dark, head and hump lighter, muzzle greyish tan
        # Judged in the forest's blue light, where it looks much darker and colder than in studio.py
        body = np.array([.122, .053, .020])
        pale = np.array([.345, .172, .070])
        dark = np.array([.046, .022, .011])
        legs = at(self.weight(self.w, "LegB2", "LegF2", "LegF3", "LegBA", "LegBD", "LegFA", "LegFD"))
        legs = np.clip(legs + .45 * at(self.weight(self.w, "LegB1", "LegF1")) + .16 * waves(root, .2, 9), 0, 1)
        light = np.clip(.40 * at(self.weight(self.w, "Head", "Jaw", "Ear")) + .50 * bump(root[:, 1], -.75, .4) * step(1.35, 1.85, root[:, 2])
                        + .20 + .22 * waves(root, .30, 10) + r.normal(0, .10, n)[lead], 0, 1)
        muzzle = at(self.weight(self.w, "Head", "Jaw", "Mouth", "Nose")) * step(-1.62, -1.76, root[:, 1])
        tip = body + (pale - body) * light[:, None]
        tip += (dark - tip) * (.82 * legs)[:, None]
        tip += (np.array([.240, .142, .075]) - tip) * (.8 * muzzle)[:, None]
        base = .34 * tip
        colour = base[:, None] + (tip - base)[:, None] * step(.15, .95, s)[None, :, None]
        colour *= r.normal(1, .10, n)[:, None, None] * r.normal(1, .10, n)[lead][:, None, None]
        # Snow caught in the long hair of the back, in patches
        snow = step(.50, .85, normal[:, 2]) * thick * step(-.30, .35,waves(root, .17, 12) + .35 * waves(root, .05, 13)) * (r.random(n) < .75)
        colour += (np.array([.80, .83, .88]) - colour) * (snow[:, None] * step(.55, .85, s)[None])[..., None]
        radius = np.where(guard, .00042, .00034) * (.55 + .45 * thick)
        self.tie(t, bary, points, colour, radius[:, None] * (1 - .70 * s ** 1.5))
        upward = np.where((snow > .5) & guard)[0]
        self.crystals = r.choice(upward, min(500, len(upward)), replace=False)

    # ---------------------------------------------------------------- objects

    def make_objects(self):
        super().make_objects()
        self.grains *= .9
        for o, _ in self.eyes:
            for node in o.data.materials[0].node_tree.nodes:
                if node.type == "VECT_MATH" and node.operation == "DOT_PRODUCT":        # where the eye looks
                    node.inputs[1].default_value = Vector((np.sign(_.translation.x) * .62, -.78, .05)).normalized()
        me = bpy.data.meshes.new("bear_claws")
        me.from_pydata(self.claw_p.tolist(), [], self.claw_faces)
        me.shade_smooth()
        me.materials.append(self.surface("bear_claws", (.085, .062, .042), .38))
        self.claws = bpy.data.objects.new("bear_claws", me)
        bpy.context.scene.collection.objects.link(self.claws)

    # ---------------------------------------------------------------- movement

    def stand(self):
        self.use("BlackBear_Idle")
        self.turn("Neck1", 9)

    def walk(self, frame, low=9):
        """The model's own walk, frame 1-31, with the head lower, as a brown bear carries it."""
        self.use("WalkFast_F", frame)
        self.turn("Neck1", low)

    def apply(self, bones, floor=None):
        skin = super().apply(bones, floor)
        each = np.einsum("vn,nij->vij", self.claw_w, bones)
        claws = np.einsum("nij,nj->ni", each[:, :, :3], self.claw_p) + each[:, :, 3]
        self.claws.data.vertices.foreach_set("co", claws.astype(np.float32).ravel())
        self.claws.data.update()
        return skin
