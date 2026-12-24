"""The mountain hare: corrected shape, pale skin, real hair, eyes, whiskers. Used by studio.py and the forest scripts.

The model is only a source of points, weights and bones. Everything is moved by numpy with the same bone matrices, so each
hair stays on its place on the skin in every frame. Metres; the hare faces -y and z is up.
Another animal needs its own ANIMAL-like tables (HAIR, SIZE) and shape(), and can use the rest as it is.
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

here = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(here, "cache", "source", "source", "RABBIT_DEMO.fbx")
SIZE = .95            # the whole hare; about 55 cm long when it sits crouched
POINTS = 6            # on each hair
EYE, EYE_SIZE = np.array([.0290, -.3645, .3895]), .0122
# Start of the bone's name: length of the hair in metres. The first match counts.
HAIR = (("Eyelid", .003), ("Eye", .003), ("NeckFix2", .044), ("NeckFix1", .036), ("Neck", .036), ("Nose", .004), ("Jaw", .012),
        ("Head", .012), ("Ear", .007), ("Tail", .036), ("Spine", .034), ("Pelvis", .035), ("Chest", .035), ("LegB1", .036),
        ("LegB2", .027), ("LegB", .017), ("LegFCollarbone", .030), ("LegF1", .023), ("LegF2", .014), ("LegF", .012))


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def waves(p, size, seed):
    """Smooth noise around 0, about -1 to 1, with lumps of the given size."""
    r = np.random.default_rng(seed)
    k = unit(r.normal(size=(9, 3))) * r.uniform(.6, 1.6, (9, 1)) * math.pi / size
    return np.sin(p @ k.T + r.uniform(0, 6.283, 9)).sum(1) / 4.2


def plain_name(bone):
    """LegBL1 and LegBR1 are both LegB1, EarL2 is Ear2."""
    for a in ("LegB", "LegF", "Ear"):
        if bone.startswith(a):
            return a + bone[len(a) + 1:]
    return bone


class Hare:
    def __init__(self, hairs=260000, seed=5):
        self.rng = np.random.default_rng(seed)
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=SOURCE)
        new = [o for o in bpy.data.objects if o not in before]
        self.arm = next(o for o in new if o.type == "ARMATURE")
        source = next(o for o in new if o.type == "MESH")
        self.arm.hide_render = True
        self.actions = {a.name.split("|")[-1]: a for a in bpy.data.actions}
        self.names = [g.name for g in source.vertex_groups]
        self.world = self.arm.matrix_world.copy()
        self.rest = {b.name: (np.array(self.world @ b.head_local), np.array(self.world @ b.tail_local)) for b in self.arm.data.bones}
        self.build_skin(source)
        bpy.data.objects.remove(source)
        self.grow(hairs)
        self.make_objects()

    # ---------------------------------------------------------------- shape

    def weight(self, w, *starts):
        """Total weight of the bones whose plain names begin so, for each point."""
        return w[:, [plain_name(n).startswith(starts) for n in self.names]].sum(1)

    def build_skin(self, source):
        me = source.data
        co = np.array([source.matrix_world @ v.co for v in me.vertices])
        w = np.zeros((len(co), len(self.names)))
        for v in me.vertices:
            for g in v.groups:
                w[v.index, g.group] = g.weight
        # Only the largest piece: the model's own eyes, teeth and tongue are left out.
        bm = bmesh.new()
        bm.from_mesh(me)
        for v in bm.verts:
            v.co = co[v.index]
        bm.verts.ensure_lookup_table()
        seen, todo = {0}, [bm.verts[0]]
        while todo:
            for e in todo.pop().link_edges:
                for v in e.verts:
                    if v.index not in seen:
                        seen.add(v.index)
                        todo.append(v)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in seen], context="VERTS")
        bmesh.ops.join_triangles(bm, faces=bm.faces[:], angle_face_threshold=.7, angle_shape_threshold=.7, cmp_seam=False,
                                 cmp_sharp=False, cmp_uvs=False, cmp_vcols=False, cmp_materials=False)
        clean = bpy.data.meshes.new("hare")
        bm.to_mesh(clean)
        bm.free()
        keep = np.array(sorted(seen))
        co, w = co[keep], w[keep]
        edges = np.array([e.vertices[:] for e in clean.edges])
        co = self.shape(co, w, edges)
        clean.vertices.foreach_set("co", co.astype(np.float32).ravel())
        o = bpy.data.objects.new("hare_source", clean)
        bpy.context.scene.collection.objects.link(o)
        for n in self.names:
            o.vertex_groups.new(name=n)
        for i, j in zip(*np.nonzero(w)):
            o.vertex_groups[int(j)].add([int(i)], float(w[i, j]), "REPLACE")
        m = o.modifiers.new("smooth", "SUBSURF")
        m.levels = m.render_levels = 2
        bpy.context.view_layer.update()
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        fine = bpy.data.meshes.new_from_object(e)
        bpy.data.objects.remove(o)
        fine.calc_loop_triangles()
        n = len(fine.vertices)
        self.p = np.empty(n * 3, np.float32)
        fine.vertices.foreach_get("co", self.p)
        self.p = self.p.reshape(-1, 3).astype(float)
        self.w = np.zeros((n, len(self.names)))
        for v in fine.vertices:
            for g in v.groups:
                self.w[v.index, g.group] = g.weight
        self.w /= np.maximum(self.w.sum(1, keepdims=True), 1e-9)
        self.tri = np.empty(len(fine.loop_triangles) * 3, np.int32)
        fine.loop_triangles.foreach_get("vertices", self.tri)
        self.tri = self.tri.reshape(-1, 3)
        self.edges = np.empty(len(fine.edges) * 2, np.int32)
        fine.edges.foreach_get("vertices", self.edges)
        self.edges = self.edges.reshape(-1, 2)
        self.n = np.empty(n * 3, np.float32)
        fine.vertex_normals.foreach_get("vector", self.n)
        self.n = self.n.reshape(-1, 3).astype(float)
        self.mesh = fine

    @staticmethod
    def neighbours(v, edges, times, mask=1.0):
        """Averages each value with those beside it."""
        many = np.bincount(edges.ravel(), minlength=len(v))[:, None]
        for _ in range(times):
            total = np.zeros_like(v)
            for a, b in ((0, 1), (1, 0)):
                for c in range(v.shape[1]):
                    total[:, c] += np.bincount(edges[:, a], v[edges[:, b], c], len(v))
            v = v + (total / np.maximum(many, 1) - v) * mask
        return v

    def shape(self, p, w, edges):
        """From a wild rabbit towards a mountain hare in winter."""
        p = p.copy()
        trunk = self.weight(w, "Spine", "Pelvis", "Chest", "Neck")[:, None]
        p = self.neighbours(p, edges, 6, .6 * trunk)
        # A thicker neck, as under winter fur
        neck, nape = self.weight(w, "Neck")[:, None], self.rest["Neck1"][0]
        p += neck * (p - nape) * np.array([.22, 0, .16])
        # Tail: short and round
        base = self.rest["Tail1"][0]
        t = self.weight(w, "Tail")[:, None]
        p += t * ((p - base) * np.array([1.25, .62, 1.1]) + base - p)
        # Hind feet: broad, like snowshoes
        for side in "LR":
            for bones, wide, thick in ((("LegB%s3" % side, "LegB%sAnkle" % side), 1.55, 1.18), (("LegF%s3" % side, "LegF%sAnkle" % side), .98, .88)):
                i = [self.names.index(b) for b in bones if b in self.names]
                f = w[:, i].sum(1)[:, None]
                middle = (p * f).sum(0) / f.sum()
                p += f * (p - middle) * np.array([wide - 1, thick - 1, 0])
        # Eyes: a little smaller than in the model
        for side in (1, -1):
            eye = EYE * (side, 1, 1)
            d = np.linalg.norm(p - eye, axis=1)[:, None]
            p += (eye - p) * .17 * step(.034, .015, d)
        return p

    # ---------------------------------------------------------------- hair

    def fields(self):
        """Length and direction of the hair, colours and thickness, for each point of the skin."""
        p, w = self.p, self.w
        lengths, ways = np.zeros(len(self.names)), np.zeros((len(self.names), 3))
        for i, name in enumerate(self.names):
            short = plain_name(name)
            lengths[i] = next((v for k, v in HAIR if short.startswith(k)), .012)
            a, b = self.rest[name]
            along = (b - a) / max(np.linalg.norm(b - a), 1e-9)
            if short.startswith(("Head", "Nose", "Eye")):
                along = np.array([0, 1, .30])
            elif short.startswith("Jaw"):
                along = np.array([0, 1, -.25])
            elif short.startswith("NeckFix2"):
                along = np.array([0, .7, -1])
            elif short.startswith(("Neck", "Spine", "Pelvis", "Chest")):
                along = np.array([0, 1, -.30])
            elif short.startswith("Tail"):
                along = np.array([0, 1, .1])
            elif short.startswith("LegB1"):
                along = np.array([0, .75, -1])
            elif "Collarbone" in short:
                along = np.array([0, .7, -1])
            ways[i] = unit(along)
        length, way = w @ lengths, w @ ways
        trunk = self.weight(w, "Spine", "Pelvis", "Chest")
        length *= 1 + .28 * trunk * step(.1, -.7, self.n[:, 2])                   # belly
        head = self.weight(w, "Head", "Jaw", "Nose")
        length *= 1 - head * .55 * step(-.350, -.415, p[:, 1])                     # shorter towards the nose
        for side in (1, -1):
            d = np.linalg.norm(p - EYE * (side, 1, 1), axis=1)
            length *= .25 + .75 * step(.012, .030, d)
        length = np.maximum(self.neighbours(length[:, None], self.edges, 12, .7)[:, 0], .002)
        # On the skin, and smooth from one part of the body to the next
        for _ in range(3):
            way = unit(way - self.n * (way * self.n).sum(1, keepdims=True))
            way = self.neighbours(way, self.edges, 8, .7)
        way = unit(way - self.n * (way * self.n).sum(1, keepdims=True))
        ear = np.zeros(len(p))                                                      # 0 at the root of an ear, 1 at its tip
        for side in "LR":
            a, b = self.rest[f"Ear{side}1"][0], self.rest[f"Ear{side}3"][1]
            line = unit(b - a)
            mine = w[:, [n.startswith("Ear" + side) for n in self.names]].sum(1)
            high = ((p - a) @ line)
            ear = np.where(mine > .5, high / high[mine > .5].max(), ear)
        self.ear = ear
        self.black = step(.74, .82, ear + .025 * waves(p, .012, 3))
        return length, way

    def colours(self):
        """Of the skin: pale everywhere, so that nothing brown shows through."""
        p, w = self.p, self.w
        c = np.tile(np.array([.70, .67, .65]), (len(p), 1))

        def mix(amount, colour):
            nonlocal c
            c = c + (np.array(colour) - c) * np.clip(amount, 0, 1)[:, None]

        mix(self.weight(w, "Ear") * .8, (.60, .52, .50))
        mix(self.black, (.012, .011, .012))
        nose = np.linalg.norm((p - np.array([0, -.4235, .3440])) / np.array([1.0, 1, .8]), axis=1)
        mix(step(.011, .002, nose), (.40, .31, .30))
        for side in (1, -1):
            mix(step(.0165, .0140, np.linalg.norm(p - EYE * (side, 1, 1), axis=1)), (.09, .07, .07))
        return c

    def grow(self, count):
        r = self.rng
        length, way = self.fields()
        self.skin_colour = self.colours()
        a, b, c = (self.p[self.tri[:, i]] for i in range(3))
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
        fine = 1 + 1.1 * self.weight(self.w, "Head", "Jaw", "Nose", "Ear", "Eye") + .5 * self.weight(self.w, "LegB3", "LegBA", "LegF3", "LegFA")
        chance = area * fine[self.tri].mean(1)
        t = r.choice(len(self.tri), count, p=chance / chance.sum())
        u, v = r.random(count), r.random(count)
        u, v = np.where(u + v > 1, 1 - u, u), np.where(u + v > 1, 1 - v, v)
        bary = np.stack([1 - u - v, u, v], 1)

        def at(field):
            return (field[self.tri[t]] * bary.reshape(bary.shape + (1,) * (field.ndim - 1))).sum(1)

        root, normal, long = at(self.p), unit(at(self.n)), at(length)
        # No hair inside the mouth and the nose, on the eye or behind the eyelid
        tree = BVHTree.FromPolygons(self.p.tolist(), self.tri.tolist())
        free = np.array([tree.ray_cast(Vector(q + m * .0006), Vector(m), .010)[0] is None for q, m in zip(root, normal)])
        for side in (1, -1):
            free &= np.linalg.norm(root - EYE * (side, 1, 1), axis=1) > .0132
        free &= np.linalg.norm((root - np.array([0, -.4245, .3440])) / np.array([1.0, 1, .8]), axis=1) > .0042
        t, bary, root, normal, long = t[free], bary[free], root[free], normal[free], long[free]
        n = len(root)
        flow = at(way)
        thick = step(.012, .026, long)                      # 0 on short-haired parts, 1 on the body
        guard = r.random(n) < .05 + .08 * thick
        # Uneven direction: large calm waves, partings at the shoulder and hip, and each hair a little on its own
        across = np.cross(normal, flow)
        crease = (at(self.weight(self.w, "LegB1", "LegFCollarbone", "LegF1")[:, None]))[:, 0]
        crease = 4 * crease * (1 - crease)
        swing = .22 * waves(root, .05, 1) + .20 * waves(root, .016, 2) * thick + .55 * crease * waves(root, .03, 4) + r.normal(0, .13, n)
        flow = unit(flow + across * swing[:, None])
        rise0 = np.radians(48 + 9 * waves(root, .022, 6) * thick + r.normal(0, 7, n) + 8 * guard)
        rise1 = np.radians(13 + 10 * waves(root, .018, 7) * thick + r.normal(0, 7, n) + 5 * guard)
        size = long * np.where(guard, r.uniform(1.0, 1.32, n), r.uniform(.55, .95, n)) * (1 + .10 * waves(root, .03, 8) * thick)
        s = np.linspace(0, 1, POINTS)
        points = np.empty((n, POINTS, 3))
        points[:, 0] = root - normal * .0008
        for i in range(1, POINTS):
            e = rise0 + (rise1 - rise0) * (s[i] + s[i - 1]) / 2
            points[:, i] = points[:, i - 1] + (size / (POINTS - 1))[:, None] * (flow * np.cos(e)[:, None] + normal * np.sin(e)[:, None])
        # Tufts: the tips lean towards the nearest leading hair
        leaders = r.choice(n, n // 55, replace=False)
        near = KDTree(len(leaders))
        for i, l in enumerate(leaders):
            near.insert(root[l], i)
        near.balance()
        lead = leaders[np.array([near.find(q)[1] for q in root])]
        pull = (r.uniform(.25, .85, n)[lead] * np.where(guard, .45, 1) * (.25 + .75 * thick))[:, None, None] * (s ** 1.4)[None, :, None]
        points += (points[lead] - points) * pull
        # Colour: soft white, a faint warm grey at the roots, nose and feet; black on the ear tips
        tip, base = np.array([.86, .85, .83]), np.array([.62, .585, .55])
        grey = np.clip(.30 * at(self.weight(self.w, "LegB3", "LegBA", "LegF3", "LegFA")[:, None])[:, 0]
                       + .55 * step(-.385, -.42, root[:, 1]) + .10 * waves(root, .04, 9), 0, 1)
        colour = base + (tip - base) * step(.0, .55, s)[None, :, None] * np.ones((n, 1, 1))
        colour += (np.array([.60, .56, .52]) - colour) * grey[:, None, None]
        colour *= r.normal(1, .035, n)[:, None, None]
        black = (at(self.black[:, None])[:, 0] > r.uniform(.2, .8, n))
        colour[black] = (.010, .009, .010)
        radius = np.where(guard, .000125, .000105) * (.75 + .35 * thick)
        self.tie(t, bary, points, colour, radius[:, None] * (1 - .72 * s ** 1.5))
        self.whiskers()
        upward = np.where((normal[:, 2] > .72) & (thick > .8) & guard)[0]
        self.crystals = r.choice(upward, min(80, len(upward)), replace=False)

    def tie(self, t, bary, points, colour, radius):
        self.h_tri, self.h_bary, self.h_points, self.h_colour, self.h_radius = t, bary, points, np.clip(colour, 0, 1), radius

    def whiskers(self):
        r = self.rng
        middle = self.p[self.tri].mean(1)
        new = []
        for side in (1, -1):
            spots = np.where((np.linalg.norm(middle - np.array([side * .017, -.405, .335]), axis=1) < .011) & (middle[:, 0] * side > .008))[0]
            for t in r.choice(spots, 13, replace=False):
                way = unit(np.array([side, r.uniform(.1, .8), r.uniform(-.45, .15)]))
                s = np.linspace(0, 1, POINTS)[:, None]
                long = r.uniform(.035, .065)
                new.append((t, middle[t] + way * long * s + np.array([0, .25, -.22]) * long * s ** 2))
        k = len(new)
        s = np.linspace(0, 1, POINTS)
        self.tie(np.append(self.h_tri, [t for t, _ in new]), np.vstack([self.h_bary, np.full((k, 3), 1 / 3)]),
                 np.concatenate([self.h_points, [q for _, q in new]]),
                 np.concatenate([self.h_colour, np.where(np.arange(k) % 2, .75, .05)[:, None, None] * np.ones((k, POINTS, 3))]),
                 np.concatenate([self.h_radius, np.tile(.00019 * (1 - .8 * s), (k, 1))]))

    # ---------------------------------------------------------------- objects

    def make_objects(self):
        def put(name, data):
            o = bpy.data.objects.new(name, data)
            bpy.context.scene.collection.objects.link(o)
            return o

        c = self.mesh.attributes.new("tint", "FLOAT_COLOR", "POINT")
        c.data.foreach_set("color", np.hstack([self.skin_colour, np.ones((len(self.p), 1))]).astype(np.float32).ravel())
        self.mesh.shade_smooth()
        self.mesh.materials.clear()
        self.mesh.materials.append(self.surface("hare_skin", rough=.6, tint=True))
        self.skin = put("hare_skin", self.mesh)
        n = len(self.h_points)
        hair = bpy.data.hair_curves.new("hare_hair")
        hair.add_curves([POINTS] * n)
        hair.attributes.new("radius", "FLOAT", "POINT") if "radius" not in hair.attributes else None
        hair.attributes["radius"].data.foreach_set("value", self.h_radius.astype(np.float32).ravel())
        c = hair.attributes.new("tint", "FLOAT_COLOR", "POINT")
        c.data.foreach_set("color", np.concatenate([self.h_colour, np.ones((n, POINTS, 1))], 2).astype(np.float32).ravel())
        m = bpy.data.materials.new("hare_hair")
        nodes, link = m.node_tree.nodes, m.node_tree.links.new
        nodes.clear()
        s, tint = nodes.new("ShaderNodeBsdfHairPrincipled"), nodes.new("ShaderNodeAttribute")
        tint.attribute_name = "tint"
        s.parametrization = "COLOR"
        s.inputs["Roughness"].default_value, s.inputs["Radial Roughness"].default_value = .42, .55
        link(tint.outputs["Color"], s.inputs["Color"])
        link(s.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
        hair.materials.append(m)
        self.hair = put("hare_hair", hair)
        # Eyes: dark brown, wet
        self.eyes = []
        for side in (1, -1):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=EYE_SIZE)
            o = bpy.context.object
            o.name = "hare_eye"
            o.data.shade_smooth()
            o.data.materials.append(self.eye_material(side))
            self.eyes.append((o, Matrix.Translation(EYE * (side, 1, 1))))
        # Snow crystals: small uneven grains
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
        ball = np.array([v.co for v in bm.verts])
        faces = np.array([[v.index for v in f.verts] for f in bm.faces])
        bm.free()
        k = len(self.crystals)
        self.grains = ball[None] * self.rng.uniform(.55, 1.2, (k, len(ball), 1)) * (.0005 + .0012 * self.rng.random((k, 1, 1)) ** 2)
        me = bpy.data.meshes.new("hare_snow")
        me.from_pydata(self.grains.reshape(-1, 3).tolist(), [], (faces[None] + np.arange(k)[:, None, None] * len(ball)).reshape(-1, 3).tolist())
        me.materials.append(self.surface("hare_snow", (.88, .90, .93), .4))
        self.snow = put("hare_snow", me)

    @staticmethod
    def surface(name, colour=(1, 1, 1), rough=.6, tint=False):
        m = bpy.data.materials.new(name)
        s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        s.inputs["Base Color"].default_value, s.inputs["Roughness"].default_value = (*colour, 1), rough
        if tint:
            a = m.node_tree.nodes.new("ShaderNodeAttribute")
            a.attribute_name = "tint"
            m.node_tree.links.new(a.outputs["Color"], s.inputs["Base Color"])
        return m

    def eye_material(self, side):
        m = self.surface("hare_eye", rough=.04)
        nodes, link = m.node_tree.nodes, m.node_tree.links.new
        s = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        s.inputs["Specular IOR Level"].default_value = .32  # wet, but not a mirror of the whole sky
        dot, ramp = nodes.new("ShaderNodeVectorMath"), nodes.new("ShaderNodeValToRGB")
        dot.operation = "DOT_PRODUCT"
        out = nodes.new("ShaderNodeVectorMath")
        out.operation = "NORMALIZE"
        link(nodes.new("ShaderNodeTexCoord").outputs["Object"], out.inputs[0])
        link(out.outputs[0], dot.inputs[0])
        dot.inputs[1].default_value = Vector((side * .88, -.45, .08)).normalized()
        link(dot.outputs["Value"], ramp.inputs[0])
        e = ramp.color_ramp.elements
        e[0].position, e[0].color = .56, (.010, .006, .004, 1)
        e[1].position, e[1].color = .66, (.042, .017, .008, 1)
        for at, colour in ((.72, (.030, .012, .006, 1)), (.77, (.002, .0015, .0015, 1))):
            e.new(at).color = colour
        link(ramp.outputs[0], s.inputs["Base Color"])
        return m

    # ---------------------------------------------------------------- movement

    def use(self, action, frame=1):
        self.arm.animation_data.action = self.actions[action]
        self.arm.animation_data.action_slot = self.actions[action].slots[0]
        whole = math.floor(frame)
        bpy.context.scene.frame_set(whole, subframe=frame - whole)
        pose = {b.name: b.matrix_basis.copy() for b in self.arm.pose.bones}
        self.arm.animation_data.action = None
        for b in self.arm.pose.bones:
            b.matrix_basis = pose[b.name]
        bpy.context.view_layer.update()

    def at(self, bone, end="head"):
        return self.world @ getattr(self.arm.pose.bones[bone], end)

    def rotate(self, bone, rotation):
        """Turns a bone, with everything below it, about its beginning. The rotation is in world directions."""
        b = self.arm.pose.bones[bone]
        m = self.world @ b.matrix
        h = m.translation.copy()
        b.matrix = self.world.inverted() @ Matrix.Translation(h) @ rotation.to_matrix().to_4x4() @ Matrix.Translation(-h) @ m
        bpy.context.view_layer.update()

    def turn(self, bone, degrees, axis="X"):
        """About the sideways axis a positive angle takes the front end down."""
        self.rotate(bone, Matrix.Rotation(math.radians(degrees), 3, axis).to_quaternion())

    def aim(self, bone, way, end=None):
        """Points a bone so that its end (or the beginning of another bone) lies in the given direction."""
        now = (self.at(end) if end else self.at(bone, "tail")) - self.at(bone)
        self.rotate(bone, now.rotation_difference(Vector(way)))

    def leg(self, name, target, toes, bend):
        """Puts the wrist or heel of a leg (LegFL, LegBR ...) in a place, with the foot in the direction 'toes'."""
        one, two, foot = name + "1", name + "2", name + "3"
        a, target, bend = self.at(one), Vector(target), Vector(bend)
        l1, l2 = (self.at(two) - a).length, (self.at(foot) - self.at(two)).length
        d = target - a
        far = min(max(d.length, abs(l1 - l2) * 1.02), (l1 + l2) * .995)
        d.normalize()
        x = (l1 * l1 - l2 * l2 + far * far) / (2 * far)
        side = (bend - d * bend.dot(d)).normalized()
        knee = a + d * x + side * math.sqrt(max(l1 * l1 - x * x, 0))
        self.aim(one, knee - a, two)
        self.aim(two, a + d * far - self.at(two), foot)
        self.aim(foot, toes, name + "Ankle")

    def sit(self, up=0):
        """Sits and looks around: front legs under the chest, head and ears up. up = 1: on its hind legs, listening."""
        self.use("Rabbit_Idle")
        self.turn("Pelvis", -20 - 24 * up)
        for s in "LR":
            self.turn(f"LegB{s}1", 20 + 24 * up)
        self.turn("Spine2", -4 - 12 * up)
        self.turn("Chest", -8 * up)
        self.turn("Neck1", -22 + 12 * up)
        self.turn("Head", 22 + 30 * up)
        self.aim("Tail1", (0, 1, .15))
        self.aim("Tail2", (0, 1, .3))
        for s, x in (("L", 1), ("R", -1)):
            ground = Vector((x * .036, -.108 + .010 * x, .040))
            hanging = self.at(f"LegF{s}1") + Vector((-x * .012, -.065 - .012 * x, -.115))
            self.leg("LegF" + s, ground.lerp(hanging, up), (x * .02, -.75 + .35 * up, -.60 - .3 * up), (x * .15, 1, .1))
            self.turn(f"LegF{s}Ankle", -25 + 40 * up)

    def bones(self, place=None):
        """The present pose as one 3 x 4 matrix for each bone, from the resting shape to the scene."""
        w, inverse = self.world, self.world.inverted()
        bones = np.array([(w @ self.arm.pose.bones[n].matrix @ self.arm.data.bones[n].matrix_local.inverted() @ inverse) for n in self.names])
        place = (place or Matrix()) @ Matrix.Scale(SIZE, 4)
        return np.einsum("ij,njk->nik", np.array(place), bones)[:, :3]

    def update(self, place=None, floor=None):
        """Moves the skin and every hair to the present pose. 'place' is the hare's place in the scene."""
        return self.apply(self.bones(place), floor)

    def apply(self, bones, floor=None):
        """Moves the skin, hair, eyes and snow grains to a pose saved from bones()."""
        each = np.einsum("vn,nij->vij", self.w, bones)

        def move(m, q):
            return np.einsum("nij,n...j->n...i", m[:, :, :3], q) + (m[:, :, 3] if q.ndim == 2 else m[:, None, :, 3])

        skin = move(each, self.p)
        mine = (each[self.tri[self.h_tri]] * self.h_bary[:, :, None, None]).sum(1)
        hair = move(mine, self.h_points)
        if floor is not None:
            hair[..., 2] = np.maximum(hair[..., 2], floor + .0004)
        self.mesh.vertices.foreach_set("co", skin.astype(np.float32).ravel())
        self.mesh.update()
        self.hair.data.points.foreach_set("position", hair.astype(np.float32).ravel())
        self.hair.data.update_tag()
        grains = self.grains + hair[self.crystals, -2][:, None]
        self.snow.data.vertices.foreach_set("co", grains.astype(np.float32).ravel())
        self.snow.data.update()
        head = Matrix([*bones[self.names.index("Head")].tolist(), (0, 0, 0, 1)])
        for o, where in self.eyes:
            o.matrix_world = head @ where
        bpy.context.view_layer.update()
        return skin
