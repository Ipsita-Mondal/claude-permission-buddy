"""Builds "Chotu", the buddy's original naughty-kid character, and exports it as a GLB.

    blender --background --factory-startup --python blender/naughty_kid.py -- \
        --out web/models/naughty_kid.glb [--preview preview_dir]

Chotu is an original design (backwards cap, lime T-shirt, denim shorts, sneakers);
he is not modelled on any existing cartoon character.

Each moving part is its own object whose origin is its joint, and the names are the
contract with web/main.js: Body, Arm_L, Arm_R, Leg_L, Leg_R, Eye_L, Eye_R, Mouth
(_L / _R = left / right side of the screen). Sizes match the old robot (about 2 units
tall, centred on the origin) so the existing animation code drives him unchanged.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
parser = argparse.ArgumentParser()
parser.add_argument("--out", required=True)
parser.add_argument("--preview", help="folder for front and three-quarter preview renders")
args = parser.parse_args(argv)

# Start from an empty scene.
for existing in list(bpy.data.objects):
    bpy.data.objects.remove(existing, do_unlink=True)

COLOURS = {
    "Skin": (0.95, 0.76, 0.61),
    "Cheek": (0.97, 0.55, 0.55),
    "Hair": (0.16, 0.10, 0.07),
    "Brow": (0.10, 0.07, 0.05),
    "Cap": (0.92, 0.22, 0.20),
    "CapBrim": (0.98, 0.84, 0.20),
    "Shirt": (0.50, 0.85, 0.34),
    "ShirtLogo": (1.00, 0.62, 0.12),
    "Shorts": (0.23, 0.43, 0.82),
    "EyeWhite": (1.0, 1.0, 1.0),
    "Pupil": (0.06, 0.05, 0.05),
    "MouthDark": (0.45, 0.08, 0.12),
    "Tongue": (0.95, 0.45, 0.50),
    "Sock": (1.0, 1.0, 1.0),
    "Shoe": (0.95, 0.30, 0.10),
    "Sole": (1.0, 1.0, 1.0),
}


def srgb_to_linear(channel):
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


MATERIALS = {}
for name, rgb in COLOURS.items():
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*[srgb_to_linear(c) for c in rgb], 1.0)
    bsdf.inputs["Roughness"].default_value = 0.2 if name in ("EyeWhite", "Pupil") else 0.55
    MATERIALS[name] = mat


def to_blender(x, y, z):
    """Three.js coords (x right, y up, z toward the viewer) -> Blender (z up, -y front)."""
    return Vector((x, -z, y))


class Part:
    """One exported object: an origin (joint) plus primitives in coords relative to it."""

    def __init__(self, name, origin):
        self.name = name
        self.origin = origin
        self.bm = bmesh.new()
        self.material_names = []

    def _material_index(self, material_name):
        if material_name not in self.material_names:
            self.material_names.append(material_name)
        return self.material_names.index(material_name)

    def _finish(self, geometry, material_name):
        index = self._material_index(material_name)
        faces = {face for vert in geometry["verts"] for face in vert.link_faces}
        for face in faces:
            face.material_index = index
            face.smooth = True

    def ellipsoid(self, centre, radii, material_name, rotation=(0, 0, 0), segments=32):
        """centre and radii are three.js coords relative to the origin, rotation in degrees."""
        rx, ry, rz = radii
        matrix = (
            Matrix.Translation(to_blender(*centre))
            @ Euler([math.radians(a) for a in (rotation[0], -rotation[2], rotation[1])]).to_matrix().to_4x4()
            @ Matrix.Diagonal(Vector((rx, rz, ry, 1.0)))
        )
        geometry = bmesh.ops.create_uvsphere(
            self.bm, u_segments=segments, v_segments=segments // 2, radius=1.0, matrix=matrix
        )
        self._finish(geometry, material_name)

    def tube(self, top, length, radius, material_name, radius_bottom=None):
        """Vertical cylinder hanging down from `top` (three.js coords)."""
        centre = Vector(top) - Vector((0, length / 2, 0))
        matrix = Matrix.Translation(to_blender(*centre))
        geometry = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=24,
            radius1=radius_bottom or radius, radius2=radius, depth=length, matrix=matrix,
        )
        self._finish(geometry, material_name)

    def build(self):
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for material_name in self.material_names:
            mesh.materials.append(MATERIALS[material_name])
        obj = bpy.data.objects.new(self.name, mesh)
        obj.location = to_blender(*self.origin)
        bpy.context.scene.collection.objects.link(obj)
        return obj


# ---------- body: head, face details, cap, torso, shorts ----------
body = Part("Body", (0, 0, 0))
body.ellipsoid((0, 0.42, 0), (0.50, 0.46, 0.46), "Skin")                   # big round head
for side in (-1, 1):
    body.ellipsoid((0.49 * side, 0.40, -0.02), (0.09, 0.12, 0.07), "Skin")  # ears
    body.ellipsoid((0.29 * side, 0.27, 0.34), (0.09, 0.065, 0.04), "Cheek")  # rosy cheeks
body.ellipsoid((0, 0.36, 0.45), (0.05, 0.04, 0.04), "Skin")                  # button nose
# thick eyebrows, one cocked up and one pulled down: the "I'm up to something" look
body.ellipsoid((-0.18, 0.62, 0.38), (0.11, 0.035, 0.04), "Brow", rotation=(0, 0, -14))
body.ellipsoid((0.18, 0.68, 0.35), (0.11, 0.035, 0.04), "Brow", rotation=(0, 0, 10))
# hair peeking out under the cap at the sides and back
for side in (-1, 1):
    body.ellipsoid((0.40 * side, 0.62, -0.08), (0.12, 0.14, 0.2), "Hair")
body.ellipsoid((0, 0.60, -0.30), (0.30, 0.18, 0.16), "Hair")
# backwards baseball cap: dome, button, brim sticking out at the back
body.ellipsoid((0, 0.66, -0.06), (0.47, 0.30, 0.44), "Cap")
body.ellipsoid((0, 0.96, -0.06), (0.04, 0.03, 0.04), "CapBrim")
body.ellipsoid((0, 0.62, -0.50), (0.28, 0.035, 0.18), "CapBrim", rotation=(-18, 0, 0))
# torso, T-shirt logo, shorts
body.ellipsoid((0, -0.28, 0), (0.36, 0.36, 0.32), "Shirt")
body.ellipsoid((0, -0.22, 0.29), (0.1, 0.1, 0.04), "ShirtLogo")
body.ellipsoid((0, -0.52, 0), (0.34, 0.2, 0.30), "Shorts")
body.build()

# ---------- eyes (origin = eye centre, so blinking squashes them in place) ----------
for name, side in (("Eye_L", -1), ("Eye_R", 1)):
    eye = Part(name, (0.17 * side, 0.47, 0.40))
    eye.ellipsoid((0, 0, 0), (0.095, 0.115, 0.06), "EyeWhite")
    eye.ellipsoid((0.02, -0.01, 0.045), (0.055, 0.065, 0.03), "Pupil")        # sly side-glance
    eye.ellipsoid((0.04, 0.02, 0.07), (0.016, 0.016, 0.01), "EyeWhite")       # sparkle
    eye.build()

# ---------- mouth (origin = mouth centre, the talking animation scales it on y) ----------
mouth = Part("Mouth", (0.02, 0.22, 0.40))
mouth.ellipsoid((0, 0, 0), (0.19, 0.045, 0.05), "MouthDark", rotation=(0, 0, 10))  # wide lopsided grin
mouth.ellipsoid((0.05, -0.012, 0.025), (0.07, 0.02, 0.04), "Tongue", rotation=(0, 0, 10))
mouth.build()

# ---------- arms (origin = shoulder) ----------
for name, side in (("Arm_L", -1), ("Arm_R", 1)):
    arm = Part(name, (0.36 * side, -0.10, 0))
    arm.ellipsoid((0, -0.02, 0), (0.13, 0.12, 0.12), "Shirt")                  # sleeve
    arm.tube((0, -0.06, 0), 0.30, 0.07, "Skin")
    arm.ellipsoid((0, -0.40, 0), (0.095, 0.1, 0.09), "Skin")                   # hand
    arm.build()

# ---------- legs (origin = hip) ----------
for name, side in (("Leg_L", -1), ("Leg_R", 1)):
    leg = Part(name, (0.15 * side, -0.62, 0))
    leg.tube((0, 0, 0), 0.26, 0.08, "Skin")
    leg.tube((0, -0.22, 0), 0.08, 0.085, "Sock")
    leg.ellipsoid((0, -0.36, 0.05), (0.12, 0.075, 0.17), "Shoe")
    leg.ellipsoid((0, -0.41, 0.05), (0.125, 0.03, 0.175), "Sole")
    leg.build()

part_names = ["Body", "Eye_L", "Eye_R", "Mouth", "Arm_L", "Arm_R", "Leg_L", "Leg_R"]

# ---------- optional preview renders ----------
if args.preview:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = scene.render.resolution_y = 640
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"   # match three.js' plain sRGB output
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.8, 0.85, 0.9, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    scene.world = world
    sun_data = bpy.data.lights.new("Key", "SUN")
    sun_data.energy = 3.0
    sun = bpy.data.objects.new("Key", sun_data)
    sun.rotation_euler = Euler((math.radians(50), 0, math.radians(-30)))
    scene.collection.objects.link(sun)
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.6
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    target = Vector((0, 0, 0))
    preview_dir = Path(args.preview).resolve()
    preview_dir.mkdir(parents=True, exist_ok=True)
    for view_name, angle in (("front", 0), ("three_quarter", 35), ("side", 90)):
        radians = math.radians(angle)
        cam.location = Vector((6 * math.sin(radians), -6 * math.cos(radians), 0.4))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(preview_dir / f"{view_name}.png")
        bpy.ops.render.render(write_still=True)
    for helper in (sun, cam):
        bpy.data.objects.remove(helper, do_unlink=True)

# ---------- export ----------
out = Path(args.out).resolve()
out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
for name in part_names:
    bpy.data.objects[name].select_set(True)
bpy.ops.export_scene.gltf(
    filepath=str(out), export_format="GLB", use_selection=True,
    export_cameras=False, export_lights=False, export_animations=False,
)
print(json.dumps({
    "status": "exported", "file": str(out), "bytes": out.stat().st_size,
    "parts": {name: len(bpy.data.objects[name].data.polygons) for name in part_names},
}))
