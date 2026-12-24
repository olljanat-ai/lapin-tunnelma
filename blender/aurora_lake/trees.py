"""Different snowy spruces from the one bought model. Each is saved in cache/trees/ and scene.py makes copies of them.

./tools/win/blender.ps1 blender/aurora_lake/trees.py build T1 T2      build some trees (no names: all of them)
./tools/win/blender.ps1 blender/aurora_lake/trees.py lineup 01        picture of all built trees, review/trees_01.png

Whole branches are lowered, shortened, turned, copied or removed as stiff pieces, so needles are never stretched.
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree

here = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.join(here, "assets", "spruce_tall", "Spruce_winter_(22.8m).blend")
SNOW = os.path.join(here, "assets", "Snow", "Snow.blend")
CACHE = os.path.join(here, "cache", "trees")
TOP = 22.5

# snow: 'new' is grown here (variant M), 'own' is the bought snow (variant L), both with the material of Snow.blend.
# droop: degrees that branches are lowered. length: branch length. gone: share of branches removed.
# sparse: a side (degrees) where most branches are missing. cut: broken top at this height. thin: few branches above.
# skirt: new low branches. bend: metres that the top leans or curves. part: only the top part, for young trees.
TREES = {
    "T1": dict(seed=1, snow="new", droop=(16, 34), length=(.62, .85), gone=.10, skirt=16, bend=(.5, -.2, .25)),
    "T2": dict(seed=2, snow="new", droop=(20, 38), length=(.60, .80), gone=.16, skirt=14, bend=(-.4, .2, -.3), cut=18.6),
    "T3": dict(seed=3, snow="own", droop=(10, 26), length=(.62, .90), gone=.18, skirt=12, bend=(.2, .3, .15), sparse=200),
    "T4": dict(seed=4, snow="new", droop=(14, 30), length=(.68, .95), gone=.14, skirt=18, bend=(-.2, -.3, .35), thin=18.0),
    "T5": dict(seed=5, snow="new", droop=(24, 42), length=(.60, .82), gone=.12, skirt=16, bend=(.7, .1, -.2), sparse=40,
               radius=.052),
    "T6": dict(seed=6, snow="own", droop=(18, 34), length=(.58, .78), gone=.10, skirt=16, bend=(-.5, 0, .2)),
    "Y1": dict(seed=7, snow="new", droop=(10, 26), length=(.75, 1), gone=.08, skirt=0, bend=(.15, 0, .05), part=7.0),
    "Y2": dict(seed=8, snow="new", droop=(18, 36), length=(.7, 1), gone=.10, skirt=0, bend=(-.25, .1, .1), part=4.8,
               radius=.05),
}


def nodes_of(name):
    group = bpy.data.node_groups.new(name, "GeometryNodeTree")
    group.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    return group, group.nodes, group.links.new


def run(group, mesh):
    """Result of a node group on a mesh, as a new mesh."""
    o = bpy.data.objects.new("work", mesh)
    bpy.context.scene.collection.objects.link(o)
    o.modifiers.new("work", "NODES").node_group = group
    result = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    return result


def get(items, name, kind, width=1):
    a = np.empty(len(items) * width, kind)
    items.foreach_get(name, a)
    return a.reshape(-1, width) if width > 1 else a


def load(snowy):
    """The model as arrays, in metres: points, polygons, texture places, and the piece that each point belongs to."""
    with bpy.data.libraries.load(TREE, link=False) as (_, dst):
        dst.objects = ["Spruce_winter_(22.5m)" if snowy else "Spruce_(22.5m)"]
    o = dst.objects[0]
    group, nodes, link = nodes_of("islands")
    store = nodes.new("GeometryNodeStoreNamedAttribute")
    store.data_type, store.domain = "INT", "POINT"
    store.inputs["Name"].default_value = "island"
    link(nodes.new("NodeGroupInput").outputs[0], store.inputs["Geometry"])
    link(nodes.new("GeometryNodeInputMeshIsland").outputs["Island Index"],
         next(s for s in store.inputs if s.enabled and s.name == "Value"))
    link(store.outputs[0], nodes.new("NodeGroupOutput").inputs[0])
    me = run(group, o.data)
    data = dict(materials=list(o.data.materials))
    data["co"] = get(me.vertices, "co", np.float32, 3) @ np.array(o.matrix_basis.to_3x3(), np.float32).T
    data["island"] = get(me.attributes["island"].data, "value", np.int32)
    data["corner"] = get(me.loops, "vertex_index", np.int32)
    data["size"] = get(me.polygons, "loop_total", np.int32)
    data["mat"] = np.minimum(get(me.polygons, "material_index", np.int32), len(data["materials"]) - 1)
    data["uv"] = get(me.uv_layers.active.data, "uv", np.float32, 2)
    data["uvname"] = me.uv_layers.active.name
    print("texture layers", [u.name for u in me.uv_layers], "active", data["uvname"])
    bpy.data.meshes.remove(me)
    return data


def branches(d):
    """Finds the main branches and says for each point which one it belongs to (-1: trunk)."""
    co, isl = d["co"], d["island"]
    count = isl.max() + 1
    start = np.r_[0, np.cumsum(d["size"])[:-1]]
    mat = np.zeros(count, np.int32)
    mat[isl[d["corner"][start]]] = d["mat"]
    r = np.hypot(co[:, 0], co[:, 1])
    r0, r1 = np.full(count, 1e9, np.float32), np.zeros(count, np.float32)
    np.minimum.at(r0, isl, r)
    np.maximum.at(r1, isl, r)
    z0, z1 = np.full(count, 1e9, np.float32), np.zeros(count, np.float32)
    np.minimum.at(z0, isl, co[:, 2])
    np.maximum.at(z1, isl, co[:, 2])
    bark = np.isin(mat, [i for i, m in enumerate(d["materials"]) if "Bark" in m.name])
    trunk = z1 - z0 > 6
    main = bark & ~trunk & (r0 < .3) & (r1 - r0 > .4)
    ids = np.full(count, -1)
    ids[main] = np.arange(main.sum())
    points = np.flatnonzero(main[isl])
    tree = kdtree.KDTree(len(points))
    for i, p in enumerate(points):
        tree.insert(co[p], i)
    tree.balance()
    number = np.bincount(isl, minlength=count)
    middle = np.stack([np.bincount(isl, co[:, k], count) / number for k in range(3)], 1)
    owner = np.full(count, -1)
    owner_of_point = ids[isl[points]]
    for i in np.flatnonzero(~trunk):
        if ids[i] >= 0:
            owner[i] = ids[i]
        else:
            _, near, far = tree.find(middle[i])
            owner[i] = owner_of_point[near] if far < .5 or number[i] > 400 else -2  # -2: loose bit, left out
    # Where each branch leaves the trunk, and its direction.
    total = main.sum()
    base, way = np.zeros((total, 3), np.float32), np.zeros(total, np.float32)
    for b in range(total):
        p = co[points[owner_of_point == b]]
        rr = np.hypot(p[:, 0], p[:, 1])
        base[b] = p[rr.argmin()]
        way[b] = math.atan2(p[rr.argmax(), 1], p[rr.argmax(), 0])
    return owner[isl], base, way


def move(p, base, way, droop, turn, length, drop=0):
    """One branch as a stiff piece: made shorter, lowered around its root, and turned around the trunk."""
    q = Matrix.Translation((0, 0, base[2] - drop)) @ Matrix.Rotation(turn, 4, "Z") @ \
        Matrix.Rotation(droop, 4, Vector((-math.sin(way), math.cos(way), 0))) @ Matrix.Scale(length, 4) @ \
        Matrix.Translation((0, 0, -base[2]))
    m = np.array(q, np.float32)
    return p @ m[:3, :3].T + m[:3, 3]


def shape(d, owner, base, way, s):
    """Points and polygons of one changed tree, without new snow."""
    rng = np.random.default_rng(s["seed"])
    co = d["co"].copy()
    total = len(base)
    order = np.argsort(owner, kind="stable")
    edges = np.searchsorted(owner[order], np.arange(total + 1))
    lost = rng.random(total) < s["gone"]
    if "sparse" in s:
        side = np.abs((np.degrees(way) - s["sparse"] + 180) % 360 - 180) < 65
        lost |= side & (rng.random(total) < .6)
    if "thin" in s:
        lost |= (base[:, 2] > s["thin"]) & (rng.random(total) < .6)
    if "cut" in s:
        lost |= base[:, 2] > s["cut"] - .15
    floor = TOP - s["part"] if "part" in s else 0
    lost |= base[:, 2] < floor + .1
    slow = np.interp(np.arange(0, 24), np.arange(0, 24, 3), rng.uniform(.82, 1.1, 8))  # uneven outline
    copies = []
    for b in range(total):
        p = order[edges[b]:edges[b + 1]]
        high = min(base[b, 2] / TOP, 1)
        droop = math.radians(rng.uniform(*s["droop"]) * (.55 + .75 * high))
        length = rng.uniform(*s["length"]) * slow[int(base[b, 2])]
        if rng.random() < .07:
            length *= .6
        turn = rng.uniform(-.35, .35)
        co[p] = move(d["co"][p], base[b], way[b], droop, turn, length)
    low = np.flatnonzero((base[:, 2] < 8) & (np.bincount(owner[owner >= 0], minlength=total) > 4000))
    for k in range(s["skirt"]):
        b = rng.choice(low)
        p = order[edges[b]:edges[b + 1]]
        to = .7 + 3.0 * (k + rng.random()) / s["skirt"]
        copies.append((p, move(d["co"][p], base[b], way[b], math.radians(rng.uniform(4, 16)), k * 2.4 + rng.uniform(-.4, .4),
                               rng.uniform(*s["length"]) * .82, base[b, 2] - to)))
    dead = lost[np.maximum(owner, 0)] & (owner >= 0) | (owner == -2)
    if "cut" in s:
        dead |= (owner < 0) & (co[:, 2] > s["cut"] + .25 * np.sin(np.arctan2(co[:, 1], co[:, 0]) * 3))
    if floor:
        dead |= (owner < 0) & (co[:, 2] < floor)
    # Keep polygons with no dead point; add the copied branches.
    start = np.r_[0, np.cumsum(d["size"])[:-1]]
    keep = np.logical_and.reduceat(~dead[d["corner"]], start)
    parts = [(co, keep, None)]
    first = d["corner"][start]
    for p, places in copies:
        mine = np.zeros(len(co), bool)
        mine[p] = True
        whole = np.empty_like(co)
        whole[p] = places
        parts.append((whole, mine[first], p))
    out = dict(co=[], corner=[], size=[], mat=[], uv=[])
    offset = 0
    for places, polygons, _ in parts:
        corners = np.repeat(polygons, d["size"])
        used, new = np.unique(d["corner"][corners], return_inverse=True)
        out["co"].append(places[used])
        out["corner"].append(new.astype(np.int32) + offset)
        out["size"].append(d["size"][polygons])
        out["mat"].append(d["mat"][polygons])
        out["uv"].append(d["uv"][corners])
        offset += len(used)
    out = {k: np.concatenate(v) for k, v in out.items()}
    co = out["co"]
    co[:, 2] -= floor
    t = co[:, 2] / (TOP - floor)
    bx, by, wave = s["bend"]
    co[:, 0] += bx * t ** 2 + wave * np.sin(t * 5) * t
    co[:, 1] += by * t ** 2 + wave * .6 * np.sin(t * 4 + 1) * t
    return out


def to_mesh(name, a, d):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(a["co"]))
    me.vertices.foreach_set("co", a["co"].ravel())
    me.loops.add(len(a["corner"]))
    me.loops.foreach_set("vertex_index", a["corner"])
    me.polygons.add(len(a["size"]))
    me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(a["size"])[:-1]].astype(np.int32))
    for m in d["materials"]:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", a["mat"])
    me.uv_layers.new(name=d["uvname"]).data.foreach_set("uv", a["uv"].ravel())
    me.update(calc_edges=True)
    me.shade_smooth()
    return me


def grow_snow(tree, s):
    """Variant M: snow where the branches have open air above, with rougher edges than in the test pictures."""
    radius = s.get("radius", .042)
    group, nodes, link = nodes_of("grow")

    def new(kind, **values):
        n = nodes.new(kind)
        for name, value in values.items():
            n.inputs[name.replace("_", " ")].default_value = value
        return n

    def maths(operation, a, b):
        n = nodes.new("ShaderNodeMath")
        n.operation = operation
        for socket, value in zip(n.inputs, (a, b)):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                link(value, socket)
        return n.outputs[0]

    mesh = nodes.new("NodeGroupInput").outputs[0]
    place = new("GeometryNodeInputPosition").outputs[0]

    def noise(scale, detail=2.0):
        n = new("ShaderNodeTexNoise", Scale=scale, Detail=detail)
        moved = nodes.new("ShaderNodeVectorMath")
        link(place, moved.inputs[0])
        moved.inputs[1].default_value = (s["seed"] * 7.3, 0, 0)
        link(moved.outputs[0], n.inputs["Vector"])
        return n.outputs[0]

    split = new("ShaderNodeSeparateXYZ")
    link(place, split.inputs[0])
    points = new("GeometryNodeDistributePointsOnFaces", Density=2600.0, Seed=s["seed"])
    link(mesh, points.inputs["Mesh"])
    trunk = nodes.new("GeometryNodeMaterialSelection")
    trunk.inputs[0].default_value = next(m for m in tree.materials if "Bark_02" in m.name)
    link(maths("SUBTRACT", 1.0, trunk.outputs[0]), points.inputs["Selection"])
    up = nodes.new("ShaderNodeVectorMath")
    link(place, up.inputs[0])
    up.inputs[1].default_value = (0, 0, .04)
    ray = new("GeometryNodeRaycast", Ray_Direction=(0, 0, 1), Ray_Length=1.6)
    link(mesh, ray.inputs["Target Geometry"])
    link(up.outputs[0], ray.inputs["Source Position"])
    drop = new("GeometryNodeDeleteGeometry")
    link(points.outputs["Points"], drop.inputs["Geometry"])
    link(maths("MAXIMUM", ray.outputs["Is Hit"], maths("GREATER_THAN", noise(2.2), .60)), drop.inputs["Selection"])
    lift = new("GeometryNodeSetPosition", Offset=(0, 0, radius * .35))
    link(drop.outputs[0], lift.inputs["Geometry"])
    volume = new("GeometryNodePointsToVolume")
    if hasattr(volume, "resolution_mode"):
        volume.resolution_mode = "VOXEL_SIZE"
    else:
        volume.inputs["Resolution Mode"].default_value = "Size"
    volume.inputs["Voxel Size"].default_value = .021
    link(lift.outputs[0], volume.inputs["Points"])
    size = maths("ADD", maths("MULTIPLY", noise(5.0), .9), maths("MULTIPLY", noise(26.0), .9))
    link(maths("MULTIPLY", size, radius), volume.inputs["Radius"])
    skin = new("GeometryNodeVolumeToMesh", Threshold=.1, Adaptivity=.15)
    link(volume.outputs[0], skin.inputs["Volume"])
    count = nodes.new("GeometryNodeAccumulateField")
    count.data_type, count.domain = "INT", "POINT"
    next(x for x in count.inputs if x.enabled and x.name == "Value").default_value = 1
    link(new("GeometryNodeInputMeshIsland").outputs["Island Index"],
         next(x for x in count.inputs if x.name.startswith("Group")))
    loose = new("GeometryNodeDeleteGeometry")
    link(skin.outputs[0], loose.inputs["Geometry"])
    link(maths("LESS_THAN", next(x for x in count.outputs if x.enabled and x.name == "Total"), 150),
         loose.inputs["Selection"])
    blur = nodes.new("GeometryNodeBlurAttribute")
    blur.data_type = "FLOAT_VECTOR"
    link(place, next(x for x in blur.inputs if x.enabled and x.name == "Value"))
    blur.inputs["Iterations"].default_value = 2
    settle = new("GeometryNodeSetPosition")
    link(loose.outputs[0], settle.inputs["Geometry"])
    link(next(x for x in blur.outputs if x.enabled), settle.inputs["Position"])
    # Small lumps, so that edges are not round like wax.
    lumps = nodes.new("ShaderNodeVectorMath")
    lumps.operation = "SCALE"
    link(new("GeometryNodeInputNormal").outputs[0], lumps.inputs[0])
    link(maths("MULTIPLY", maths("SUBTRACT", noise(22.0, 4.0), .5), .045), lumps.inputs["Scale"])
    rough = new("GeometryNodeSetPosition")
    link(settle.outputs[0], rough.inputs["Geometry"])
    link(lumps.outputs[0], rough.inputs["Offset"])
    smooth = new("GeometryNodeSetShadeSmooth")
    link(rough.outputs[0], smooth.inputs[0])
    link(smooth.outputs[0], nodes.new("NodeGroupOutput").inputs[0])
    return run(group, tree)


def build(names):
    os.makedirs(CACHE, exist_ok=True)
    with bpy.data.libraries.load(SNOW, link=False) as (_, dst):
        dst.materials = ["Snow"]
    white = dst.materials[0]
    white.name = "SnowWhite"
    loaded = {}
    for name in names:
        s = TREES[name]
        begin = time.time()
        own = s["snow"] == "own"
        if own not in loaded:
            d = load(own)
            loaded[own] = (d, *branches(d))
            print(f"{len(loaded[own][2])} branches found, {time.time() - begin:.0f} s")
        d, owner, base, way = loaded[own]
        tree = to_mesh(name, shape(d, owner, base, way, s), d)
        objects = [bpy.data.objects.new(name, tree)]
        if own:
            for i, m in enumerate(tree.materials):
                if m.name.startswith("Snow_"):
                    tree.materials[i] = white
        else:
            snow = grow_snow(tree, s)
            snow.materials.clear()
            snow.materials.append(white)
            objects.append(bpy.data.objects.new(name + "_snow", snow))
        for o in objects:
            o.data.calc_loop_triangles()
        print(f"TREE {name}: triangles", [len(o.data.loop_triangles) for o in objects],
              "size", [round(v, 1) for v in Vector(objects[0].bound_box[6]) - Vector(objects[0].bound_box[0])],
              f"{time.time() - begin:.0f} s")
        bpy.data.libraries.write(os.path.join(CACHE, name + ".blend"), set(objects), path_remap="ABSOLUTE", compress=False)


def lineup(number):
    out = os.path.join(here, "review", f"trees_{number}.png")
    if os.path.exists(out):
        raise SystemExit("ERROR: that picture exists already, choose a new number")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    scene = bpy.context.scene
    x = 0
    for name in TREES:
        path = os.path.join(CACHE, name + ".blend")
        if os.path.exists(path):
            with bpy.data.libraries.load(path, link=False) as (src, dst):
                dst.objects = src.objects
            for o in dst.objects:
                o.location.x = x
                scene.collection.objects.link(o)
            x += 6.5
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type, camera.data.ortho_scale = "ORTHO", x + 1
    camera.location, camera.rotation_euler = (x / 2 - 3.25, -100, 11.6), (math.pi / 2, 0, 0)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle = 1.5, .35
    sun.rotation_euler = (math.radians(45), 0, math.radians(-35))
    for o in (camera, sun):
        scene.collection.objects.link(o)
    scene.camera = camera
    scene.world = bpy.data.worlds.new("grey")
    next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (.4, .42, .45, 1)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 24
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 2000, int(2000 * 24 / (x + 1))
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    if args[0] == "build":
        build(args[1:] or list(TREES))
    else:
        lineup(args[1])
