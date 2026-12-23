"""Runs before every scene script: use only the NVIDIA card with OptiX, or stop."""
import sys

import bpy

prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
# The device list is empty in background mode until it is refreshed; the name varies by version.
if hasattr(prefs, "refresh_devices"):
    prefs.refresh_devices()
else:
    prefs.get_devices()

names = []
for device in prefs.devices:
    device.use = device.type == "OPTIX"
    if device.use:
        names.append(device.name)

if not names:
    print("ERROR: Blender found no OptiX device. Update the NVIDIA driver.", file=sys.stderr)
    sys.exit(1)

bpy.context.scene.cycles.device = "GPU"
print("Rendering on: " + ", ".join(names))
