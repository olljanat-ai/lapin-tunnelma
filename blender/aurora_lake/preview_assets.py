"""Stage 0: numbers and plain pictures of the downloaded assets. The originals are only read.

./tools/win/blender.ps1 blender/aurora_lake/preview_assets.py info     numbers and materials, no rendering
./tools/win/blender.ps1 blender/aurora_lake/preview_assets.py tree     or: tree_close, cabin, ice
"""
import math
import os
import re
import sys
import time

import bpy
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
assets = os.path.join(here, "assets")
folder = os.path.join(here, "out", "assets")
os.makedirs(folder, exist_ok=True)
part = sys.argv[sys.argv.index("--") + 1]
TREE = os.path.join(assets, "spruce_tall", "Spruce_winter_(22.8m).blend")
SNOWY, BARE = "Spruce_winter_(22.5m)", "Spruce_(22.5m)"

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.use_denoising = True
scene.view_settings.view_transform = "Standard"

peak = [0.0]


@bpy.app.handlers.persistent
def watch(text, *_):
    """Remember the highest memory use that Cycles reports in its status line."""
    for number, unit in re.findall(r"Mem:\s*([\d.]+)\s*([MG])", str(text)):
        peak[0] = max(peak[0], float(number) * (1024 if unit == "G" else 1))


bpy.app.handlers.render_stats.append(watch)


def world(kind):
    """'grey': soft even light. 'dark': bright background that gives no light, for a dark shape. 'night': dim blue."""
    w = bpy.data.worlds.new(kind)
    scene.world = w
    nodes, links = w.node_tree.nodes, w.node_tree.links
    nodes.clear()
    background = nodes.new("ShaderNodeBackground")
    output = nodes.new("ShaderNodeOutputWorld")
    links.new(background.outputs[0], output.inputs["Surface"])
    colour, strength = {"grey": ((0.55, 0.57, 0.6, 1), 1), "dark": ((0.55, 0.6, 0.65, 1), 1),
                        "night": ((0.03, 0.06, 0.07, 1), 1)}[kind]
    background.inputs["Color"].default_value = colour
    background.inputs["Strength"].default_value = strength
    if kind == "dark":
        path = nodes.new("ShaderNodeLightPath")
        links.new(path.outputs["Is Camera Ray"], background.inputs["Strength"])


def sun(energy, height=45):
    o = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    o.data.energy, o.data.angle = energy, math.radians(20)
    o.rotation_euler = (math.radians(90 - height), 0, math.radians(-35))
    scene.collection.objects.link(o)
    return o


def camera(at, to, ortho=None, lens=50):
    o = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    o.data.clip_end = 2000
    if ortho:
        o.data.type, o.data.ortho_scale = "ORTHO", ortho
    else:
        o.data.lens = lens
    scene.collection.objects.link(o)
    scene.camera = o


def render(name, width, height, samples):
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.cycles.samples = samples
    scene.render.filepath = os.path.join(folder, name + ".png")
    start = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"RENDER {name}: {time.time() - start:.0f} s, highest memory reported by Cycles {peak[0]:.0f} MB")


def load_tree(names):
    with bpy.data.libraries.load(TREE, link=False) as (src, dst):
        dst.objects = list(names)
    return dst.objects


def put(mesh, matrix):
    o = bpy.data.objects.new("copy", mesh)
    o.matrix_world = matrix
    scene.collection.objects.link(o)
    return o


def to_metres(o):
    """The mesh is in centimetres and the object's own scale is 0.01: keep its turn and scale, drop its place."""
    return o.matrix_basis.to_3x3().to_4x4()


