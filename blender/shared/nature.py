"""Trees, shrubs, sedge and ground made by script, for the summer_lake and ruska scenes.

Only the spruce twigs are from outside: Poly Haven fir_sapling_medium, CC0.
"""
from common import *  # noqa: F401,F403
from common import Nodes, add, load, material, mesh, np, bpy, math, Matrix


# ---- noise -------------------------------------------------------------------------------------------------------

def hashed(i, j, seed):
    h = (i.astype(np.int64) * 374761393 + j.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 0xFFFFFF


def noise(x, y, seed, octaves=3, rough=.5):
    x, y = np.asarray(x, float), np.asarray(y, float)
    total, size, amount = 0, 0, 1.0
    for o in range(octaves):
        i, j = np.floor(x), np.floor(y)
        u, v = x - i, y - j
        u, v = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)
        a, b = hashed(i, j, seed + o), hashed(i + 1, j, seed + o)
        c, d = hashed(i, j + 1, seed + o), hashed(i + 1, j + 1, seed + o)
        total = total + amount * ((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v)
        size, amount = size + amount, amount * rough
        x, y = x * 2.03 + 17.1, y * 2.03 + 5.3
    return total / size


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grid(name, xs, ys, height, mat):
    """Ground over the given rows and columns. Rows may be wider apart far away."""
    x, y = np.meshgrid(xs, ys)
    p = np.stack([x, y, height(x, y)], -1).reshape(-1, 3)
    i = np.arange(x.size).reshape(x.shape)
    q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    return add(name, mesh(name, p, q, [mat], True))


def fan(name, near, far, rows, columns, wide, height, mat):
    """Ground in front of the camera at (0, 0): as fine everywhere in the picture."""
    y = np.geomspace(near, far, rows)[:, None]
    x = np.linspace(-wide, wide, columns)[None] * (y + 2)
    y = np.repeat(y, columns, 1)
    p = np.stack([x, y, height(x, y)], -1).reshape(-1, 3)
    i = np.arange(x.size).reshape(x.shape)
    q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    return add(name, mesh(name, p, q, [mat], True))


# ---- many copies -------------------------------------------------------------------------------------------------

def scatter(name, models, at, turn, size, rng, lean=.05):
    """Copies of the meshes 'models' at the points 'at' (n, 3), chosen at random."""
    n = len(at)
    if not n:
        return None
    group = bpy.data.collections.new(name + "_models")
    for i, m in enumerate(models):
        group.objects.link(bpy.data.objects.new("%s_%02d" % (name, i), m))
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.vertices.foreach_set("co", np.asarray(at, np.float32).ravel())
    turns = np.stack([rng.normal(0, lean, n), rng.normal(0, lean, n), turn], 1).astype(np.float32)
    me.attributes.new("turn", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", turns.ravel())
    me.attributes.new("size", "FLOAT", "POINT").data.foreach_set("value", np.asarray(size, np.float32))
    me.attributes.new("which", "INT", "POINT").data.foreach_set("value", rng.integers(0, len(models), n).astype(np.int32))
    g = bpy.data.node_groups.new(name, "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    new, tie = g.nodes.new, g.links.new
    start, end, info, put = new("NodeGroupInput"), new("NodeGroupOutput"), new("GeometryNodeCollectionInfo"), new("GeometryNodeInstanceOnPoints")
    info.inputs["Collection"].default_value = group
    info.inputs["Separate Children"].default_value = info.inputs["Reset Children"].default_value = True
    put.inputs["Pick Instance"].default_value = True
    tie(start.outputs[0], put.inputs["Points"])
    tie(info.outputs[0], put.inputs["Instance"])
    for key, kind, socket in (("turn", "FLOAT_VECTOR", "Rotation"), ("size", "FLOAT", "Scale"), ("which", "INT", "Instance Index")):
        a = new("GeometryNodeInputNamedAttribute")
        a.data_type = kind
        a.inputs["Name"].default_value = key
        out = next(o for o in a.outputs if o.enabled and o.name == "Attribute")
        if key == "turn":
            r = new("FunctionNodeEulerToRotation")
            tie(out, r.inputs[0])
            out = r.outputs[0]
        tie(out, put.inputs[socket])
    tie(put.outputs[0], end.inputs[0])
    o = add(name, me)
    o.modifiers.new("scatter", "NODES").node_group = g
    print("scatter", name, n, flush=True)
    return o


# ---- pieces ------------------------------------------------------------------------------------------------------

def tubes(lines, sides=5):
    """lines: (points (k, 3), radii (k)). One mesh of round branches."""
    ps, qs, base = [], [], 0
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    for p, r in lines:
        d = np.gradient(p, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        ref = np.where(np.abs(d[:, 2:3]) > .9, [[1., 0, 0]], [[0, 0, 1.]])
        u = np.cross(d, ref)
        u /= np.linalg.norm(u, axis=1, keepdims=True)
        v = np.cross(d, u)
        ring = p[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * u[:, None] + np.sin(a)[None, :, None] * v[:, None])
        k = len(p)
        i = base + np.arange(k * sides).reshape(k, sides)
        j = np.roll(i, -1, 1)
        qs.append(np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4))
        ps.append(ring.reshape(-1, 3))
        base += k * sides
    return np.concatenate(ps), np.concatenate(qs)


def leaves(at, size, rng, hang=.4):
    """A small folded leaf (two quads would be too heavy: one bent rhomb) at each point."""
    n = len(at)
    d = rng.normal(size=(n, 3))
    d[:, 2] = d[:, 2] * .6 - hang
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    s = np.cross(d, rng.normal(size=(n, 3)))
    s /= np.linalg.norm(s, axis=1, keepdims=True) + 1e-9
    k = (size * rng.uniform(.7, 1.25, n))[:, None]
    p = np.stack([at, at + d * k * .45 + s * k * .36, at + d * k, at + d * k * .45 - s * k * .36], 1).reshape(-1, 3)
    return p, np.arange(4 * n).reshape(n, 4)


def leaf_material(name, colours, through=.45, by_plant=.5):
    """colours: (place, colour) list. Each leaf gets its own, and whole plants differ a little."""
    m, n = material(name)
    leaf = n("NewGeometry").outputs["Random Per Island"]
    plant = n("ObjectInfo").outputs["Random"]
    pick = n.math("ADD", n.math("MULTIPLY", leaf, 1 - by_plant), n.math("MULTIPLY", plant, by_plant))
    c = n.ramp(pick, *colours)
    shade = n("BsdfPrincipled", Base_Color=c, Roughness=.55, Specular_IOR_Level=.3)
    n("OutputMaterial", n("MixShader", through, shade, n("BsdfTranslucent", n("HueSaturation", Saturation=1.12, Value=1.15, Color=c))))
    return m


def birch_bark():
    m, n = material("birch_bark")
    p = n("TexCoord").outputs["Object"]
    lines = n("TexNoise", n("Mapping", p, Scale=(5, 5, 60)), Scale=1.5, Detail=4.)
    patch = n("TexNoise", n("Mapping", p, Scale=(3, 3, 2.2)), Scale=2., Detail=6.)
    dark = n.math("MAXIMUM", n.ramp(lines, (.60, 0.), (.66, 1.)), n.ramp(patch, (.56, 0.), (.64, 1.)))
    low = n("MapRange", n("SeparateXYZ", p).outputs["Z"], 0., .8, .75, 0.)
    dark = n.math("MAXIMUM", dark, n.math("MULTIPLY", low, n.ramp(patch, (.4, 0.), (.55, 1.))), clamp=True)
    c = n.mix(dark, (.62, .58, .52), (.035, .03, .027))
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=c, Roughness=.75))
    return m


def twig_material():
    return bpy.data.materials.get("twig") or plain_twig()


def plain_twig():
    m, n = material("twig")
    n("OutputMaterial", n("BsdfPrincipled", Base_Color=(.055, .034, .026, 1), Roughness=.8))
    return m


def birch(seed, height, leaf_mat, stems=1, leaf=.05, count=26000, crooked=.10, wide=.30, bare=.25):
    """A mountain birch (several crooked stems) or a tall birch (one stem). Returns a mesh."""
    rng = np.random.default_rng(seed)
    thick, thin, where = [], [], []

    def grow(p, d, length, r, level, bend, droop):
        k = max(5, int(length / .12) if level < 2 else 6)
        pts = [p]
        for _ in range(k - 1):
            d = d + rng.normal(0, bend, 3) + np.array([0, 0, droop])
            d = d / np.linalg.norm(d)
            pts.append(pts[-1] + d * length / (k - 1))
        pts = np.array(pts)
        rr = r * np.linspace(1, .18 if level else .12, k)
        (thick if r > .012 else thin).append((pts, rr))
        return pts, rr

    for s in range(stems):
        a = rng.uniform(0, 6.28)
        out = 0. if stems == 1 else rng.uniform(.18, .50)
        d = np.array([math.cos(a) * out, math.sin(a) * out, 1.])
        h = height * (1. if s == 0 else rng.uniform(.6, .95))
        root = np.array([math.cos(a), math.sin(a), 0]) * (0 if stems == 1 else rng.uniform(.03, .16)) + np.array([0, 0, -.1])
        trunk, tr = grow(root, d / np.linalg.norm(d), h, .0125 * h, 0, crooked, .03)
        boughs = int(h * 7.5) + 6
        for b in range(boughs):
            f = bare + (1 - bare) * ((b + rng.random()) / boughs) ** .9
            i = min(len(trunk) - 1, int(f * (len(trunk) - 1)))
            g = (f - bare) / (1 - bare)
            shape = (.25 + 1.1 * g) if g < .35 else 1.03 * (1 - g) ** .62 * 0.86 + .10
            length = h * wide * shape * rng.uniform(.7, 1.2) + .12
            a = b * 2.4 + rng.uniform(-.5, .5)
            d = np.array([math.cos(a), math.sin(a), rng.uniform(.35, 1.1)])
            pts, r = grow(trunk[i], d / np.linalg.norm(d), length, max(.003, tr[i] * .42), 1, crooked * 1.3, -.02)
            for t in range(int(length * 9) + 3):
                j = int(rng.uniform(.18, 1) * (len(pts) - 1))
                d2 = pts[min(j + 1, len(pts) - 1)] - pts[max(j - 1, 0)]
                d2 = d2 / np.linalg.norm(d2) + rng.normal(0, .65, 3)
                tw, _ = grow(pts[j], d2 / np.linalg.norm(d2), rng.uniform(.18, .5) * (.5 + .12 * h), .0028, 2, .12, -.09)
                where.append(tw)
    tw = np.stack(where)
    which, along = rng.integers(0, len(tw), count), rng.uniform(.15, 1, count) ** .8 * (tw.shape[1] - 1)
    i = np.minimum(along.astype(int), tw.shape[1] - 2)
    at = tw[which, i] + (tw[which, i + 1] - tw[which, i]) * (along - i)[:, None] + rng.normal(0, leaf * .45, (count, 3))
    parts = [tubes(thick, 7), tubes(thin, 3), leaves(at, leaf, rng)]
    return join("birch", parts, [bpy.data.materials.get("birch_bark") or birch_bark(), twig_material(), leaf_mat])


def join(name, parts, mats):
    ps, qs, ms, base = [], [], [], 0
    for i, (p, q) in enumerate(parts):
        ps.append(p)
        qs.append(q + base)
        ms.append(np.full(len(q), i))
        base += len(p)
    return mesh(name, np.concatenate(ps), np.concatenate(qs), mats, False, np.concatenate(ms))


def shrub(seed, leaf_mat, high=.28, wide=.30, stems=26, leaf=.020, count=1500):
    """Dwarf birch or bilberry: a low, dense clump."""
    rng = np.random.default_rng(seed)
    lines = []
    for _ in range(stems):
        a, o = rng.uniform(0, 6.28), rng.uniform(.1, 1)
        k = np.linspace(0, 1, 6)[:, None]
        tip = np.array([math.cos(a) * wide * o, math.sin(a) * wide * o, high * rng.uniform(.6, 1.1) * (1 - .35 * o * o)])
        p = np.array([[math.cos(a) * .05, math.sin(a) * .05, -.03]]) + tip * (k ** np.array([[1.0, 1.0, .75]])) + rng.normal(0, .012, (6, 3))
        lines.append((p, np.linspace(.0030, .0010, 6)))
    lp = np.stack([p for p, _ in lines])
    w, t = rng.integers(0, stems, count), rng.uniform(.25, 1, count) * 4.99
    i = t.astype(int)
    at = lp[w, i] + (lp[w, i + 1] - lp[w, i]) * (t - i)[:, None] + rng.normal(0, .032, (count, 3))
    return join("shrub", [tubes(lines, 3), leaves(at, leaf, rng, -.3)], [twig_material(), leaf_mat])


def sedge(seed, mat, high=.55, wide=.10, blades=70, thick=.0032):
    """A tuft of sedge or grass: thin bent blades."""
    rng = np.random.default_rng(seed)
    n, k = blades, 6
    a, t = rng.uniform(0, 6.28, n), np.linspace(0, 1, k)[None]
    h, bend = high * rng.uniform(.55, 1.1, n), rng.uniform(.05, .55, n) ** 1.3
    r0 = wide * np.sqrt(rng.random(n))
    b = rng.uniform(0, 6.28, n)
    out = bend[:, None] * h[:, None] * t ** 2.2
    x = (r0 * np.cos(b))[:, None] + np.cos(a)[:, None] * out
    y = (r0 * np.sin(b))[:, None] + np.sin(a)[:, None] * out
    z = h[:, None] * (t - .35 * bend[:, None] * t ** 3)
    c = np.stack([x, y, z], -1)
    f = rng.uniform(0, 6.28, n)
    s = np.stack([np.cos(f), np.sin(f), 0 * f], -1)[:, None] * (thick * (1 - t ** 2 * .92))[..., None]
    p = np.stack([c - s, c + s], 2).reshape(-1, 3)
    i = np.arange(n * k * 2).reshape(n, k, 2)
    q = np.stack([i[:, :-1, 0], i[:, :-1, 1], i[:, 1:, 1], i[:, 1:, 0]], -1).reshape(-1, 4)
    return mesh("sedge", p, q, [mat])


# ---- spruce ------------------------------------------------------------------------------------------------------

def read(me):
    p = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", p)
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    l = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", l)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    return p.reshape(-1, 3), t.reshape(-1, 3), uv.reshape(-1, 2)[l]


def spruce_twigs(shade=(.55, .62, .50)):
    """Twigs of the Poly Haven fir, darker and less blue green than the original."""
    objects = load("fir_sapling_medium", lambda n: "twigs_" in n and "tip" not in n and "LOD1" in n)
    m = objects[0].data.materials[0]
    for t in [t for t in m.node_tree.nodes if t.type == "TEX_IMAGE" and "diff" in t.image.filepath.lower()]:
        n = Nodes(m.node_tree, False)
        targets = [k.to_socket for k in t.outputs["Color"].links]
        c = n.mix(1, t, n.mix(n("ObjectInfo").outputs["Random"], tuple(v * .75 for v in shade), tuple(v * 1.2 for v in shade)), "MULTIPLY")
        for k in targets:
            n.tree.links.new(c.outputs[0], k)
    return [read(o.data) for o in objects], m


def spruce(seed, height, twigs, width=.105, detail=1.):
    """A narrow northern spruce: short branches that hang, dense to the ground."""
    parts, needle = twigs
    rng = np.random.default_rng(seed)
    pieces = []
    whorls = int(height / .14)
    for w in range(whorls):
        f = (w + rng.random()) / whorls
        z = height * (.03 + .96 * f)
        reach = height * width * ((1 - f) ** .80 * .95 + .035) * rng.uniform(.72, 1.18)
        if f < .10:
            reach *= .6 + 4 * f
        for b in range(max(4, int((6 + 4 * (1 - f)) * detail))):
            a, r = rng.uniform(0, 6.28), reach * rng.uniform(.7, 1.15)
            tilt = .55 * f ** 2 - .42 * (1 - f) + rng.normal(0, .10)  # top branches rise, low ones hang
            n = max(1, int(round(r / .42)))
            for i in range(n):
                k = rng.integers(len(parts))
                size = min(.42, .20 + r * .26) * rng.uniform(.8, 1.2)
                at = r * i / n * .92
                turn = a + (rng.normal(0, .35) if i else 0)
                m = (Matrix.Translation((math.cos(a) * at, math.sin(a) * at, z + math.sin(tilt) * at - .12 * at * at / max(r, .3))) @
                     Matrix.Rotation(turn - math.pi / 2, 4, "Z") @ Matrix.Rotation(tilt + rng.normal(0, .12), 4, "X") @
                     Matrix.Rotation(rng.normal(0, .35), 4, "Y") @ Matrix.Scale(size, 4))
                pieces.append((k, np.array(m)))
    ps, ts, us, base = [], [], [], 0
    for k, m in pieces:
        p, t, uv = parts[k]
        ps.append(p @ m[:3, :3].T + m[:3, 3])
        ts.append(t + base)
        us.append(uv.reshape(-1, 2))
        base += len(p)
    z = np.linspace(-.3, height, 14)
    tp, tq = tubes([(np.stack([0 * z, 0 * z, z], 1), .011 * height * (1 - np.clip(z / height, 0, 1)) + .008)], 8)
    tri = np.concatenate([tq[:, [0, 1, 2]], tq[:, [0, 2, 3]]])
    p, t = np.concatenate(ps + [tp]), np.concatenate(ts + [tri + base])
    me = mesh("spruce", p, t, [needle, twig_material()], False, np.r_[np.zeros(len(t) - len(tri)), np.ones(len(tri))])
    uv = np.concatenate(us + [np.zeros((len(tri) * 3, 2), np.float32)]).astype(np.float32)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
    return me
