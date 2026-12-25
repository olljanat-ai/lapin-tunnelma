"""The reindeer from tools/render/reindeer.c as a real Blender model: skin, antlers, hooves, hair and eyes.

    from reindeer_model import Reindeer
    mother = Reindeer("cache/mother.rdr", "mother");  mother.apply(frame, place)     # place: a 4 x 4 matrix

Alone it makes a test picture and a .blend file that can be opened in Blender:

./tools/win/blender.ps1 blender/forest_reindeer/reindeer_model.py --mother cache/mother.rdr --calf cache/calf.rdr --number 01
    [--frame 0] [--samples 64]

The animal faces -y and z is up, metres, feet at about z = 0. Like the hare, the skin and hair are moved with numbers for each frame,
so there is no armature in the file.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from reindeer_data import Data  # noqa: E402


def surface(name, rough, colour=None):
    m = bpy.data.materials.new(name)
    s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    s.inputs["Roughness"].default_value = rough
    s.inputs["Specular IOR Level"].default_value = .30 if rough < .1 else .08  # skin, horn and hooves are dull, only the eye is wet
    if colour:
        s.inputs["Base Color"].default_value = (*colour, 1)
    else:
        a = m.node_tree.nodes.new("ShaderNodeAttribute")
        a.attribute_name = "tint"
        m.node_tree.links.new(a.outputs["Color"], s.inputs["Base Color"])
    return m


def put(name, data):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    return o


def flat(a):
    return np.ascontiguousarray(a, np.float32).ravel()


def with_alpha(c):
    return np.concatenate([c, np.ones(c.shape[:-1] + (1,), np.float32)], -1)


class Reindeer:
    def __init__(self, path, name):
        self.data = d = Data(path if os.path.isabs(path) else os.path.join(here, path))
        self.mesh = bpy.data.meshes.new(name + "_skin")
        self.mesh.from_pydata(d.p.tolist(), [], d.faces.tolist())
        c = self.mesh.attributes.new("tint", "FLOAT_COLOR", "POINT")
        c.data.foreach_set("color", flat(with_alpha(d.colour)))
        self.mesh.shade_smooth()
        self.mesh.materials.append(surface(name + "_skin", .7))
        self.mesh.materials.append(surface(name + "_horn", .55))
        self.mesh.polygons.foreach_set("material_index", (np.arange(len(d.faces)) >= d.skin_faces).astype(np.int32))
        self.skin = put(name + "_skin", self.mesh)

        n, k = len(d.hair), d.points
        hair = bpy.data.hair_curves.new(name + "_hair")
        hair.add_curves([k] * n)
        if "radius" not in hair.attributes:
            hair.attributes.new("radius", "FLOAT", "POINT")
        hair.attributes["radius"].data.foreach_set("value", flat(d.hair_radius[:, None] * (1 - .75 * np.linspace(0, 1, k) ** 1.5)))
        c = hair.attributes.new("tint", "FLOAT_COLOR", "POINT")
        c.data.foreach_set("color", flat(with_alpha(1.1 * np.clip(d.hair_colour, 0, .9) ** 1.3)))  # hair lit from all sides looks paler than its colour
        m = bpy.data.materials.new(name + "_hair")
        nodes, link = m.node_tree.nodes, m.node_tree.links.new
        nodes.clear()
        s, tint = nodes.new("ShaderNodeBsdfHairPrincipled"), nodes.new("ShaderNodeAttribute")
        tint.attribute_name = "tint"
        s.parametrization = "COLOR"
        s.inputs["Roughness"].default_value, s.inputs["Radial Roughness"].default_value = .55, .8
        s.inputs["IOR"].default_value = 1.38              # dull winter hair, not combed and shiny
        s.inputs["Random Roughness"].default_value = .3
        link(tint.outputs["Color"], s.inputs["Color"])
        link(s.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
        hair.materials.append(m)
        self.hair = put(name + "_hair", hair)

        self.eyes = []
        wet = surface(name + "_eye", .05, (.012, .008, .006))
        for e in d.eyes:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=float(e[3]))
            o = bpy.context.object
            o.name = name + "_eye"
            o.data.shade_smooth()
            o.data.materials.append(wet)
            self.eyes.append(o)
        self.objects = [self.skin, self.hair, *self.eyes]
        self.apply(0)

    def apply(self, frame, place=None):
        """Moves everything to the pose of a frame. Returns the points of the skin."""
        skin, hair, eyes = self.data.pose(frame, place)
        self.mesh.vertices.foreach_set("co", flat(skin))
        self.mesh.update()
        self.hair.data.points.foreach_set("position", flat(hair))
        self.hair.data.update_tag()
        for o, e in zip(self.eyes, eyes):
            o.location = e.tolist()
        bpy.context.view_layer.update()
        return skin


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default

    review = os.path.join(here, "review")
    os.makedirs(review, exist_ok=True)
    name = os.path.join(review, f"model_{option('--number', 'test')}")
    if os.path.exists(name + ".png"):
        raise SystemExit("ERROR: this number is used already, choose a new one")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    scene, frame = bpy.context.scene, int(option("--frame", 0))
    mother = Reindeer(option("--mother", "cache/mother.rdr"), "mother")
    calf = Reindeer(option("--calf", "cache/calf.rdr"), "calf")
    mother.apply(frame, Matrix.Translation((0, -.55, 0)))
    calf.apply(frame, Matrix.Translation((0, 1.05, 0)))

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, .01))
    bpy.context.object.data.materials.append(surface("floor", .8, (.30, .35, .42)))
    world = bpy.data.worlds.new("day")
    scene.world = world
    back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    back.inputs[0].default_value, back.inputs[1].default_value = (.75, .85, 1, 1), .55
    sun = put("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 1.5, math.radians(40), (math.radians(35), math.radians(-25), 0)
    cam = put("camera", bpy.data.cameras.new("camera"))
    scene.camera, target = cam, Vector((0, .05, .68))
    way = Vector((-1, -.25, .14)).normalized()
    cam.location, cam.rotation_euler, cam.data.lens = target + way * 8.5, way.to_track_quat("Z", "Y").to_euler(), 88
    scene.render.engine = "CYCLES"
    k = scene.cycles
    k.samples, k.use_denoising, k.seed = int(option("--samples", 64)), True, 7
    k.max_bounces, k.diffuse_bounces, k.glossy_bounces, k.transmission_bounces = 14, 4, 10, 14
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = name + ".png"
    bpy.ops.wm.save_as_mainfile(filepath=name + ".blend")
    bpy.ops.render.render(write_still=True)
    print("made", name + ".png", "and .blend")


if __name__ == "__main__":
    main()
