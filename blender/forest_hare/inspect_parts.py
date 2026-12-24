"""Stage 1A: finds the separate pieces of the mesh (eyes, teeth, claws) and prints the sitting pose of the bones.

./tools/win/blender.ps1 blender/forest_hare/inspect_parts.py
"""
import os

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
bpy.ops.import_scene.fbx(filepath=os.path.join(here, "cache", "source", "source", "RABBIT_DEMO.fbx"))
hare = next(o for o in bpy.data.objects if o.type == "MESH" and "Rabbit" in o.name)
arm = hare.parent
me = hare.data
co = np.array([hare.matrix_world @ v.co for v in me.vertices])
group = np.arange(len(co))
edges = np.array([e.vertices[:] for e in me.edges])
while True:  # smallest number spreads along the edges
    before = group.copy()
    np.minimum.at(group, edges[:, 0], group[edges[:, 1]])
    np.minimum.at(group, edges[:, 1], group[edges[:, 0]])
    if (before == group).all():
        break
names = {g.index: g.name for g in hare.vertex_groups}
uv = np.zeros((len(co), 2))
for l in me.loops:
    uv[l.vertex_index] = me.uv_layers[0].data[l.index].uv
use = {}
for p in me.polygons:
    for e in p.edge_keys:
        use[e] = use.get(e, 0) + 1
border = np.array(sorted({v for e, n in use.items() if n == 1 for v in e}))
for g in np.unique(group):
    i = np.where(group == g)[0]
    bones = {}
    for v in i:
        for w in me.vertices[v].groups:
            bones[names[w.group]] = bones.get(names[w.group], 0) + w.weight
    top = sorted(bones.items(), key=lambda b: -b[1])[:4]
    print("PIECE", g, "vertices", len(i), "min", co[i].min(0).round(4), "max", co[i].max(0).round(4), "open", int(np.isin(border, i).sum()),
          "uv", uv[i].min(0).round(2), uv[i].max(0).round(2), [(n, round(w, 1)) for n, w in top])
a = next(a for a in bpy.data.actions if "Idle" in a.name)
arm.animation_data.action = a
arm.animation_data.action_slot = a.slots[0]
bpy.context.scene.frame_set(1)
for b in arm.pose.bones:
    if "_end" not in b.name:
        print("IDLE", b.name, (arm.matrix_world @ b.head).to_tuple(3), (arm.matrix_world @ b.tail).to_tuple(3))
