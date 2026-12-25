"""Stage 0: lists what the downloaded model contains.

./tools/win/blender.ps1 blender/forest_hare/inspect_model.py [blender/forest_bear/cache/source/.../name.fbx]
"""
import os
import sys

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
model = os.path.abspath(args[0]) if args else os.path.join(here, "cache", "source", "source", "RABBIT_DEMO.fbx")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
bpy.ops.import_scene.fbx(filepath=model)
scene = bpy.context.scene
print("fps", scene.render.fps, "unit scale", scene.unit_settings.scale_length)
for o in bpy.data.objects:
    print("OBJECT", o.type, o.name, "parent", o.parent and o.parent.name, "scale", tuple(round(s, 4) for s in o.scale),
          "rotation", tuple(round(r, 3) for r in o.rotation_euler), "size", tuple(round(d, 3) for d in o.dimensions))
    if o.type == "MESH":
        me = o.data
        me.calc_loop_triangles()
        edges = {}
        for p in me.polygons:
            for e in p.edge_keys:
                edges[e] = edges.get(e, 0) + 1
        weights = [len([g for g in v.groups if g.weight > .001]) for v in me.vertices]
        co = np.array([o.matrix_world @ v.co for v in me.vertices])
        print("  vertices", len(me.vertices), "faces", len(me.polygons), "triangles", len(me.loop_triangles),
              "uv", [u.name for u in me.uv_layers], "shape keys", me.shape_keys and [k.name for k in me.shape_keys.key_blocks])
        print("  open edges", sum(n == 1 for n in edges.values()), "edges with over 2 faces", sum(n > 2 for n in edges.values()),
              "unweighted vertices", sum(w == 0 for w in weights), "most bones on a vertex", max(weights))
        print("  world min", co.min(0).round(3), "max", co.max(0).round(3), "modifiers", [m.type for m in o.modifiers])
        print("  materials", [m and m.name for m in me.materials])
    if o.type == "ARMATURE":
        print("  bones", len(o.data.bones))
        for b in o.data.bones:
            h, t = o.matrix_world @ b.head_local, o.matrix_world @ b.tail_local
            print("   ", b.name, "<", b.parent and b.parent.name, tuple(round(v, 3) for v in h), tuple(round(v, 3) for v in t))
for i in bpy.data.images:
    print("IMAGE", i.name, i.size[:], i.filepath, "packed", bool(i.packed_file))
for a in bpy.data.actions:
    curves = [c for l in a.layers for s in l.strips for b in s.channelbags for c in b.fcurves]
    moving = {c.data_path.split('"')[1] if '"' in c.data_path else c.data_path for c in curves
              if np.ptp([k.co[1] for k in c.keyframe_points]) > 1e-3}
    print("ACTION", a.name, "frames", tuple(a.frame_range), "curves", len(curves), "moving bones", len(moving))
