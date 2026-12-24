"""How the bought spruce is put together: separate pieces (mesh islands) for each material. CPU only.

./tools/win/blender.ps1 blender/aurora_lake/analyse_tree.py
"""
import os
import time

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.join(here, "assets", "spruce_tall", "Spruce_winter_(22.8m).blend")
start = time.time()
with bpy.data.libraries.load(TREE, link=False) as (_, dst):
    dst.objects = ["Spruce_winter_(22.5m)", "Spruce_(22.5m)"]

group = bpy.data.node_groups.new("islands", "GeometryNodeTree")
group.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
group.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
nodes, link = group.nodes, group.links.new
store = nodes.new("GeometryNodeStoreNamedAttribute")
store.data_type, store.domain = "INT", "POINT"
store.inputs["Name"].default_value = "island"
link(nodes.new("NodeGroupInput").outputs[0], store.inputs["Geometry"])
link(nodes.new("GeometryNodeInputMeshIsland").outputs["Island Index"],
     next(s for s in store.inputs if s.enabled and s.name == "Value"))
link(store.outputs[0], nodes.new("NodeGroupOutput").inputs[0])

for o in dst.objects:
    bpy.context.scene.collection.objects.link(o)
    o.modifiers.new("islands", "NODES").node_group = group
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3) @ np.array(o.matrix_basis.to_3x3(), np.float32).T
    isl = np.empty(n, np.int32)
    me.attributes["island"].data.foreach_get("value", isl)
    mat = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", mat)
    first = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", first)
    corner = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", corner)
    count = isl.max() + 1
    imat = np.zeros(count, np.int32)
    imat[isl[corner[first]]] = np.minimum(mat, len(me.materials) - 1)
    r = np.hypot(co[:, 0], co[:, 1])

    def least(v, f, fill):
        a = np.full(count, fill, np.float32)
        f.at(a, isl, v)
        return a

    r0, r1 = least(r, np.minimum, 1e9), least(r, np.maximum, -1e9)
    z0, z1 = least(co[:, 2], np.minimum, 1e9), least(co[:, 2], np.maximum, -1e9)
    verts = np.bincount(isl, minlength=count)
    print(f"\n{o.name}: {count} pieces, {time.time() - start:.0f} s")
    for i, m in enumerate(me.materials):
        s = imat == i
        if not s.any():
            continue
        print(f"  {m.name}: {s.sum()} pieces, vertices p50 {np.median(verts[s]):.0f} max {verts[s].max()}, "
              f"reach p50 {np.median(r1[s] - r0[s]):.2f} max {(r1[s] - r0[s]).max():.2f} m, "
              f"height span p50 {np.median(z1[s] - z0[s]):.2f} max {(z1[s] - z0[s]).max():.2f} m, "
              f"starting within 25 cm of the trunk and longer than 40 cm: {((r0[s] < .25) & (r1[s] - r0[s] > .4)).sum()}")
    bark = [i for i, m in enumerate(me.materials) if "Bark" in m.name]
    main = np.isin(imat, bark) & (r0 < 0.25) & (r1 - r0 > 0.4)
    order = np.argsort(z0[main])
    print("  main branches, every tenth: z0 z1 r1", [(round(float(a), 1), round(float(b), 1), round(float(c), 1))
          for a, b, c in np.c_[z0[main], z1[main], r1[main]][order][::10]])