def numbers(o):
    me = o.data
    me.calc_loop_triangles()
    print("MESH", o.name, "size", [round(v, 2) for v in o.dimensions], "scale", [round(v, 4) for v in o.scale],
          "vertices", len(me.vertices), "triangles", len(me.loop_triangles))
    count = [0] * max(len(me.materials), 1)
    index = [0] * len(me.polygons)
    me.polygons.foreach_get("material_index", index)
    for i in index:
        count[min(i, len(count) - 1)] += 1
    for i, m in enumerate(me.materials):
        if m is None:
            print("   empty material slot", i)
            continue
        kinds = [n.bl_idname for n in m.node_tree.nodes]
        lost = [n.name for n in m.node_tree.nodes if n.bl_idname == "NodeUndefined"
                or (n.type == "TEX_IMAGE" and (n.image is None or not n.image.has_data and n.image.size[0] == 0))]
        print("   ", m.name, "faces", count[i], "PROBLEMS" if lost else "ok", lost,
              sorted({k.replace("ShaderNode", "") for k in kinds}))


def info():
    print("Blender", bpy.app.version_string)
    for o in load_tree([SNOWY, BARE]):
        numbers(o)
    bpy.ops.import_scene.gltf(filepath=os.path.join(assets, "cabin", "GLB", "Mid",
                                                    "SM_Cabin_Assembled_Realistic_Mid.glb"))
    for o in bpy.context.selected_objects:
        if o.type == "MESH":
            numbers(o)
    total = 0
    for image in sorted(bpy.data.images, key=lambda i: i.name):
        if image.size[0]:
            size = image.size[0] * image.size[1] * (16 if image.is_float else 4) / 1e6
            total += size
            print("IMAGE", image.name, tuple(image.size), f"{size:.0f} MB in memory")
    print(f"IMAGES together {total:.0f} MB (the same file twice counts twice)")


def tree():
    o, = load_tree([SNOWY])
    fit = to_metres(o)
    for k in range(4):
        put(o.data, Matrix.Translation(((k - 1.5) * 9.5, 0, 0)) @ Matrix.Rotation(math.radians(90 * k), 4, "Z") @ fit)
    camera((0, -100, 11.4), (0, 0, 11.4), ortho=39)
    world("grey")
    light = sun(1.5)
    render("tree_grey", 1600, 960, 48)
    light.hide_render = True
    world("dark")
    render("tree_dark", 1600, 960, 32)


def tree_close():
    snowy, bare = load_tree([SNOWY, BARE])
    put(snowy.data, to_metres(snowy))
    put(bare.data, Matrix.Translation((9, 0, 0)) @ to_metres(bare))
    world("grey")
    sun(1.5)
    camera((4.5, -100, 11.4), (4.5, 0, 11.4), ortho=24)
    render("tree_snow_and_bare", 1000, 1000, 32)
    camera((-1.5, -12, 7), (-1.5, 0, 8), lens=70)
    render("tree_close", 1280, 960, 64)


def tree_close_bare():
    bare, = load_tree([BARE])
    put(bare.data, to_metres(bare))
    world("grey")
    sun(1.5)
    camera((-1.5, -12, 7), (-1.5, 0, 8), lens=70)
    render("tree_close_bare", 1280, 960, 64)


SNOWS = {  # colour, roughness, height, metres in one tile
    "02": ("snow_02/textures/snow_02_diff_4k.jpg", "snow_02/textures/snow_02_rough_4k.jpg",
           "snow_02/textures/snow_02_disp_4k.png", 1.2),
    "010a": ("snow_010a/Snow010A_2K-JPG_Color.jpg", "snow_010a/Snow010A_2K-JPG_Roughness.jpg",
             "snow_010a/Snow010A_2K-JPG_Displacement.jpg", 0.9),
}


