"""Save single frames of a video as PNG, for comparing scenes.

./tools/win/blender.ps1 blender/tools/video_still.py <video> <output folder> <frame> [<frame> ...]
"""
import os
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
video, out, frames = os.path.abspath(args[0]), os.path.abspath(args[1]), [int(a) for a in args[2:]]
os.makedirs(out, exist_ok=True)
scene = bpy.context.scene

image = bpy.data.images.load(video)
print("size", image.size[:], "frames", image.frame_duration)

# Show the video on an emission plane that fills an orthographic camera.
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
bpy.ops.mesh.primitive_plane_add(size=1)
plane = bpy.context.object
plane.scale = (1.92, 1.08, 1)
material = bpy.data.materials.new("video")
material.use_nodes = True
nodes, links = material.node_tree.nodes, material.node_tree.links
nodes.clear()
texture = nodes.new("ShaderNodeTexImage")
texture.image = image
texture.image_user.frame_duration = image.frame_duration
texture.image_user.frame_start = 1
texture.image_user.use_auto_refresh = True
emission = nodes.new("ShaderNodeEmission")
output = nodes.new("ShaderNodeOutputMaterial")
links.new(texture.outputs["Color"], emission.inputs["Color"])
links.new(emission.outputs[0], output.inputs["Surface"])
plane.data.materials.append(material)

camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
camera.data.type = "ORTHO"
camera.data.ortho_scale = 1.92
camera.location = (0, 0, 1)
scene.collection.objects.link(camera)
scene.camera = camera
scene.render.engine = "CYCLES"
scene.cycles.samples = 4
scene.view_settings.view_transform = "Standard"
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.render.image_settings.file_format = "PNG"
name = os.path.splitext(os.path.basename(video))[0]
for frame in frames:
    scene.frame_set(frame)
    scene.render.filepath = os.path.join(out, f"{name}_{frame:04d}.png")
    bpy.ops.render.render(write_still=True)
