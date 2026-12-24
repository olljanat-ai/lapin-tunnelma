"""Tykky spruces: narrow fell spruces almost completely buried in snow and frost. Saved in cache/trees/.

./tools/win/blender.ps1 blender/stars/trees.py build K1 K2            build some trees (no names: all of them)
./tools/win/blender.ps1 blender/stars/trees.py lineup 01 [K1 K2]      picture of them, out/assets/tykky_01.png

The branches are those of aurora_lake/trees.py, hanging and short. The snow is new: every branch becomes a heavy hanging
lump. Sizes are for the whole model of 22.5 m; scene.py makes the trees 3-8 m high.
"""
import math
import os
import sys

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "aurora_lake"))
import trees  # noqa: E402

shared = os.path.abspath(os.path.join(here, "..", "shared", "assets"))
trees.TREE = os.path.join(shared, "spruce_tall", "Spruce_winter_(22.8m).blend")
trees.SNOW = os.path.join(shared, "Snow", "Snow.blend")
trees.CACHE = os.path.join(here, "cache", "trees")
# radius: thickness of the snow. open: share of the sheltered places left without snow, where dark needles show.
trees.TREES = {
    "K1": dict(seed=101, snow="new", droop=(34, 56), length=(.62, .98), gone=.36, skirt=26, bend=(.6, -.4, .3), radius=.25,
               open=.95),
    "K2": dict(seed=115, snow="new", droop=(40, 62), length=(.58, .90), gone=.30, skirt=28, bend=(.8, .4, .3), radius=.225,
               open=1.0, arch=50),
    "K4": dict(seed=137, snow="new", droop=(30, 58), length=(.70, 1.10), gone=.42, skirt=30, bend=(.4, .7, .35), radius=.23,
               open=1.0, sparse=20),
    "K5": dict(seed=142, snow="new", droop=(38, 64), length=(.55, 1.0), gone=.33, skirt=26, bend=(-.6, -.3, .4), radius=.225,
               open=.95, arch=24),
    "K6": dict(seed=158, snow="new", droop=(26, 54), length=(.60, 1.15), gone=.50, skirt=28, bend=(.3, -.6, .25), radius=.22,
               open=1.0, cut=19.5),
    "K3": dict(seed=123, snow="new", droop=(28, 50), length=(.66, 1.05), gone=.46, skirt=24, bend=(-.5, .5, .3), radius=.21,
               open=1.0, sparse=150),
}
plain_shape = trees.shape


def shape(d, owner, base, way, s):
    """arch: degrees that the top has turned over under the weight. The trunk follows a curve and keeps its length."""
    out = plain_shape(d, owner, base, way, s)
    if "arch" in s:
        co = out["co"]
        z = np.linspace(0, 25, 501)
        angle = math.radians(s["arch"]) * np.clip(z / trees.TOP, 0, 1.05) ** 2.6
        cx, cz = (np.r_[0, np.cumsum(f(angle))[:-1]] * (z[1] - z[0]) for f in (np.sin, np.cos))
        a, px, pz = (np.interp(co[:, 2], z, v) for v in (angle, cx, cz))
        below = np.minimum(co[:, 2], 0)
        x = co[:, 0].copy()
        co[:, 0], co[:, 2] = px + x * np.cos(a), pz - x * np.sin(a) + below
    return out


trees.shape = shape