def snow_material(kinds):
    """Snow from one texture, or from two mixed in soft patches. Projected from three sides, in world metres."""
    m = bpy.data.materials.new("snow_" + "_".join(kinds))
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    place = nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    results = []
    for kind in kinds:
        *files, tile = SNOWS[kind]
        scale = nodes.new("ShaderNodeVectorMath")
        scale.operation = "SCALE"
        scale.inputs["Scale"].default_value = 1 / tile
        links.new(place, scale.inputs[0])
        row = []
        for i, name in enumerate(files):
            n = nodes.new("ShaderNodeTexImage")
            n.image = bpy.data.images.load(os.path.join(assets, name))
            n.image.colorspace_settings.name = "sRGB" if i == 0 else "Non-Color"
            n.projection, n.projection_blend = "BOX", 0.3
            links.new(scale.outputs[0], n.inputs["Vector"])
            row.append(n.outputs["Color"])
        results.append(row)
    final = results[0]
    if len(results) == 2:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1.7
        links.new(place, noise.inputs["Vector"])
        soft = nodes.new("ShaderNodeMapRange")
        soft.inputs["From Min"].default_value, soft.inputs["From Max"].default_value = 0.42, 0.58
        links.new(noise.outputs[0], soft.inputs["Value"])
        final = []
        for a, b in zip(*results):
            mix = nodes.new("ShaderNodeMixRGB")
            links.new(soft.outputs[0], mix.inputs[0])
            links.new(a, mix.inputs[1])
            links.new(b, mix.inputs[2])
            final.append(mix.outputs[0])
    links.new(final[0], shader.inputs["Base Color"])
    links.new(final[1], shader.inputs["Roughness"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.02
    links.new(final[2], bump.inputs["Height"])
    links.new(bump.outputs[0], shader.inputs["Normal"])
    shader.inputs["Subsurface Weight"].default_value = 0.3
    shader.inputs["Subsurface Scale"].default_value = 0.02
    return m


def clean_snow():
    """Clean white snow. Both textures give only shape: large forms from snow_02, fine grain from Snow010A."""
    m = bpy.data.materials.new("snow_clean")
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    place = nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    before = None
    for kind, tile, depth in (("02", 1.6, 0.03), ("010a", 0.45, 0.008)):
        scale = nodes.new("ShaderNodeVectorMath")
        scale.operation = "SCALE"
        scale.inputs["Scale"].default_value = 1 / tile
        links.new(place, scale.inputs[0])
        n = nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(assets, SNOWS[kind][2]))
        n.image.colorspace_settings.name = "Non-Color"
        n.projection, n.projection_blend = "BOX", 0.3
        links.new(scale.outputs[0], n.inputs["Vector"])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.7
        bump.inputs["Distance"].default_value = depth
        links.new(n.outputs["Color"], bump.inputs["Height"])
        if before:
            links.new(before.outputs[0], bump.inputs["Normal"])
        before = bump
    links.new(before.outputs[0], shader.inputs["Normal"])
    shader.inputs["Base Color"].default_value = (0.84, 0.87, 0.91, 1)
    shader.inputs["Roughness"].default_value = 0.65
    shader.inputs["Subsurface Weight"].default_value = 0.3
    shader.inputs["Subsurface Scale"].default_value = 0.015
    return m


def soft_snow(tree_object, radius, cover, fine=False):
    """New snow on every part of the tree that has open air above it. cover: 0-1, how much of that is snowy.

    fine: closer points, more shelter from the branches above, a clear trunk and no small loose pieces.
    """
    group = bpy.data.node_groups.new("soft_snow", "GeometryNodeTree")
    group.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, link = group.nodes, group.links.new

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

    source = new("GeometryNodeObjectInfo", Object=tree_object)
    source.transform_space = "RELATIVE"
    mesh = source.outputs["Geometry"]
    place = new("GeometryNodeInputPosition").outputs[0]
    split = new("ShaderNodeSeparateXYZ")
    link(place, split.inputs[0])
    height = split.outputs["Z"]
    # Only the part of the tree that this camera sees.
    seen = maths("MULTIPLY", maths("GREATER_THAN", height, 4.5), maths("LESS_THAN", height, 11.5))
    if fine:
        x, y = split.outputs["X"], split.outputs["Y"]
        off_trunk = maths("GREATER_THAN", maths("ADD", maths("MULTIPLY", x, x), maths("MULTIPLY", y, y)), 0.05)
        in_view = maths("MULTIPLY", maths("LESS_THAN", x, 2.2), maths("LESS_THAN", y, 2.0))
        seen = maths("MULTIPLY", seen, maths("MULTIPLY", off_trunk, in_view))
    points = new("GeometryNodeDistributePointsOnFaces", Density=5000.0 if fine else 1200.0, Seed=4)
    link(mesh, points.inputs["Mesh"])
    link(seen, points.inputs["Selection"])
    up = new("ShaderNodeVectorMath")
    link(place, up.inputs[0])
    up.inputs[1].default_value = (0, 0, 0.04)
    ray = new("GeometryNodeRaycast", Ray_Direction=(0, 0, 1), Ray_Length=1.6 if fine else 0.8)
    link(mesh, ray.inputs["Target Geometry"])
    link(up.outputs[0], ray.inputs["Source Position"])
    noise = new("ShaderNodeTexNoise", Scale=2.2)
    link(place, noise.inputs["Vector"])
    empty = maths("GREATER_THAN", noise.outputs[0], 0.3 + 0.5 * cover)
    drop = new("GeometryNodeDeleteGeometry")
    link(points.outputs["Points"], drop.inputs["Geometry"])
    link(maths("MAXIMUM", ray.outputs["Is Hit"], empty), drop.inputs["Selection"])
    lift = new("GeometryNodeSetPosition", Offset=(0, 0, radius * 0.4))
    link(drop.outputs[0], lift.inputs["Geometry"])
    size = new("ShaderNodeTexNoise", Scale=5.0)
    link(place, size.inputs["Vector"])
    volume = new("GeometryNodePointsToVolume")
    voxel = radius * (0.42 if fine else 0.28)
    if hasattr(volume, "resolution_mode"):
        volume.resolution_mode = "VOXEL_SIZE"
    else:
        volume.inputs["Resolution Mode"].default_value = "Size"
    volume.inputs["Voxel Size"].default_value = voxel
    link(lift.outputs[0], volume.inputs["Points"])
    link(maths("MULTIPLY", maths("ADD", size.outputs[0], 0.5), radius), volume.inputs["Radius"])
    skin = new("GeometryNodeVolumeToMesh", Threshold=0.1)
    link(volume.outputs[0], skin.inputs["Volume"])
    blur = nodes.new("GeometryNodeBlurAttribute")
    blur.data_type = "FLOAT_VECTOR"
    link(place, next(s for s in blur.inputs if s.enabled and s.name == "Value"))
    blur.inputs["Iterations"].default_value = 5
    settle = new("GeometryNodeSetPosition")
    shape = skin.outputs[0]
    if fine:
        island = new("GeometryNodeInputMeshIsland")
        count = nodes.new("GeometryNodeAccumulateField")
        count.data_type, count.domain = "INT", "POINT"
        next(s for s in count.inputs if s.enabled and s.name == "Value").default_value = 1
        link(island.outputs["Island Index"], next(s for s in count.inputs if s.name.startswith("Group")))
        loose = new("GeometryNodeDeleteGeometry")
        link(shape, loose.inputs["Geometry"])
        total = next(s for s in count.outputs if s.enabled and s.name == "Total")
        link(maths("LESS_THAN", total, 900), loose.inputs["Selection"])
        shape = loose.outputs[0]
    link(shape, settle.inputs["Geometry"])
    link(next(s for s in blur.outputs if s.enabled), settle.inputs["Position"])
    smooth = new("GeometryNodeSetShadeSmooth")
    link(settle.outputs[0], smooth.inputs[0])
    link(smooth.outputs[0], nodes.new("NodeGroupOutput").inputs[0])

    maker = put(bpy.data.meshes.new("maker"), Matrix())
    maker.modifiers.new("snow", "NODES").node_group = group
    start = time.time()
    graph = bpy.context.evaluated_depsgraph_get()
    result = bpy.data.meshes.new_from_object(maker.evaluated_get(graph))
    bpy.data.objects.remove(maker)
    print(f"SNOW radius {radius}: {len(result.polygons)} faces, {time.time() - start:.0f} s")
    if not result.polygons:
        raise SystemExit("ERROR: the new snow is empty")
    return result


def snow_view():
    world("grey")
    sun(1.5)
    camera((-1.5, -12, 7), (-1.5, 0, 8), lens=70)


def snow_vendor():
    """A, B: the snow of the bought model with other textures."""
    o, = load_tree([SNOWY])
    put(o.data, to_metres(o))
    snow_view()
    slots = [i for i, m in enumerate(o.data.materials) if m.name.startswith("Snow_")]
    for letter, kinds in (("A", ["02"]), ("B", ["010a"])):
        m = snow_material(kinds)
        for i in slots:
            o.data.materials[i] = m
        render(f"tree_close_snow_{letter}", 1280, 960, 48)


def snow_new(radius, cover, looks):
    o, = load_tree([BARE])
    tree_object = put(o.data, to_metres(o))
    bpy.context.view_layer.update()
    mesh = soft_snow(tree_object, radius, cover)
    put(mesh, Matrix())
    snow_view()
    for letter, kinds in looks:
        mesh.materials.clear()
        mesh.materials.append(snow_material(kinds))
        render(f"tree_close_snow_{letter}", 1280, 960, 48)


def snow_light():
    """C, D: a thin new layer with gaps."""
    snow_new(0.045, 0.45, (("C", ["02"]), ("D", ["010a"])))


def snow_heavy():
    """E, F: a thick new layer; F mixes both textures."""
    snow_new(0.085, 0.8, (("E", ["02"]), ("F", ["02", "010a"])))


def snow_fine():
    """G, I: finer new snow on the bare tree, light and fuller."""
    o, = load_tree([BARE])
    tree_object = put(o.data, to_metres(o))
    bpy.context.view_layer.update()
    snow_view()
    m = clean_snow()
    for letter, radius, cover in (("G", 0.024, 0.4), ("I", 0.036, 0.65)):
        mesh = soft_snow(tree_object, radius, cover, fine=True)
        mesh.materials.append(m)
        layer = put(mesh, Matrix())
        render(f"tree_close_snow_{letter}", 1280, 960, 48)
        bpy.data.objects.remove(layer)


def snow_both():
    """H: the bought snow, cleaned, with some new soft snow on top."""
    snowy, bare = load_tree([SNOWY, BARE])
    source = put(bare.data, to_metres(bare))
    source.hide_render = True
    put(snowy.data, to_metres(snowy))
    bpy.context.view_layer.update()
    m = clean_snow()
    for i, old in enumerate(snowy.data.materials):
        if old.name.startswith("Snow_"):
            snowy.data.materials[i] = m
    mesh = soft_snow(source, 0.032, 0.3, fine=True)
    mesh.materials.append(m)
    put(mesh, Matrix())
    snow_view()
    render("tree_close_snow_H", 1280, 960, 48)


SNOW_FILE = os.path.join(assets, "Snow", "Snow.blend")


def snow_info():
    """What is in Snow.blend. Its scripts are listed, never run."""
    with bpy.data.libraries.load(SNOW_FILE, link=False) as (src, dst):
        for kind in ("texts", "scenes", "collections", "objects", "materials", "node_groups", "images"):
            print(kind.upper(), list(getattr(src, kind)))
        dst.objects, dst.materials, dst.node_groups = src.objects, src.materials, src.node_groups
    for o in dst.objects:
        print("OBJECT", o.name, o.type, "size", [round(v, 2) for v in o.dimensions],
              "faces", len(o.data.polygons) if o.type == "MESH" else "", "asset", bool(o.asset_data))
        for mod in o.modifiers:
            print("   modifier", mod.type, mod.node_group and mod.node_group.name if mod.type == "NODES" else "")
    for block in list(dst.materials) + list(dst.node_groups):
        tree_ = block.node_tree if isinstance(block, bpy.types.Material) else block
        lost = [n.name for n in tree_.nodes if n.bl_idname == "NodeUndefined"]
        print("NODES", block.name, tree_.bl_idname, "asset", bool(block.asset_data), len(tree_.nodes), "nodes",
              "lost", lost, sorted({n.bl_idname for n in tree_.nodes}))
        if tree_ is block:
            for s in tree_.interface.items_tree:
                if s.item_type == "SOCKET":
                    print("   ", s.in_out, s.identifier, s.name, s.socket_type, getattr(s, "default_value", None),
                          getattr(s, "min_value", ""), getattr(s, "max_value", ""), s.description)
        if block.name == "Snow":
            for n in tree_.nodes:
                values = {}
                for s in n.inputs:
                    if s.is_linked:
                        values[s.name] = "<- " + ", ".join(f"{k.from_node.name}.{k.from_socket.name}" for k in s.links)
                    elif s.enabled and hasattr(s, "default_value"):
                        v = s.default_value
                        values[s.name] = round(v, 4) if isinstance(v, float) else v if isinstance(v, (int, bool, str)) \
                            else [round(x, 3) for x in v] if hasattr(v, "__len__") else str(v)
                extra = [str(getattr(n, a)) for a in ("operation", "data_type", "transform_space", "label", "mode")
                         if hasattr(n, a)]
                out = [round(n.outputs[0].default_value, 4)] if n.type == "VALUE" else ""
                print("  *", n.name, extra, out, values)
    for image in bpy.data.images:
        print("IMAGE", image.name, tuple(image.size), "packed" if image.packed_file else image.filepath)


def load_snow_tool():
    """The generator and its material from Snow.blend."""
    with bpy.data.libraries.load(SNOW_FILE, link=False) as (_, dst):
        dst.node_groups = ["Snow"]
    group = dst.node_groups[0]
    return group, next(n for n in group.nodes if n.type == "SET_MATERIAL").inputs["Material"].default_value


def tool_snow(group, target, height, coverage):
    """Run the generator on one collection. The values are written into a copy of it, not into a modifier."""
    group = group.copy()
    values = {"Target": target, "Height": height, "Coverage": coverage}
    for k in list(group.links):
        if k.from_node.type == "GROUP_INPUT" and k.from_socket.name in values:
            socket, value = k.to_socket, values[k.from_socket.name]
            group.links.remove(k)
            socket.default_value = value
    maker = put(bpy.data.meshes.new("maker"), Matrix())
    maker.modifiers.new("snow", "NODES").node_group = group
    start = time.time()
    mesh = bpy.data.meshes.new_from_object(maker.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(maker)
    print(f"TOOL SNOW height {height} coverage {coverage}: {len(mesh.polygons)} faces for the whole tree, "
          f"{time.time() - start:.0f} s")
    if not mesh.polygons:
        raise SystemExit("ERROR: the generator made no snow")
    return mesh


def bare_target():
    o, = load_tree([BARE])
    tree_object = put(o.data, to_metres(o))
    target = bpy.data.collections.new("target")
    scene.collection.children.link(target)
    target.objects.link(tree_object)
    scene.collection.objects.unlink(tree_object)
    bpy.context.view_layer.update()
    return tree_object, target


def with_material(mesh, material):
    mesh.materials.clear()
    mesh.materials.append(material)
    return put(mesh, Matrix())


def snow_tool():
    """J, K: the generator alone on the bare tree, light and heavy."""
    _, target = bare_target()
    group, m = load_snow_tool()
    snow_view()
    for letter, height, coverage in (("J", 0.08, 0.7), ("K", 0.16, 0.9)):
        layer = with_material(tool_snow(group, target, height, coverage), m)
        render(f"tree_close_snow_{letter}", 1280, 960, 48)
        bpy.data.objects.remove(layer)


def snow_tool_vendor():
    """L: the bought snow with the generator's material, which needs a mesh in metres."""
    o, = load_tree([SNOWY])
    _, m = load_snow_tool()
    o.data.transform(to_metres(o))
    put(o.data, Matrix())
    for i, old in enumerate(o.data.materials):
        if old.name.startswith("Snow_"):
            o.data.materials[i] = m
    snow_view()
    render("tree_close_snow_L", 1280, 960, 48)


def snow_tool_mixed():
    """M: the shape of I with the generator's material. N: the generator with the light layer of G below it."""
    tree_object, target = bare_target()
    group, m = load_snow_tool()
    snow_view()
    layer = with_material(soft_snow(tree_object, 0.036, 0.65, fine=True), m)
    render("tree_close_snow_M", 1280, 960, 48)
    bpy.data.objects.remove(layer)
    with_material(tool_snow(group, target, 0.12, 0.8), m)
    with_material(soft_snow(tree_object, 0.024, 0.4, fine=True), m)
    render("tree_close_snow_N", 1280, 960, 48)


def cabin():
    bpy.ops.import_scene.gltf(filepath=os.path.join(assets, "cabin", "GLB", "Mid",
                                                    "SM_Cabin_Assembled_Realistic_Mid.glb"))
    meshes = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    bpy.context.view_layer.update()
    corners = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    low = Vector([min(c[i] for c in corners) for i in range(3)])
    high = Vector([max(c[i] for c in corners) for i in range(3)])
    middle = (low + high) / 2
    print("CABIN size", [round(v, 2) for v in high - low], "low", [round(v, 2) for v in low])
    around = max((high - low).x, (high - low).y)
    for o in meshes:
        base = o.matrix_world.copy()
        o.hide_render = True
        for k in range(4):
            put(o.data, Matrix.Translation(((k - 1.5) * around * 1.25, 0, 0))
                @ Matrix.Rotation(math.radians(90 * k), 4, "Z")
                @ Matrix.Translation((-middle.x, -middle.y, -low.z)) @ base)
    height = high.z - low.z
    width = around * 5.1
    camera((0, -60, height / 2 + 12), (0, 0, height / 2), ortho=width)
    world("grey")
    light = sun(1.5)
    render("cabin_grey", 1800, 520, 48)
    # Dusk with one warm lamp in each copy, to see how the windows work.
    light.hide_render = True
    world("night")
    for k in range(4):
        lamp = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "POINT"))
        lamp.data.energy, lamp.data.color, lamp.data.shadow_soft_size = 40, (1, 0.5, 0.17), 0.1
        lamp.location = ((k - 1.5) * around * 1.25, 0, 1.6)
        scene.collection.objects.link(lamp)
    render("cabin_night", 1800, 520, 128)


