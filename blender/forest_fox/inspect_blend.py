"""What is in a downloaded .blend file: objects, sizes, bones, movements and materials. Nothing is run or changed.

./tools/win/blender.ps1 blender/forest_fox/inspect_blend.py <file.blend>
"""
import os
import sys

import bpy

path = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
for o in bpy.data.objects:
    line = f"{o.type} {o.name}: size {[round(v, 3) for v in o.dimensions]}, scale {[round(v, 3) for v in o.scale]}, parent {o.parent and o.parent.name}"
    if o.type == "MESH":
        line += f", {len(o.data.vertices)} points, {len(o.data.polygons)} faces, {len(o.vertex_groups)} groups"
        line += f", modifiers {[m.type for m in o.modifiers]}, materials {[m and m.name for m in o.data.materials]}"
        line += f", particles {[(p.name, p.settings.count) for p in o.particle_systems]}"
    if o.type == "ARMATURE":
        line += f", {len(o.data.bones)} bones"
    print(line)
for a in bpy.data.armatures:
    print("BONES", a.name)
    for b in a.bones:
        print("  ", b.name, "<", b.parent and b.parent.name, [round(v, 3) for v in b.head_local], [round(v, 3) for v in b.tail_local], "deform" if b.use_deform else "-")
for a in bpy.data.actions:
    print("ACTION", a.name, [round(v) for v in a.frame_range])
for i in bpy.data.images:
    print("IMAGE", i.name, list(i.size), "packed" if i.packed_file else i.filepath)
print("scene fps", bpy.context.scene.render.fps, "texts", [t.name for t in bpy.data.texts])