def tykky(tree, s):
    group, nodes, link = trees.nodes_of("tykky")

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

    points = new("GeometryNodeDistributePointsOnFaces", Density=110.0, Seed=s["seed"])
    link(mesh, points.inputs["Mesh"])
    # Under a thick roof of other branches some places stay open and dark: this separates the lumps from each other.
    ray = new("GeometryNodeRaycast", Ray_Direction=(0, 0, 1), Ray_Length=2.6)
    up = nodes.new("ShaderNodeVectorMath")
    link(place, up.inputs[0])
    up.inputs[1].default_value = (0, 0, .5)
    link(mesh, ray.inputs["Target Geometry"])
    link(up.outputs[0], ray.inputs["Source Position"])
    drop = new("GeometryNodeDeleteGeometry")
    link(points.outputs["Points"], drop.inputs["Geometry"])
    bare = maths("GREATER_THAN", noise(1.1, 3.0), .68 - .32 * s["open"])
    link(maths("MULTIPLY", ray.outputs["Is Hit"], bare), drop.inputs["Selection"])
    lift = new("GeometryNodeSetPosition", Offset=(0, 0, s["radius"] * .45))
    link(drop.outputs[0], lift.inputs["Geometry"])
    volume = new("GeometryNodePointsToVolume")
    if hasattr(volume, "resolution_mode"):
        volume.resolution_mode = "VOXEL_SIZE"
    else:
        volume.inputs["Resolution Mode"].default_value = "Size"
    volume.inputs["Voxel Size"].default_value = .036
    link(lift.outputs[0], volume.inputs["Points"])
    size = maths("ADD", maths("MULTIPLY", noise(.8), 1.3), maths("MULTIPLY", noise(3.0), .8))
    link(maths("MULTIPLY", size, s["radius"]), volume.inputs["Radius"])
    skin = new("GeometryNodeVolumeToMesh", Threshold=.1, Adaptivity=0.0)
    link(volume.outputs[0], skin.inputs["Volume"])
    count = nodes.new("GeometryNodeAccumulateField")
    count.data_type, count.domain = "INT", "POINT"
    next(x for x in count.inputs if x.enabled and x.name == "Value").default_value = 1
    link(new("GeometryNodeInputMeshIsland").outputs["Island Index"],
         next(x for x in count.inputs if x.name.startswith("Group")))
    loose = new("GeometryNodeDeleteGeometry")
    link(skin.outputs[0], loose.inputs["Geometry"])
    link(maths("LESS_THAN", next(x for x in count.outputs if x.enabled and x.name == "Total"), 1500),
         loose.inputs["Selection"])
    blur = nodes.new("GeometryNodeBlurAttribute")
    blur.data_type = "FLOAT_VECTOR"
    link(place, next(x for x in blur.inputs if x.enabled and x.name == "Value"))
    blur.inputs["Iterations"].default_value = 3
    now = new("GeometryNodeSetPosition")
    link(loose.outputs[0], now.inputs["Geometry"])
    link(next(x for x in blur.outputs if x.enabled), now.inputs["Position"])
    # The surface of frost: lumps, knobs and grain, each smaller than the last.
    for scale, detail, amount in ((1.6, 2.0, .34), (5.0, 3.0, .12), (15.0, 5.0, .10)):
        out = nodes.new("ShaderNodeVectorMath")
        out.operation = "SCALE"
        link(new("GeometryNodeInputNormal").outputs[0], out.inputs[0])
        link(maths("MULTIPLY", maths("SUBTRACT", noise(scale, detail), .5), amount), out.inputs["Scale"])
        rough = new("GeometryNodeSetPosition")
        link(now.outputs[0], rough.inputs["Geometry"])
        link(out.outputs[0], rough.inputs["Offset"])
        now = rough
    smooth = new("GeometryNodeSetShadeSmooth")
    link(now.outputs[0], smooth.inputs[0])
    link(smooth.outputs[0], nodes.new("NodeGroupOutput").inputs[0])
    return trees.run(group, tree)


trees.grow_snow = tykky


def lineup(number, names):
    out = os.path.join(here, "out", "assets", f"tykky_{number}.png")
    if os.path.exists(out):
        raise SystemExit("ERROR: that picture exists already, choose a new number")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    scene = bpy.context.scene
    high, gap = .29, 3.6  # 6.5 m trees
    for i, name in enumerate(names):
        with bpy.data.libraries.load(os.path.join(trees.CACHE, name + ".blend"), link=False) as (src, dst):
            dst.objects = src.objects
        for o in dst.objects:
            o.scale = (high * 1.1, high * 1.1, high)
            o.location = ((i - (len(names) - 1) / 2) * gap, 12, -.25)
            scene.collection.objects.link(o)
    bpy.ops.mesh.primitive_plane_add(size=300)
    bpy.context.object.data.materials.append(bpy.data.materials["SnowWhite"])
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.sensor_width, camera.data.lens = 36, 36 * .95
    camera.location, camera.rotation_euler = (0, 0, 1.7), (math.pi / 2 + .12, 0, 0)
    # Moonlight from behind the camera, to the left, and a faint blue sky.
    moon = bpy.data.objects.new("moon", bpy.data.lights.new("moon", "SUN"))
    moon.data.energy, moon.data.angle, moon.data.color = 1.5, math.radians(2), (.80, .90, 1)
    moon.rotation_euler = (math.radians(55), 0, math.radians(-48))
    for o in (camera, moon):
        scene.collection.objects.link(o)
    scene.camera = camera
    scene.world = bpy.data.worlds.new("night")
    next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (.05, .09, .20, 1)
    scene.render.engine = "CYCLES"
    scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising = "GPU", 64, True
    scene.cycles.transparent_max_bounces = 48
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1100
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    if args[0] == "build":
        trees.build(args[1:] or list(trees.TREES))
    else:
        lineup(args[1], args[2:] or list(trees.TREES))