def ice():
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 190, 0))
    plane = bpy.context.object
    m = bpy.data.materials.new("ice")
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    place = nodes.new("ShaderNodeTexCoord")
    scale = nodes.new("ShaderNodeMapping")
    scale.inputs["Scale"].default_value = (0.25, 0.25, 0.25)  # one tile is 4 m
    links.new(place.outputs["Object"], scale.inputs["Vector"])

    def texture(name, colour):
        n = nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(assets, "ice_003", f"Ice003_4K-JPG_{name}.jpg"))
        n.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        print("ICE", name, tuple(n.image.size))
        links.new(scale.outputs["Vector"], n.inputs["Vector"])
        return n

    links.new(texture("Color", True).outputs["Color"], shader.inputs["Base Color"])
    links.new(texture("Roughness", False).outputs["Color"], shader.inputs["Roughness"])
    normal = nodes.new("ShaderNodeNormalMap")
    links.new(texture("NormalGL", False).outputs["Color"], normal.inputs["Color"])
    links.new(normal.outputs["Normal"], shader.inputs["Normal"])
    plane.data.materials.append(m)
    world("grey")
    sun(1.0, height=25)
    camera((0, 0, 1.7), (0, 14, 0), lens=32)
    render("ice_low", 1280, 720, 64)


{"info": info, "tree": tree, "tree_close": tree_close, "tree_close_bare": tree_close_bare,
 "snow_vendor": snow_vendor, "snow_light": snow_light, "snow_heavy": snow_heavy,
 "snow_fine": snow_fine, "snow_both": snow_both, "snow_info": snow_info,
 "snow_tool": snow_tool, "snow_tool_vendor": snow_tool_vendor, "snow_tool_mixed": snow_tool_mixed, "cabin": cabin, "ice": ice}[part]()
