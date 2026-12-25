"""Lists the separate pieces of the bear's mesh: body, eyes, teeth, claws. Places in metres of the downloaded size.

./tools/win/blender.ps1 blender/forest_bear/inspect_parts.py
"""
import os

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
bpy.ops.import_scene.fbx(filepath=os.path.join(here, "cache", "source", "source", "BEAR_DEMO.fbx"))
o = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Bear"))
me = o.data
co = np.array([o.matrix_world @ v.co for v in me.vertices])
names = [g.name for g in o.vertex_groups]
bone = np.array([max(v.groups, key=lambda g: g.weight).group for v in me.vertices])
piece = np.arange(len(co))
edges = np.array([e.vertices[:] for e in me.edges])
while True:                                             # the smallest number spreads along the edges
    low = np.minimum(piece[edges[:, 0]], piece[edges[:, 1]])
    new = piece.copy()
    np.minimum.at(new, edges[:, 0], low)
    np.minimum.at(new, edges[:, 1], low)
    if (new == piece).all():
        break
    piece = new
for n in sorted(set(piece), key=lambda n: -(piece == n).sum()):
    i = piece == n
    kinds, many = np.unique(bone[i], return_counts=True)
    top = [names[k] for k in kinds[np.argsort(-many)][:4]]
    print(f"PIECE first {n} points {i.sum()} from {co[i].min(0).round(3)} to {co[i].max(0).round(3)} {top}")
# The outline of the body: highest point near the middle, for each 5 cm along it
body = piece == max(set(piece), key=lambda n: (piece == n).sum())
for y in np.arange(-1.9, 1.05, .1):
    i = body & (np.abs(co[:, 1] - y) < .06)
    m = i & (np.abs(co[:, 0]) < .08)
    if m.any():
        print(f"y {y:5.2f} top {co[m, 2].max():.2f} low {co[m, 2].min():.2f} half width {co[i, 0].max():.2f}")
