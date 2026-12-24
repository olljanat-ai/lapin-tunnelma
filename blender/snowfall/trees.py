"""Spruces under heavy snow for the foreground, saved as shared parts next to the trees of the aurora scene.

./tools/win/blender.ps1 blender/snowfall/trees.py N3        build one tree (several can run at the same time)

N1, N2: evenly covered. N3-N5: made after the reference photos, with snow in thick pads on top of the branches, and dark
needles and branch tips showing below. The branch and snow functions are those of aurora_lake/trees.py. Only the numbers
of the snow are changed here.
"""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "aurora_lake"))
import trees  # noqa: E402

shared = os.path.abspath(os.path.join(here, "..", "shared", "assets"))
trees.TREE = os.path.join(shared, "spruce_tall", "Spruce_winter_(22.8m).blend")
trees.SNOW = os.path.join(shared, "Snow", "Snow.blend")
trees.CACHE = os.path.join(shared, "spruces")
# More numbers for the snow. density: points for each square metre. cover: share of the open branches with snow (.60 in
# the aurora). lift: how high the snow sits, in radii (.35). least: smallest loose piece that stays, in points (150).
# roof: metres above a branch in which another branch keeps the snow off (1.6).
PADS = dict(density=3000.0, cover=.475, lift=1.0, least=700, roof=2.4)
TWIGS = dict(density=7000.0, cover=.52, lift=.40, least=900, roof=1.5, voxel=.0165)
EVEN = dict(density=3400.0, cover=.74, lift=.35, least=150, roof=1.6)
trees.TREES = {
    "N1": dict(seed=21, snow="new", droop=(24, 44), length=(.62, .90), gone=.06, skirt=22, bend=(.45, -.2, .25), radius=.066,
               **EVEN),
    "N2": dict(seed=34, snow="new", droop=(28, 48), length=(.66, .92), gone=.10, skirt=20, bend=(-.6, .2, -.2), radius=.072,
               sparse=150, **EVEN),
    "N3": dict(seed=47, snow="new", droop=(14, 32), length=(.70, .98), gone=.10, skirt=22, bend=(.4, -.2, .2), radius=.074,
               **PADS),
    "N4": dict(seed=58, snow="new", droop=(18, 36), length=(.66, .95), gone=.14, skirt=20, bend=(-.5, .2, -.2), radius=.080,
               sparse=150, **PADS),
    "N5": dict(seed=63, snow="new", droop=(16, 30), length=(.62, .90), gone=.12, skirt=18, bend=(.2, .3, .3), radius=.066,
               **PADS),
    # For the nearest places. Nearly straight trunks, because scene.py plants each one twice, turned, to make it dense.
    "N6": dict(seed=71, snow="new", droop=(10, 30), length=(.66, 1.12), gone=.10, skirt=22, bend=(.08, -.05, .05), radius=.056,
               **TWIGS),
    "N7": dict(seed=86, snow="new", droop=(12, 34), length=(.64, 1.10), gone=.10, skirt=22, bend=(-.08, .05, -.05),
               radius=.060, **TWIGS),
}
plain_run, now = trees.run, {}


def twig_snow(group):
    """Thin ridges of snow along the twigs that grow into thick pads here and there, instead of even round cushions."""
    nodes, link = group.nodes, group.links.new
    volume = next(n for n in nodes if n.bl_idname == "GeometryNodePointsToVolume")
    volume.inputs["Voxel Size"].default_value = now["voxel"]
    before = volume.inputs["Radius"].links[0].from_socket
    slow = nodes.new("ShaderNodeTexNoise")
    slow.inputs["Scale"].default_value, slow.inputs["Detail"].default_value = 1.7, 2.0
    link(nodes.new("GeometryNodeInputPosition").outputs[0], slow.inputs["Vector"])
    wide = nodes.new("ShaderNodeMapRange")
    for i, v in enumerate((.44, .66, .42, 1.35)):
        wide.inputs[i + 1].default_value = v
    link(slow.outputs[0], wide.inputs[0])
    size = nodes.new("ShaderNodeMath")
    size.operation = "MULTIPLY"
    link(before, size.inputs[0])
    link(wide.outputs[0], size.inputs[1])
    link(size.outputs[0], volume.inputs["Radius"])
    for n in nodes:  # the lumps of the surface: smaller, or they break the ridges
        if n.bl_idname == "ShaderNodeMath" and n.operation == "MULTIPLY" and abs(n.inputs[1].default_value - .045) < 1e-4:
            n.inputs[1].default_value = .020


def run(group, mesh):
    for n in group.nodes:
        kind = n.bl_idname
        if kind == "GeometryNodeDistributePointsOnFaces":
            n.inputs["Density"].default_value = now["density"]
        elif kind == "ShaderNodeMath" and n.operation == "GREATER_THAN":
            n.inputs[1].default_value = now["cover"]
        elif kind == "ShaderNodeMath" and n.operation == "LESS_THAN":
            n.inputs[1].default_value = now["least"]
        elif kind == "GeometryNodeRaycast":
            n.inputs["Ray Length"].default_value = now["roof"]
        elif kind == "GeometryNodeSetPosition" and n.inputs["Offset"].default_value[2] > 0:
            n.inputs["Offset"].default_value = (0, 0, now["radius"] * now["lift"])
    if "voxel" in now and any(n.bl_idname == "GeometryNodePointsToVolume" for n in group.nodes):
        twig_snow(group)
    return plain_run(group, mesh)


trees.run = run
for name in sys.argv[sys.argv.index("--") + 1:]:
    now.clear()
    now.update(trees.TREES[name])
    trees.build([name])
