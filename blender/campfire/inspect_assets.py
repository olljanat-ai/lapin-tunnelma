"""Stage 0: report what is in blender/campfire/assets. Nothing is changed and no asset scripts are run.

./tools/win/blender.ps1 blender/campfire/inspect_assets.py [--every 10]
"""
import glob
import os
import sys

import bpy
import numpy as np

try:
    import openvdb as vdb
except ImportError:
    import pyopenvdb as vdb

here = os.path.dirname(os.path.abspath(__file__))
assets = os.path.join(here, "assets")
rest = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
every = int(rest[rest.index("--every") + 1]) if "--every" in rest else 10

print("Blender", bpy.app.version_string)

# --- Fire sequence --------------------------------------------------------------------------------

files = sorted(glob.glob(os.path.join(assets, "fire_vdb", "*.vdb")))
sizes = [os.path.getsize(f) for f in files]
print(f"VDB files: {len(files)}, total {sum(sizes) / 1e6:.0f} MB, each {min(sizes) / 1e6:.1f}-{max(sizes) / 1e6:.1f} MB")
print("first", os.path.basename(files[0]), "last", os.path.basename(files[-1]))
numbers = [int(os.path.splitext(f)[0].rsplit("_", 1)[1]) for f in files]
print("missing numbers:", sorted(set(range(numbers[0], numbers[-1] + 1)) - set(numbers)))


def dense(grid, low, high):
    """The grid's values in a fixed box, so that frames can be compared."""
    shape = [b - a + 1 for a, b in zip(low, high)]
    if not isinstance(grid.background, (int, float)):
        shape.append(3)
    data = np.zeros(shape, dtype=np.float32)
    grid.copyToArray(data, ijk=tuple(low))
    return data


grids, meta = vdb.readAll(files[0])
print("file metadata", dict(meta))
for g in grids:
    print("grid", g.name, "type", g.valueTypeName, "voxel", [round(v, 5) for v in g.transform.voxelSize()],
          "active voxels", g.activeVoxelCount(), "box", g.evalActiveVoxelBoundingBox())
    print("   metadata", {k: g[k] for k in g.metadata} if hasattr(g, "metadata") else "")

for i in range(0, len(files), every):
    line = [f"{numbers[i]:4d}"]
    for g in vdb.readAll(files[i])[0]:
        low, high = g.evalActiveVoxelBoundingBox()
        data = dense(g, low, high)
        if data.ndim == 4:
            data = np.linalg.norm(data, axis=3)
        used = data[data != 0]
        if used.size:
            line.append(f"{g.name}: min {data.min():.3g} max {data.max():.3g} p50 {np.percentile(used, 50):.3g} "
                        f"p99 {np.percentile(used, 99):.3g} box {low}..{high}")
        else:
            line.append(f"{g.name}: empty")
    print(" | ".join(line))

# Is it a true loop? Compare the step from the last frame to the first with ordinary steps.
scalars = [g.name for g in grids if isinstance(g.background, (int, float))]
for name in scalars:
    def load(i):
        return vdb.read(files[i % len(files)], name)

    pairs = [(len(files) - 1, 0), (0, 1), (len(files) // 2, len(files) // 2 + 1), (len(files) - 2, len(files) - 1),
             (0, len(files) // 2)]
    for a, b in pairs:
        ga, gb = load(a), load(b)
        (la, ha), (lb, hb) = ga.evalActiveVoxelBoundingBox(), gb.evalActiveVoxelBoundingBox()
        low, high = np.minimum(la, lb).tolist(), np.maximum(ha, hb).tolist()
        da, db = dense(ga, low, high), dense(gb, low, high)
        print(f"step {name} {numbers[a]}->{numbers[b]}: {np.abs(da - db).sum() / max(np.abs(da).sum(), 1e-9):.3f}")

# --- Models ---------------------------------------------------------------------------------------

for path in sorted(glob.glob(os.path.join(assets, "**", "*.blend"), recursive=True)):
    print(f"\n=== {os.path.relpath(path, assets)} {os.path.getsize(path) / 1e6:.0f} MB")
    before = set(bpy.data.images)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        print("scenes", list(src.scenes), "collections", list(src.collections), "texts", list(src.texts),
              "node groups", list(src.node_groups))
        dst.objects = src.objects
    for o in dst.objects:
        if o is None:
            continue
        info = [o.name, o.type, "size", [round(v, 3) for v in o.dimensions], "at", [round(v, 3) for v in o.location]]
        if o.type == "MESH":
            info += ["faces", len(o.data.polygons), "materials", [m.name for m in o.data.materials if m]]
        info += ["modifiers", [m.type for m in o.modifiers]] if o.modifiers else []
        info += ["particles", [(s.name, s.settings.count) for s in o.particle_systems]] if o.particle_systems else []
        print(*info)
        for m in o.modifiers:
            if m.type == "FLUID" and m.fluid_type == "DOMAIN":
                d = m.domain_settings
                print("   DOMAIN resolution", d.resolution_max, "noise", d.use_noise, d.noise_scale, "frames",
                      d.cache_frame_start, d.cache_frame_end, "cache", d.cache_directory, "time scale", d.time_scale)
            elif m.type == "FLUID":
                print("   FLUID", m.fluid_type)
    for image in sorted(set(bpy.data.images) - before, key=lambda x: x.name):
        print("image", image.name, tuple(image.size), "packed" if image.packed_file else image.filepath)
