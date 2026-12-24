"""Two spruces under heavy snow for the foreground, saved as shared parts next to the trees of the aurora scene.

./tools/win/blender.ps1 blender/snowfall/trees.py N1        build one tree (can run at the same time as the other)
./tools/win/blender.ps1 blender/snowfall/trees.py N2

The branch and snow functions are those of aurora_lake/trees.py. Only the numbers of the snow are changed here.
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
trees.TREES = {
    "N1": dict(seed=21, snow="new", droop=(24, 44), length=(.62, .90), gone=.06, skirt=22, bend=(.45, -.2, .25), radius=.066),
    "N2": dict(seed=34, snow="new", droop=(28, 48), length=(.66, .92), gone=.10, skirt=20, bend=(-.6, .2, -.2), radius=.072,
               sparse=150),
}
# Points for each square metre, voxel size in metres, and how much of the open branches is covered (.60 in the aurora).
DENSITY, VOXEL, COVER = 3400.0, .021, .74

plain_run = trees.run


def run(group, mesh):
    for n in group.nodes:
        if n.bl_idname == "GeometryNodeDistributePointsOnFaces":
            n.inputs["Density"].default_value = DENSITY
        elif n.bl_idname == "GeometryNodePointsToVolume":
            n.inputs["Voxel Size"].default_value = VOXEL
        elif n.bl_idname == "ShaderNodeMath" and n.operation == "GREATER_THAN":
            n.inputs[1].default_value = COVER
    return plain_run(group, mesh)


trees.run = run
trees.build(sys.argv[sys.argv.index("--") + 1:])
